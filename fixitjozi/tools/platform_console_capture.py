"""Capture the current Platform Administrator console using synthetic data only.

Run from the repository root:
    .venv/Scripts/python.exe fixitjozi/tools/platform_console_capture.py

The script creates a temporary SQLite database and media directory, verifies the
database path before migration, blocks third-party requests in Edge, and removes
the temporary data when it exits. No developer database is read or migrated.
"""

import argparse
import asyncio
import csv
import hashlib
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from datetime import timedelta

from browser_smoke import temporary_test_directory, wait_for_server

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT / "docs" / "screenshots" / "platform" / "current"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

VIEWPORTS = {
    "desktop": (1440, 1000),
    "desktop-1024": (1024, 768),
    "tablet": (768, 1024),
    "mobile-375": (375, 812),
    "mobile-320": (320, 720),
}
THEMES = ("light", "dark")


def _password():
    return secrets.token_urlsafe(24)


def seed_accounts_and_console_data(*, populated, password):
    """Create synthetic rows in the caller's already-verified temporary DB."""
    from django.contrib.auth import get_user_model
    from django.contrib.auth.hashers import make_password
    from django.utils import timezone
    from core.models import (GeographicArea, InternalFollowUpRule, OTP,
        PlatformAdministrator, PlatformAdministratorAudit, PlatformAuditEvent,
        PlatformDataCategory, PlatformDataSubjectRequest, PlatformDispositionCandidate,
        PlatformErrorEvent, PlatformEvidenceRecord, PlatformIncident,
        PlatformPrivacyAssessment, PlatformRecoveryEvidence, PlatformRequestMetric,
        PlatformRetentionRule, PlatformSecurityEvent, PlatformSecurityReview,
        Report, ServiceDepartment, Team, TeamAudit, TeamLoginAttempt, TeamMember)

    User = get_user_model()
    bootstrap = User.objects.create_superuser(
        "synthetic-bootstrap", "bootstrap@example.invalid", password)
    operator = User.objects.create_user(
        "synthetic-platform-admin", "platform-admin@example.invalid", password)
    PlatformAdministrator.objects.create(user=operator, granted_by=bootstrap)

    if not populated:
        return {"operator": operator, "password": password}

    coj = User.objects.create_user(
        "synthetic-coj-admin", "coj-admin@example.invalid", password, is_staff=True)
    worker = User.objects.create_user(
        "synthetic-worker", "worker@example.invalid", password)
    resident = User.objects.create_user(
        "synthetic-resident", "resident@example.invalid", password)

    department = ServiceDepartment.objects.create(
        code="capture-public-works", name="Synthetic Public Works",
        description="Synthetic browser-capture fixture", is_demonstration=True)
    team = Team.objects.create(code="capture-roads", name="Synthetic Roads Team",
        department=department, is_demonstration=True)
    TeamMember.objects.create(user=coj, role="admin", team_record=team,
        team=team.code, department=department)
    TeamMember.objects.create(user=worker, role="worker", team_record=team,
        team=team.code, department=department)
    Report.objects.create(issue_type="roads", title="Synthetic road repair",
        description="Synthetic issue used only for the isolated screenshot fixture.",
        address="Synthetic location, Midrand", assigned_to=worker,
        assigned_team=team.code, department=department, status="assigned")

    PlatformAdministratorAudit.objects.create(
        actor=bootstrap, subject=operator, action="granted")
    TeamAudit.objects.create(actor=bootstrap, subject=worker, action="created",
        summary="Created a synthetic worker account for the screenshot fixture.")
    # Seed a varied seven-day chart only in the capture script's isolated
    # temporary SQLite database. These fixtures never touch the local or live DB.
    captured_at = timezone.now()
    login_counts = [5, 3, 4, 2, 1, 3, 2]
    otp_counts = [2, 4, 1, 3, 5, 2, 3]
    login_events = []
    otp_events = []
    login_groups = []
    otp_groups = []
    metric_groups = []
    error_groups = []
    for days_ago, (login_count, otp_count) in enumerate(zip(login_counts, otp_counts)):
        event_time = captured_at - timedelta(days=days_ago, hours=2)
        login_hashes = []
        for sequence in range(login_count):
            identity = f"synthetic-login-{days_ago}-{sequence}".encode()
            network = f"synthetic-network-{days_ago}-{sequence}".encode()
            identity_hash = hashlib.sha256(identity).hexdigest()
            login_events.append(TeamLoginAttempt(
                identity_hash=identity_hash,
                ip_hash=hashlib.sha256(network).hexdigest(), created_at=event_time))
            login_hashes.append(identity_hash)
        login_groups.append((event_time, login_hashes))
        otp_hashes = []
        for sequence in range(otp_count):
            request_hash = hashlib.sha256(f"synthetic-otp-{days_ago}-{sequence}".encode()).hexdigest()
            otp_events.append(OTP(phone="+27000000000",
                code=make_password(f"synthetic-capture-code-{days_ago}-{sequence}"),
                request_ip_hash=request_hash,
                created_at=event_time, is_verified=(sequence % 2 == 0)))
            otp_hashes.append(request_hash)
        otp_groups.append((event_time, otp_hashes))
        metric_time = captured_at - timedelta(days=days_ago, hours=1)
        metrics = []
        for sequence, duration in enumerate((32, 46, 55, 85, 120, 210, 360)):
            route = "reports:detail" if sequence % 2 == 0 else "platformadmin:accounts"
            status = 500 if days_ago == 2 and sequence == 6 else 200
            metrics.append(PlatformRequestMetric(route_id=route, method="GET",
                status_code=status, duration_ms=duration + days_ago * 3))
        PlatformRequestMetric.objects.bulk_create(metrics)
        metric_groups.append((metric_time, metrics))
        if days_ago in {1, 3, 5}:
            errors = [PlatformErrorEvent(route_id="platformadmin:accounts",
                exception_type="ValidationError", status_code=500,
                fingerprint=hashlib.sha256(f"capture-error-{days_ago}".encode()).hexdigest())]
            PlatformErrorEvent.objects.bulk_create(errors)
            error_groups.append((metric_time, errors))
    TeamLoginAttempt.objects.bulk_create(login_events)
    OTP.objects.bulk_create(otp_events)
    # auto_now_add overrides supplied timestamps during bulk inserts. Restore
    # the fixture's explicit day buckets after insertion using synthetic hashes.
    for event_time, hashes in login_groups:
        TeamLoginAttempt.objects.filter(identity_hash__in=hashes).update(created_at=event_time)
    for event_time, hashes in otp_groups:
        OTP.objects.filter(request_ip_hash__in=hashes).update(created_at=event_time)
    for event_time, metrics in metric_groups:
        PlatformRequestMetric.objects.filter(pk__in=[item.pk for item in metrics]).update(created_at=event_time)
    for event_time, errors in error_groups:
        PlatformErrorEvent.objects.filter(pk__in=[item.pk for item in errors]).update(created_at=event_time)

    area = GeographicArea.objects.create(name="Synthetic Local Area",
        area_type="local_area", boundary_source="Synthetic fixture only",
        is_demonstration=True)
    rule = InternalFollowUpRule.objects.create(category="roads", priority="medium",
        follow_up_days=7, is_demonstration=True)
    PlatformAuditEvent.objects.create(actor=bootstrap, subject=operator, category="account",
        action="account_created", outcome="success", resource_type="staff_account",
        summary="Synthetic governance audit event for the isolated capture fixture.")
    PlatformSecurityEvent.objects.create(category="login_throttled", outcome="rejected",
        route_id="accounts:team_login")
    PlatformSecurityReview.objects.create(actor=operator, event_category="login_throttled",
        decision="monitor")
    PlatformIncident.objects.create(category="service_availability", classification="suspected",
        severity="medium", status="investigating", evidence_reference="CAPTURE-INCIDENT-001",
        created_by=operator, updated_by=operator)
    retention = PlatformRetentionRule.objects.create(category="case-records", duration_days=90,
        authority="Synthetic capture policy", effective_date=timezone.localdate() - timedelta(days=120),
        approval_reference="CAPTURE-POLICY-001", approved_by=operator)
    PlatformDispositionCandidate.objects.create(retention_rule=retention,
        evidence_reference="CAPTURE-RECORD-001", record_created_at=timezone.localdate() - timedelta(days=90),
        registered_by=operator)
    PlatformDataCategory.objects.create(code="resident-contact", data_categories="Contact details",
        purpose="Resident account access", responsible_function="Privacy governance",
        safeguards="Role-limited access", status="documented")
    PlatformDataSubjectRequest.objects.create(request_category="access",
        responsible_function="Privacy governance", status="in_review", reviewer=operator)
    PlatformPrivacyAssessment.objects.create(event_category="privacy_review",
        classification="suspected", notification_state="unknown", reviewer=operator,
        reviewed_at=captured_at)
    PlatformEvidenceRecord.objects.create(record_type="requirement", record_code="FR-PLT-001",
        result="passed", verification_method="Synthetic capture fixture",
        evidence_reference="CAPTURE-EVIDENCE-001", recorded_by=bootstrap, reviewed_by=operator,
        reviewed_at=captured_at)
    for activity, scope in (("backup", "database"), ("backup", "media"),
            ("restore_test", "database"), ("restore_test", "media")):
        PlatformRecoveryEvidence.objects.create(activity=activity, scope=scope, result="passed",
            operator=bootstrap, reviewer=operator, evidence_reference=f"CAPTURE-{activity}-{scope}",
            reviewed_at=captured_at)
    return {"operator": operator, "bootstrap": bootstrap, "coj": coj,
        "worker": worker, "resident": resident, "department": department,
        "team": team, "area": area, "rule": rule, "password": password}


