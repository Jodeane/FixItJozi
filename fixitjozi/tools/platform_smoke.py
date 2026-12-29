"""Check Platform Administrator pages and responsive themes with isolated data."""
from pathlib import Path
import os
import secrets
import subprocess
import sys

from browser_smoke import temporary_test_directory, wait_for_server

PROJECT = Path(__file__).resolve().parents[1]
PAGES = ("/platform/", "/platform/accounts/", "/platform/accounts/create/", "/platform/health/",
    "/platform/audit/", "/platform/security/", "/platform/recovery/", "/platform/compliance/",
    "/platform/about/", "/platform/departments/", "/platform/teams/", "/platform/memberships/",
    "/platform/geography/", "/platform/follow-ups/")


def _screenshot_root():
    root = PROJECT.parent / "test-results" / "system-admin-redesign"
    root.mkdir(parents=True, exist_ok=True)
    return root


def main():
    server = None
    with temporary_test_directory() as temporary:
        os.environ.update(DJANGO_SETTINGS_MODULE="fixitjozi.settings", DJANGO_DB_PATH=str(temporary / "platform.sqlite3"),
            DJANGO_MEDIA_ROOT=str(temporary / "media"), DJANGO_DEBUG="true", DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1")
        sys.path.insert(0, str(PROJECT))
        import django
        django.setup()
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections
        from core.models import PlatformAdministrator, ServiceDepartment, Team, TeamMember
        call_command("migrate", verbosity=0)
        password = secrets.token_urlsafe(24)
        operator = get_user_model().objects.create_superuser("platform-browser", "", password)
        PlatformAdministrator.objects.create(user=operator, granted_by=operator)
        department = ServiceDepartment.objects.create(code="smoke-services", name="Smoke Test Services")
        team = Team.objects.create(code="smoke-team", name="Smoke Test Team", department=department)
        worker = get_user_model().objects.create_user("platform-smoke-worker", password=password)
        TeamMember.objects.create(user=worker, role="worker", team=team.code, team_record=team, department=department)
        connections.close_all()
        base = "http://127.0.0.1:8768"
        try:
            with (temporary / "django.log").open("w", encoding="utf-8") as log:
                server = subprocess.Popen([sys.executable, "manage.py", "runserver", "127.0.0.1:8768", "--noreload"],
                    cwd=PROJECT, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                wait_for_server(server, base)
                from playwright.sync_api import sync_playwright
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(
                        executable_path="C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", headless=True)
                    context = browser.new_context(viewport={"width": 1440, "height": 1000})
                    page = context.new_page()
                    page.goto(base + "/accounts/team/login/", wait_until="load")
                    page.locator("#id_username").fill(operator.username)
                    page.locator("#id_password").fill(password)
                    page.get_by_role("button", name="Sign in to workspace", exact=False).click()
                    page.wait_for_url("**/platform/")
                    assert page.locator(".sa-primary-link, .sa-nav-group > summary").count() == 5
                    page.screenshot(path=str(_screenshot_root() / "overview-desktop-light.png"), full_page=True)
                    page.goto(base + "/platform/accounts/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "people-access.png"), full_page=True)
                    page.goto(base + f"/platform/accounts/{worker.pk}/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "user-details.png"), full_page=True)
                    page.goto(base + "/platform/departments/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "organisation.png"), full_page=True)
                    page.goto(base + f"/platform/departments/{department.pk}/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "department-details.png"), full_page=True)
                    page.goto(base + f"/platform/teams/{team.pk}/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "team-details.png"), full_page=True)
                    page.goto(base + "/platform/health/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "system-health.png"), full_page=True)
                    page.goto(base + "/platform/security/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "security-events.png"), full_page=True)
                    page.goto(base + "/platform/about/", wait_until="load")
                    page.screenshot(path=str(_screenshot_root() / "settings.png"), full_page=True)
                    page.evaluate("localStorage.setItem('fixit-system-sidebar','collapsed')")
                    page.goto(base + "/platform/", wait_until="load")
                    assert page.locator("body").evaluate("element => element.classList.contains('sa-collapsed')")
                    page.screenshot(path=str(_screenshot_root() / "sidebar-collapsed.png"), full_page=True)
                    page.locator(".sa-nav-group").nth(1).locator("summary").click()
                    assert page.locator(".sa-nav-group").nth(1).locator(".sa-subnav a").first.is_visible()
                    page.evaluate("localStorage.removeItem('fixit-system-sidebar')")
                    page.goto(base + "/platform/", wait_until="load")
                    routes = (*PAGES, f"/platform/accounts/{worker.pk}/",
                        f"/platform/departments/{department.pk}/", f"/platform/teams/{team.pk}/")
                    for width in (320, 375, 768, 1024, 1440, 1920):
                        page.set_viewport_size({"width": width, "height": 900})
                        for route in routes:
                            response = page.goto(base + route, wait_until="load")
                            assert response and response.status == 200, f"{route} returned an error at {width}px"
                            dimensions = page.evaluate("""() => ({scroll:document.documentElement.scrollWidth, viewport:innerWidth,
                                offenders:[...document.querySelectorAll('body *')].filter(node=>node.getBoundingClientRect().right>innerWidth+1)
                                    .slice(0,8).map(node=>({tag:node.tagName, className:node.className, right:Math.round(node.getBoundingClientRect().right)}))})""")
                            assert dimensions["scroll"] <= width + 1, f"Horizontal overflow at {route} / {width}px: {dimensions}"
                            assert page.locator("h1").count() == 1, f"Missing page heading at {route}"
                    page.set_viewport_size({"width": 375, "height": 812})
                    page.goto(base + "/platform/", wait_until="load")
                    menu_button = page.locator("[data-drawer-open]")
                    menu_button.click()
                    assert menu_button.get_attribute("aria-expanded") == "true"
                    assert page.locator("#sa-sidebar").evaluate("element => !element.inert")
                    assert page.locator("#sa-sidebar").get_attribute("aria-modal") == "true"
                    page.screenshot(path=str(_screenshot_root() / "mobile-navigation.png"), full_page=True)
                    page.keyboard.press("Escape")
                    assert menu_button.get_attribute("aria-expanded") == "false"
                    assert menu_button.evaluate("element => element === document.activeElement")
                    assert page.locator("#sa-sidebar").get_attribute("aria-modal") is None
                    page.goto(base + "/platform/", wait_until="load")
                    page.evaluate("window.FixItTheme && FixItTheme.set('dark')")
                    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
                    page.screenshot(path=str(_screenshot_root() / "overview-desktop-dark.png"), full_page=True)
                    page.evaluate("window.FixItTheme && FixItTheme.set('light')")
                    assert page.evaluate("document.documentElement.dataset.theme") == "light"
                    browser.close()
            print("Passed: all Platform Administrator sections render and reflow at 320, 375, 768, 1024, 1440 and 1920px; sidebar collapse, mobile keyboard drawer, light/dark themes and screenshots verified.")
        finally:
            if server:
                server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    main()
