"""Check the shared palette and admin skin in Edge using disposable data only."""
import os
from pathlib import Path
import re
import subprocess
import sys

from browser_smoke import temporary_test_directory, wait_for_server

PROJECT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8783"
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"


def contrast(foreground, background):
    def luminance(colour):
        rgb = [int(value) / 255 for value in re.findall(r"\d+", colour)[:3]]
        linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in rgb]
        return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    values = sorted((luminance(foreground), luminance(background)))
    return (values[1] + 0.05) / (values[0] + 0.05)


def main():
    server = None
    completed = []
    errors = []
    with temporary_test_directory() as temporary:
        database = temporary / "theme.sqlite3"
        os.environ.update(DJANGO_SETTINGS_MODULE="fixitjozi.settings", DJANGO_DB_PATH=str(database),
            DJANGO_MEDIA_ROOT=str(temporary / "media"), DJANGO_DEBUG="true",
            DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1")
        sys.path.insert(0, str(PROJECT))
        import django
        django.setup()
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from django.contrib.admin.models import DELETION, LogEntry
        from django.contrib.contenttypes.models import ContentType
        from django.contrib import messages
        from django.contrib.messages.storage.cookie import CookieStorage
        from django.core.management import call_command
        from django.db import connections
        from django.http import HttpResponse
        from django.test import Client, RequestFactory
        from core.models import Report, TeamMember, UserProfile
        from playwright.sync_api import expect, sync_playwright

        assert Path(settings.DATABASES["default"]["NAME"]).resolve() == database.resolve(), "Isolation is required."
        call_command("migrate", verbosity=0)
        users = get_user_model()
        administrator = users.objects.create_superuser("theme-admin", "", None)
        worker = users.objects.create_user("theme-worker")
        TeamMember.objects.create(user=worker, role="worker", team="roads")
        resident = users.objects.create_user("theme-resident")
        profile = UserProfile.objects.create(auth_user=resident, phone="+27820006666")
        report = Report.objects.create(user=profile, assigned_to=worker, status="assigned", issue_type="roads",
            title="Theme check road repair", description="A damaged pavement beside the entrance.",
            address="Main Road, Midrand", neighbourhood="Halfway House", latitude=-25.9992, longitude=28.1263)
        LogEntry.objects.create(user=administrator, content_type=ContentType.objects.get_for_model(Report),
            object_repr="Removed demonstration item", action_flag=DELETION)

        def session_cookie(user):
            client = Client()
            client.force_login(user)
            return {"name": settings.SESSION_COOKIE_NAME, "value": client.cookies[settings.SESSION_COOKIE_NAME].value,
                "domain": "127.0.0.1", "path": "/", "sameSite": "Lax"}

        cookies = {"admin": session_cookie(administrator), "resident": session_cookie(resident), "worker": session_cookie(worker)}
        # Produce a real Django message cookie; the browser must display its text safely.
        literal_message = 'Saved safely: <img src=x onerror="window.themeUnsafe=true">'
        storage = CookieStorage(RequestFactory().get("/admin/"))
        storage.add(messages.SUCCESS, literal_message)
        message_response = HttpResponse()
        storage.update(message_response)
        message_cookie = message_response.cookies["messages"].value
        connections.close_all()
        screenshots = PROJECT.parent / "test-results/browser"
        screenshots.mkdir(parents=True, exist_ok=True)
        try:
            with (temporary / "django.log").open("w", encoding="utf-8") as log:
                server = subprocess.Popen([sys.executable, "manage.py", "runserver", "127.0.0.1:8783", "--noreload"],
                    cwd=PROJECT, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                wait_for_server(server, BASE)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=EDGE, headless=True)

                    def context(role=None):
                        item = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
                        item.route(re.compile(r"^https://"), lambda route: route.abort())
                        item.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
                        if role:
                            item.add_cookies([cookies[role]])
                        return item

                    def visit(page, path):
                        response = page.goto(BASE + path, wait_until="load")
                        assert response and response.status < 400, f"Failed page: {path}"
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"Overflow: {path}"
                        assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim().toLowerCase()") == "#acc5a6", path

                    def primary_button(page):
                        button = page.locator(".button-primary:visible").first
                        expect(button).to_be_visible()
                        colours=button.evaluate("node=>({fg:getComputedStyle(node).color,bg:getComputedStyle(node).backgroundColor,hero:Boolean(node.closest('.midrand-hero,.how-hero,.personal-overview,.local-callout'))})")
                        assert colours['bg']==('rgb(209, 237, 211)' if colours['hero'] else 'rgb(35, 83, 71)')
                        assert contrast(colours['fg'],colours['bg'])>=4.5

                    public = context()
                    public_page = public.new_page()
                    for width in (320, 1440):
                        public_page.set_viewport_size({"width": width, "height": 1000})
                        for path in ("/", "/how-it-works/", "/accounts/login/", "/community/"):
                            visit(public_page, path)
                            primary_button(public_page)
                            expect(public_page.locator("#toggle-motion")).to_have_count(0)
                    completed.append("public pages share forest/sage actions at 320px and desktop without motion buttons")
                    visit(public_page, "/pulse/")
                    expect(public_page.locator("#pulse-map")).to_have_attribute("data-map-mode", "local", timeout=15000)
                    marker = public_page.locator(".pin-assigned").first
                    expect(marker).to_be_visible()
                    assert marker.evaluate("node=>getComputedStyle(node).backgroundColor") == "rgb(218, 241, 222)"
                    assert marker.evaluate("node=>getComputedStyle(node).color") == "rgb(36, 77, 57)"
                    assert public_page.locator(".legend-assigned").evaluate("node=>getComputedStyle(node,'::before').backgroundColor") == "rgb(218, 241, 222)"
                    assert public_page.evaluate("FixItMaps.colors.accent.toLowerCase() === getComputedStyle(document.documentElement).getPropertyValue('--accent').trim().toLowerCase()")
                    public_page.screenshot(path=str(screenshots / "desktop-pulse-final-palette.png"), full_page=True)
                    completed.append("Jozi Pulse assigned pin, legend and local-map roads use the final shared colour tokens")

                    for role, paths in (
                        ("resident", ("/resident/", "/resident/report/", f"/reports/{report.reference_number}/")),
                        ("admin", ("/administration/", "/administration/users/", "/administration/analytics/", "/administration/assets/")),
                        ("worker", ("/worker/", f"/worker/reports/{report.reference_number}/")),
                    ):
                        portal = context(role)
                        page = portal.new_page()
                        for width in (320, 1440):
                            page.set_viewport_size({"width": width, "height": 1000})
                            for path in paths:
                                visit(page, path)
                                if page.locator(".button-primary:visible").count():
                                    primary_button(page)
                        portal.close()
                    completed.append("resident, administrator and assigned-worker pages retain the shared palette and narrow layouts")

                    data_admin = context("admin")
                    data_admin.add_cookies([{"name": "messages", "value": message_cookie, "domain": "127.0.0.1", "path": "/", "sameSite": "Lax"}])
                    page = data_admin.new_page()
                    visit(page, "/admin/")
                    expect(page.locator(".toast-success .toast-message")).to_have_text(literal_message)
                    expect(page.locator(".toast-message img")).to_have_count(0)
                    assert page.evaluate("window.themeUnsafe === undefined")
                    page.locator(".toast-success .toast-close").click()
                    expect(page.locator(".toast-success")).to_have_count(0)
                    completed.append("Django administration uses escaped dismissible toasts")
                    for theme in ("light", "dark"):
                        page.evaluate("theme=>localStorage.setItem('theme',theme)", theme)
                        for width in (320, 1440):
                            page.set_viewport_size({"width": width, "height": 1000})
                            for path in ("/admin/", "/admin/core/report/", f"/admin/core/report/{report.pk}/change/"):
                                visit(page, path)
                                expect(page.locator("html")).to_have_attribute("data-theme", theme)
                                header_colour=page.locator("#header").evaluate("node=>getComputedStyle(node).backgroundColor")
                                assert header_colour == ("rgb(8, 39, 34)" if theme=="dark" else "rgb(11, 43, 38)"), (theme,header_colour)
                                expect(page.locator(".admin-site-brand")).to_contain_text("FixIt Jozi")
                                if path == "/admin/":
                                    deletion = page.locator("#content-related li.deletelink")
                                    expect(deletion).to_be_visible()
                                    foreground = deletion.evaluate("node=>getComputedStyle(node).color")
                                    background = page.locator("body").evaluate("node=>getComputedStyle(node).backgroundColor")
                                    assert contrast(foreground, background) >= 4.5, f"Recent-action deletion text lacks contrast in {theme} mode."
                                if path.endswith("/change/"):
                                    delete = page.locator(".submit-row a.deletelink")
                                    expect(delete).to_be_visible()
                                    colours = delete.evaluate("node=>({fg:getComputedStyle(node).color,bg:getComputedStyle(node).backgroundColor})")
                                    assert contrast(colours['fg'], colours['bg']) >= 4.5, f"Delete action lacks contrast in {theme} mode."
                            if width == 1440:
                                page.screenshot(path=str(screenshots / f"data-admin-{theme}.png"), full_page=True)
                    completed.append("technical admin index/list/forms retain branding and navigation in light/dark at 320px and desktop")

                    anonymous_admin = context()
                    login = anonymous_admin.new_page()
                    for width in (320, 1440):
                        login.set_viewport_size({"width": width, "height": 1000})
                        visit(login, "/admin/login/")
                        expect(login.locator("#id_username")).to_be_visible()
                        expect(login.locator("#id_password")).to_be_visible()
                        submit = login.locator('input[type="submit"]')
                        expect(submit).to_be_visible()
                        appearance=login.locator('html').get_attribute('data-theme')
                        assert submit.evaluate("node=>getComputedStyle(node).backgroundColor") == ("rgb(172, 197, 166)" if appearance=="dark" else "rgb(35, 83, 71)")
                        assert contrast(submit.evaluate("node=>getComputedStyle(node).color"),submit.evaluate("node=>getComputedStyle(node).backgroundColor"))>=4.5
                    login.screenshot(path=str(screenshots / "data-admin-login.png"), full_page=True)
                    assert not errors, f"Browser errors: {errors}"
                    completed.append("technical admin login keeps labelled fields, forest/sage submit and no JavaScript errors")
                    browser.close()
        finally:
            if server and server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)
            connections.close_all()

    for result in completed:
        print(f"Passed: {result}")


if __name__ == "__main__":
    main()