def route_specs(rows):
    """Every current routed console view, including focused create/edit pages."""
    specs = [
        ("overview", "/platform/"),
        ("health", "/platform/health/"),
        ("performance", "/platform/performance/"),
        ("application-errors", "/platform/application-errors/"),
        ("incidents", "/platform/incidents/"),
        ("governance", "/platform/governance/"),
        ("access-review", "/platform/access-review/"),
        ("data-governance", "/platform/data-governance/"),
        ("accounts", "/platform/accounts/"),
        ("account-create", "/platform/accounts/create/"),
        ("departments", "/platform/departments/"),
        ("department-create", "/platform/departments/create/"),
        ("teams", "/platform/teams/"),
        ("team-create", "/platform/teams/create/"),
        ("memberships", "/platform/memberships/"),
        ("geography", "/platform/geography/"),
        ("follow-ups", "/platform/follow-ups/"),
        ("audit", "/platform/audit/"),
        ("security", "/platform/security/"),
        ("recovery", "/platform/recovery/"),
        ("compliance", "/platform/compliance/"),
        ("requirements", "/platform/requirements/"),
        ("configuration", "/platform/about/"),
    ]
    if all(name in rows for name in ("worker", "department", "team", "area", "rule")):
        specs.extend([
            ("account-detail", f"/platform/accounts/{rows['worker'].pk}/"),
            ("department-detail", f"/platform/departments/{rows['department'].pk}/"),
            ("team-detail", f"/platform/teams/{rows['team'].pk}/"),
            ("geography-detail", f"/platform/geography/{rows['area'].pk}/"),
            ("follow-up-detail", f"/platform/follow-ups/{rows['rule'].pk}/"),
        ])
    return specs


STATIC_EMPTY_KEYS = {
    "overview", "health", "performance", "application-errors", "incidents", "accounts",
    "account-create", "departments", "department-create", "teams", "team-create",
    "memberships", "geography", "follow-ups", "audit", "security", "recovery",
    "compliance", "configuration", "governance", "access-review", "data-governance", "requirements",
}
DETAIL_KEYS = {"account-detail", "department-detail", "team-detail",
    "geography-detail", "follow-up-detail"}


class Capture:
    def __init__(self, *, browser, output, base_url, rows, index_rows, states):
        self.browser = browser
        self.output = output
        self.base_url = base_url
        self.rows = rows
        self.index_rows = index_rows
        self.states = states

    async def context(self, viewport, theme):
        width, height = viewport
        context = await self.browser.new_context(
            viewport={"width": width, "height": height},
            color_scheme=theme, locale="en-ZA")
        await context.add_init_script(
            f"try {{ localStorage.setItem('theme', '{theme}'); }} catch {{}}")
        async def block_external(route):
            await route.abort()
        await context.route(re.compile(r"^https://"), block_external)
        return context

    async def sign_in(self, context, username):
        page = await context.new_page()
        await page.goto(self.base_url + "/accounts/team/login/", wait_until="load")
        await page.locator("#id_username").fill(username)
        await page.locator("#id_password").fill(self.rows["password"])
        await page.get_by_role("button", name="Sign in to workspace", exact=False).click()
        await page.wait_for_load_state("domcontentloaded")
        return page

    def filename(self, slug, viewport_name, theme, state):
        return f"{slug}-{viewport_name}-{theme}-{state}.png"

    async def save(self, page, *, slug, path, role, viewport_name, theme, state,
                   expected_status=None, note=""):
        filename = self.filename(slug, viewport_name, theme, state)
        await page.screenshot(path=str(self.output / filename), full_page=True,
            animations="disabled", caret="hide")
        self.index_rows.append({
            "image": filename, "url": path, "role": role,
            "viewport": viewport_name, "theme": theme, "state": state,
            "http_status": "" if expected_status is None else expected_status,
            "capture_note": note,
        })

    async def populated(self, specs, viewport_name, viewport, theme):
        context = await self.context(viewport, theme)
        page = await self.sign_in(context, "synthetic-platform-admin")
        page.set_default_timeout(6000)

        if "populated" in self.states:
            for slug, path in specs:
                response = await page.goto(self.base_url + path, wait_until="load")
                status = response.status if response else "no-response"
                await self.save(page, slug=slug, path=path, role="Platform Administrator",
                    viewport_name=viewport_name, theme=theme, state="populated",
                    expected_status=status,
                    note="Synthetic fixture; no real people or reports.")

        for slug, path in specs if "loading" in self.states else []:
            target = self.base_url + path
            await page.goto(self.base_url + "/platform/", wait_until="load")
            pattern = re.compile(r"^" + re.escape(target) + r"(?:\?.*)?$")

            async def hold_navigation(route):
                if route.request.is_navigation_request():
                    await asyncio.sleep(1.25)
                await route.continue_()

            await page.route(pattern, hold_navigation)
            pending = asyncio.create_task(page.goto(target, wait_until="load"))
            await asyncio.sleep(0.2)
            note = "Captured while Playwright holds the destination document response; not a designed app loading skeleton."
            try:
                await self.save(page, slug=slug, path=path, role="Platform Administrator",
                    viewport_name=viewport_name, theme=theme, state="loading",
                    note=note)
            except Exception as exc:
                note = f"Navigation wait was not screenshot-capable ({type(exc).__name__}); captured immediately after response release."
                await pending
                await self.save(page, slug=slug, path=path, role="Platform Administrator",
                    viewport_name=viewport_name, theme=theme, state="loading",
                    note=note)
            else:
                await pending
            await page.unroute(pattern, hold_navigation)

        for slug, path in specs if "error" in self.states else []:
            target = self.base_url + path
            pattern = re.compile(r"^" + re.escape(target) + r"(?:\?.*)?$")

            async def inject_server_error(route):
                if route.request.is_navigation_request():
                    body = ("<!doctype html><meta charset='utf-8'><title>Injected 500 review state</title>"
                        "<main><h1>Simulated server error</h1><p>This HTTP 500 response was injected by the capture script. "
                        "It is not a FixIt Jozi error page.</p></main>")
                    await route.fulfill(status=500, content_type="text/html", body=body)
                else:
                    await route.continue_()

            await page.route(pattern, inject_server_error)
            response = await page.goto(target, wait_until="load")
            await self.save(page, slug=slug, path=path, role="Platform Administrator",
                viewport_name=viewport_name, theme=theme, state="error",
                expected_status=response.status if response else "no-response",
                note="Playwright-injected HTTP 500; documents the absence of an app-specific failure state.")
            await page.unroute(pattern, inject_server_error)

        await context.close()

    async def denied(self, specs, viewport_name, viewport, theme):
        context = await self.context(viewport, theme)
        page = await self.sign_in(context, "synthetic-coj-admin")
        page.set_default_timeout(6000)
        for slug, path in specs if "permission-denied" in self.states else []:
            target = self.base_url + path
            pattern = re.compile(r"^" + re.escape(target) + r"(?:\?.*)?$")

            async def sanitize_denied_response(route):
                if not route.request.is_navigation_request():
                    await route.continue_()
                    return
                actual = await route.fetch()
                status = actual.status
                # DEBUG-mode technical 403 pages can display request metadata.
                # Keep the authorization status, but replace the body with a
                # synthetic, privacy-safe denial screen for evidence capture.
                body = ("<!doctype html><meta charset='utf-8'><title>Access denied</title>"
                    "<main><h1>Access denied</h1><p>This account does not have "
                    "Platform Administrator access.</p><p>HTTP status: " + str(status) + "</p></main>")
                await route.fulfill(status=status, content_type="text/html", body=body)

            await page.route(pattern, sanitize_denied_response)
            response = await page.goto(self.base_url + path, wait_until="load")
            status = response.status if response else "no-response"
            await self.save(page, slug=slug, path=path, role="COJ Administrator",
                viewport_name=viewport_name, theme=theme, state="permission-denied",
                expected_status=status,
                note="Actual request from a synthetic COJ Administrator; Playwright retained the HTTP status and replaced DEBUG request details with a safe synthetic body.")
            await page.unroute(pattern, sanitize_denied_response)
        await context.close()

    async def empty(self, specs, viewport_name, viewport, theme, *, include_details):
        context = await self.context(viewport, theme)
        page = await self.sign_in(context, "synthetic-platform-admin")
        page.set_default_timeout(6000)
        for slug, path in specs if "empty" in self.states else []:
            if slug in DETAIL_KEYS and not include_details:
                continue
            if slug in STATIC_EMPTY_KEYS and include_details:
                continue
            empty_path = path
            if slug == "accounts":
                empty_path += "?q=__capture_no_match__"
            response = await page.goto(self.base_url + empty_path, wait_until="load")
            status = response.status if response else "no-response"
            await self.save(page, slug=slug, path=empty_path,
                role="Platform Administrator", viewport_name=viewport_name,
                theme=theme, state="empty", expected_status=status,
                note="Minimal isolated data; empty list/activity states where applicable. Detail records have no linked activity.")
        await context.close()


async def capture_matrix(args, base_url, rows, specs, output):
    from playwright.async_api import async_playwright

    index_rows = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            executable_path=str(args.browser), headless=True)
        capture = Capture(browser=browser, output=output, base_url=base_url,
            rows=rows, index_rows=index_rows, states=set(args.states))
        populated_specs = specs
        for viewport_name, viewport in args.selected_viewports:
            for theme in args.selected_themes:
                print(f"Capturing selected states: {viewport_name} {theme}", flush=True)
                if set(args.states) & {"populated", "loading", "error"}:
                    await capture.populated(populated_specs, viewport_name, viewport, theme)
                if "permission-denied" in args.states:
                    await capture.denied(populated_specs, viewport_name, viewport, theme)

        # Empty-state capture starts after the populated set is complete. Flush
        # only the isolated SQLite database, then recreate the same synthetic
        # operator and minimum detail records required for focused edit pages.
        if "empty" in args.states:
            from django.core.management import call_command
            from django.db import connections
            connections.close_all()
            await asyncio.to_thread(run_db_worker, call_command, "flush",
                interactive=False, verbosity=0)
            empty_rows = await asyncio.to_thread(run_db_worker,
                seed_accounts_and_console_data, populated=False, password=rows["password"])
            selected_slugs = {slug for slug, _path in specs}
            static_specs = [(slug, path) for slug, path in route_specs(empty_rows)
                if slug not in DETAIL_KEYS and slug in selected_slugs]
            if static_specs:
                for viewport_name, viewport in args.selected_viewports:
                    for theme in args.selected_themes:
                        print(f"Capturing empty: {viewport_name} {theme}", flush=True)
                        await capture.empty(static_specs, viewport_name, viewport, theme,
                            include_details=False)

            # The five focused edit/detail pages require a record. Capture their
            # meaningful empty subpanels with one sparse synthetic detail fixture.
            detail_rows = await asyncio.to_thread(run_db_worker, seed_empty_detail_records, empty_rows)
            detail_specs = [(slug, path) for slug, path in route_specs(detail_rows)
                if slug in DETAIL_KEYS and slug in selected_slugs]
            if detail_specs:
                for viewport_name, viewport in args.selected_viewports:
                    for theme in args.selected_themes:
                        print(f"Capturing empty detail states: {viewport_name} {theme}", flush=True)
                        await capture.empty(detail_specs, viewport_name, viewport, theme,
                            include_details=True)

        # Keep one true 404-state capture separate from the routed governance page.
        if "missing" in args.states:
            context = await capture.context(VIEWPORTS["desktop"], "light")
            page = await capture.sign_in(context, "synthetic-platform-admin")
            missing_path = "/platform/route-that-does-not-exist/"
            response = await page.goto(base_url + missing_path, wait_until="load")
            await capture.save(page, slug="not-found", path=missing_path,
                role="Platform Administrator", viewport_name="desktop", theme="light",
                state="missing", expected_status=response.status if response else "no-response",
                note="Intentional unmatched route used to inspect the controlled 404 state.")
            await context.close()
        await browser.close()

    return index_rows


def seed_empty_detail_records(rows):
    from django.contrib.auth import get_user_model
    from core.models import GeographicArea, InternalFollowUpRule, ServiceDepartment, Team, TeamMember
    operator = rows["operator"]
    password = rows["password"]
    worker = get_user_model().objects.create_user(
        "synthetic-worker", "worker@example.invalid", password)
    TeamMember.objects.create(user=worker, role="worker")
    department = ServiceDepartment.objects.create(code="empty-detail-department",
        name="Synthetic detail department", is_demonstration=True)
    team = Team.objects.create(code="empty-detail-team", name="Synthetic detail team",
        is_demonstration=True)
    area = GeographicArea.objects.create(name="Synthetic detail area",
        area_type="local_area", is_demonstration=True)
    rule = InternalFollowUpRule.objects.create(category="roads", priority="medium",
        follow_up_days=7, is_demonstration=True)
    return {**rows, "operator": operator, "worker": worker, "department": department,
        "team": team, "area": area, "rule": rule}


def run_db_worker(function, *args, **kwargs):
    """Run synchronous Django DB work and close that worker thread's connection."""
    from django.db import connections
    try:
        return function(*args, **kwargs)
    finally:
        connections.close_all()


def write_index(output, rows):
    fields = ["image", "url", "role", "viewport", "theme", "state", "http_status", "capture_note"]
    with (output / "index.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    count = len(rows)
    (output / "README.md").write_text(
        "# Platform console current-state captures\n\n"
        f"Capture matrix contains **{count}** screenshots. See `index.csv` for each image's URL, role, viewport, theme, and state.\n\n"
        "All rows were generated from an isolated temporary SQLite database with synthetic accounts and records. "
        "Security, request-performance, application-error, recovery, privacy, incident, and release-evidence visuals use synthetic fixtures only to exercise rendering; all rows exist only in that temporary database. "
        "Passwords are generated at runtime, never printed, and are deleted with the temporary directory.\n\n"
        "`loading` holds the destination document response and captures the browser during navigation; this checkout has no app loading skeleton. "
        "`error` injects an HTTP 500 response in Playwright and explicitly does not represent a FixIt Jozi error screen. "
        "`permission-denied` makes a direct request as a synthetic COJ Administrator, preserves the app's HTTP status, and replaces DEBUG request metadata with a privacy-safe capture body.\n\n"
        "The governance and requirements pages are routed. One unmatched URL is recorded once with state `missing` as a controlled 404 reference.\n",
        encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8776)
    parser.add_argument("--browser", type=Path, default=EDGE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--viewports", default=",".join(VIEWPORTS),
        help="Comma-separated viewport names: " + ", ".join(VIEWPORTS))
    parser.add_argument("--themes", default=",".join(THEMES),
        help="Comma-separated themes: light,dark")
    parser.add_argument("--states", default="populated,loading,error,permission-denied,empty,missing",
        help="Comma-separated states: populated,loading,error,permission-denied,empty,missing")
    parser.add_argument("--limit", type=int, default=0,
        help="Capture only the first N routed pages (for script checks; default is all pages).")
    parser.add_argument("--pages", help="Comma-separated route slugs to capture, for example health,performance,audit.")
    args = parser.parse_args()
    if not args.browser.is_file():
        raise SystemExit("Installed Edge was not found. Pass --browser with a Chromium executable path.")
    selected_viewports = [name.strip() for name in args.viewports.split(",") if name.strip()]
    selected_themes = [name.strip() for name in args.themes.split(",") if name.strip()]
    selected_states = [name.strip() for name in args.states.split(",") if name.strip()]
    if not selected_viewports or any(name not in VIEWPORTS for name in selected_viewports):
        raise SystemExit("Unknown or empty --viewports selection.")
    if not selected_themes or any(name not in THEMES for name in selected_themes):
        raise SystemExit("Unknown or empty --themes selection.")
    valid_states = {"populated", "loading", "error", "permission-denied", "empty", "missing"}
    if not selected_states or any(name not in valid_states for name in selected_states):
        raise SystemExit("Unknown or empty --states selection.")
    args.selected_viewports = [(name, VIEWPORTS[name]) for name in selected_viewports]
    args.selected_themes = selected_themes
    args.states = selected_states
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Output directory is not empty; refusing to overwrite: {output}")
    output.mkdir(parents=True, exist_ok=True)
    base_url = f"http://127.0.0.1:{args.port}"
    server = None

    with temporary_test_directory() as temporary:
        temporary = Path(temporary)
        os.environ.update(
            DJANGO_SETTINGS_MODULE="fixitjozi.settings",
            DJANGO_DB_PATH=str(temporary / "capture.sqlite3"),
            DJANGO_MEDIA_ROOT=str(temporary / "media"),
            DJANGO_STATIC_ROOT=str(temporary / "static"),
            DJANGO_DEBUG="true", DJANGO_ENV="development",
            DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1",
            PYTHONUNBUFFERED="1")
        for key in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_HOST", "POSTGRES_PORT"):
            os.environ.pop(key, None)
        sys.path.insert(0, str(PROJECT))
        import django
        django.setup()
        from django.conf import settings
        from django.core.management import call_command
        from django.db import connections

        expected_db = (temporary / "capture.sqlite3").resolve()
        actual_db = Path(settings.DATABASES["default"]["NAME"]).resolve()
        if actual_db != expected_db:
            raise RuntimeError("Database isolation check failed; refusing to migrate or capture.")
        call_command("migrate", verbosity=0)
        password = _password()
        rows = seed_accounts_and_console_data(populated=True, password=password)
        connections.close_all()

        try:
            with (temporary / "django.log").open("w", encoding="utf-8") as log:
                server = subprocess.Popen(
                    [sys.executable, "manage.py", "runserver", f"127.0.0.1:{args.port}", "--noreload"],
                    cwd=PROJECT, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                wait_for_server(server, base_url)
                rows_to_capture = route_specs(rows)
                if args.pages:
                    selected = {value.strip() for value in args.pages.split(",") if value.strip()}
                    rows_to_capture = [spec for spec in rows_to_capture if spec[0] in selected]
                    specs = rows_to_capture
                else:
                    specs = route_specs(rows)
                if args.limit:
                    rows_to_capture = rows_to_capture[:args.limit]
                    specs = specs[:args.limit]
                index_rows = asyncio.run(capture_matrix(args, base_url, rows, specs, output))
                write_index(output, index_rows)
        finally:
            if server:
                server.terminate()
                server.wait(timeout=10)

    print(f"Captured {len(index_rows)} synthetic screenshots; index: {output / 'index.csv'}")


if __name__ == "__main__":
    main()
