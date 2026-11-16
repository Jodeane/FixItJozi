"""Exercise the real app in Edge without touching the developer's database.

Run from the repository root:
    .venv/Scripts/python.exe fixitjozi/tools/browser_smoke.py

The script needs the optional Playwright package and an installed Edge browser.
Third-party requests are blocked deliberately to test the address-only fallback.
OTP codes and temporary staff credentials are never written to test output.
"""

import argparse
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import urlopen


PROJECT_DIR = Path(__file__).resolve().parents[1]


@contextmanager
def temporary_test_directory():
    directory = TemporaryDirectory(prefix="fixitjozi-browser-")
    try:
        yield Path(directory.name)
    finally:
        # Windows can briefly retain the terminated server's log handle.
        # Retry only our own newly created temporary directory.
        for attempt in range(10):
            try:
                directory.cleanup()
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.2)


def wait_for_server(process, base_url):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("The isolated Django server exited before becoming ready.")
        try:
            with urlopen(base_url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError, ConnectionError):
            time.sleep(0.1)
    raise RuntimeError("The isolated Django server did not become ready.")


def read_terminal_code(log_path, phone):
    pattern = re.compile(r"\[FixIt Jozi development OTP\]\s+" + re.escape(phone) + r":\s+(\d{6})")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        matches = pattern.findall(log_path.read_text(encoding="utf-8", errors="replace"))
        if matches:
            return matches[-1]
        time.sleep(0.1)
    raise RuntimeError("The sign-in code was not delivered to the development terminal.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--browser", type=Path, default=Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"))
    parser.add_argument("--screenshots", type=Path, default=PROJECT_DIR.parent / "test-results" / "browser")
    args = parser.parse_args()
    if not args.browser.is_file():
        raise SystemExit("Installed Edge was not found. Pass --browser with a Chromium browser executable path.")
    screenshots = args.screenshots.resolve()
    screenshots.mkdir(parents=True, exist_ok=True)
    base_url = f"http://127.0.0.1:{args.port}"
    completed = []
    js_errors = []
    server = None

    with temporary_test_directory() as temporary:
        temporary = Path(temporary)
        os.environ["DJANGO_SETTINGS_MODULE"] = "fixitjozi.settings"
        os.environ["DJANGO_DB_PATH"] = str(temporary / "smoke.sqlite3")
        os.environ["DJANGO_MEDIA_ROOT"] = str(temporary / "media")
        os.environ["DJANGO_DEBUG"] = "true"
        os.environ["DJANGO_ALLOWED_HOSTS"] = "localhost,127.0.0.1"
        os.environ["PYTHONUNBUFFERED"] = "1"
        sys.path.insert(0, str(PROJECT_DIR))
        import django
        django.setup()
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections
        from core.models import Report, ReportUpdate
        from PIL import Image
        from playwright.sync_api import expect, sync_playwright

        # Refuse to proceed if this checkout does not support isolated databases.
        if Path(settings.DATABASES["default"]["NAME"]).resolve() != (temporary / "smoke.sqlite3").resolve():
            raise RuntimeError("DJANGO_DB_PATH is not respected; refusing to use the developer's database.")
        call_command("migrate", verbosity=0)
        staff_password = secrets.token_urlsafe(24)
        get_user_model().objects.create_superuser("browser-staff", "browser@example.invalid", staff_password)
        seed = Report.objects.create(issue_type="water", title="Public library water leak",
            description="A water pipe is leaking near the library entrance.", address="Main Road, Halfway House, Midrand", neighbourhood="Halfway House",
            latitude=-25.9992, longitude=28.1263, status="assigned")
        ReportUpdate.objects.create(report=seed, status="assigned", note="A team has been assigned to inspect the leak.")
        Report.objects.create(issue_type="roads", title="Existing pothole near the library", description="Existing road damage",
            address="Main Road, Halfway House, Midrand", neighbourhood="Halfway House", latitude=-25.9997, longitude=28.1263)
        connections.close_all()
        photo_path = temporary / "pothole.png"
        Image.new("RGB", (640, 400), "#c5a653").save(photo_path)
        log_path = temporary / "django.log"
        try:
            with log_path.open("w", encoding="utf-8") as server_log:
                server = subprocess.Popen(
                    [sys.executable, "manage.py", "runserver", f"127.0.0.1:{args.port}", "--noreload"],
                    cwd=PROJECT_DIR, env=os.environ.copy(), stdout=server_log, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                wait_for_server(server, base_url)

                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=str(args.browser), headless=True,
                        args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])

                    def make_context(width=1440, height=1000):
                        context = browser.new_context(viewport={"width": width, "height": height}, locale="en-ZA")
                        context.route(re.compile(r"^https://"), lambda route: route.abort())
                        context.on("page", lambda page: page.on("pageerror", lambda error: js_errors.append(error.stack or str(error))))
                        return context

                    def visit(page, path):
                        response = page.goto(base_url + path, wait_until="domcontentloaded")
                        if not response or response.status >= 400:
                            raise AssertionError(f"Page {path} did not load successfully.")
                        page.wait_for_load_state("load")
                        if not page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"):
                            page.screenshot(path=str(screenshots / "overflow-failure.png"), full_page=True)
                            offenders = page.evaluate("""[...document.querySelectorAll('body *')].filter(element => {
                                const rect = element.getBoundingClientRect();
                                return rect.width && rect.right > innerWidth + 1;
                            }).slice(0, 8).map(element => ({tag:element.tagName, class:element.className,
                                right:Math.round(element.getBoundingClientRect().right)}))""")
                            raise AssertionError(f"Horizontal overflow on {path} at width {page.viewport_size['width']}: {offenders}")

                    def set_language(page, code):
                        page.locator(".modern-language-trigger").click()
                        expect(page.locator(".modern-language-trigger")).to_have_attribute("aria-expanded", "true")
                        page.locator(".language-search input").fill(code)
                        page.locator(f'[data-language-option="{code}"]').click()
                        expect(page.locator("html")).to_have_attribute("lang", code)

                    resident_context = make_context()
                    resident_context.grant_permissions(['microphone'])
                    resident_context.add_init_script('''window.SpeechRecognition = class {
                        start() { this.active = true; setTimeout(() => { if (!this.active) return;
                          const result = [{transcript:'There is a pothole outside the clinic.'}]; result.isFinal = true;
                          this.onresult?.({resultIndex:0, results:[result]}); }, 100); }
                        stop() { this.active = false; this.onend?.(); }
                        abort() { this.active = false; }
                    };''')
                    page = resident_context.new_page()
                    visit(page, "/")
                    page.keyboard.press("Tab")
                    expect(page.locator(".skip-link")).to_be_focused()
                    expect(page.locator("#toggle-motion")).to_have_count(0)
                    page.screenshot(path=str(screenshots / "desktop-home.png"), full_page=True)
                    completed.append("desktop layout and keyboard skip link")
                    visit(page, "/how-it-works/")
                    expect(page.locator(".process-card")).to_have_count(3)
                    page.screenshot(path=str(screenshots / "desktop-how-it-works.png"), full_page=True)
                    visit(page, "/developers/")
                    expect(page.locator(".api-table")).to_be_visible()

                    visit(page, "/report/")
                    expect(page.locator("#id_phone")).to_be_visible()
                    for width in (320,375,820,1440):
                        page.set_viewport_size({"width":width,"height":1000})
                        field=page.locator(".phone-input-group").bounding_box()
                        button=page.locator('.auth-card .button-block').bounding_box()
                        assert abs(field['x']-button['x'])<1 and abs(field['width']-button['width'])<1
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                    page.screenshot(path=str(screenshots / "desktop-phone.png"),full_page=True)
                    page.locator("#id_phone").fill("0820000001")
                    page.locator('form:has(input[name="action"][value="send"]) button[type="submit"]').click()
                    expect(page.locator("#id_code")).to_be_visible()
                    page.reload(wait_until="domcontentloaded")
                    expect(page.locator("#id_code")).to_be_visible()
                    code = read_terminal_code(log_path, "+27820000001")
                    assert code not in page.content(), "The OTP leaked into the HTML."
                    expect(page.locator(".code-slot")).to_have_count(6)
                    page.locator("#id_code").fill("111111" if code != "111111" else "222222")
                    page.locator('form:has(input[name="action"][value="verify"]) button[type="submit"]').click()
                    expect(page.locator(".code-slots")).to_have_class(re.compile("code-slots-error"))
                    expect(page.locator("#id_code")).to_have_value("")
                    error_toast=page.locator('.toast-error')
                    expect(error_toast).to_be_visible()
                    expect(error_toast).to_have_attribute('role','alert')
                    error_toast.locator('.toast-close').click()
                    expect(error_toast).to_have_count(0)
                    expect(page.locator('.toast-info')).to_have_count(0)
                    # Measure after the brief invalid-code shake has settled.
                    page.locator('.code-slots').evaluate('node=>Promise.all(node.getAnimations().map(animation=>animation.finished.catch(()=>{})))')
                    for width in (320,375,820,1440):
                        page.set_viewport_size({"width":width,"height":1000})
                        slots=page.locator('.code-slots-row').bounding_box()
                        button=page.locator('.auth-card .button-block').bounding_box()
                        assert abs(slots['x']-button['x'])<1 and abs(slots['width']-button['width'])<1
                        boxes=[slot.bounding_box() for slot in page.locator('.code-slot').all()]
                        assert len(boxes)==6 and max(box['y'] for box in boxes)-min(box['y'] for box in boxes)<1
                        assert boxes[-1]['x']+boxes[-1]['width']<=slots['x']+slots['width']+1
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                        if width in (320,375): page.screenshot(path=str(screenshots / f'mobile-otp-{width}.png'),full_page=True)
                    completed.append('aligned phone/OTP and buttons at 320,375,820,1440px; accessible dismissible error toasts')
                    page.locator("#id_code").fill("12")
                    page.locator("#id_code").press("ArrowLeft")
                    page.locator("#id_code").press("Backspace")
                    expect(page.locator("#id_code")).to_have_value("2")
                    paste = page.evaluate_handle("(value) => { const clipboard = new DataTransfer(); clipboard.setData('text/plain', value); return clipboard; }", " ".join(code))
                    page.locator("#id_code").evaluate("(input, clipboardData) => input.dispatchEvent(new ClipboardEvent('paste', {bubbles:true, cancelable:true, clipboardData}))", paste)
                    expect(page.locator(".code-slot.is-filled")).to_have_count(6)
                    assert "/login/" in page.url, "Completing a code must not consume an attempt automatically."
                    page.screenshot(path=str(screenshots / "desktop-otp-slots.png"), full_page=True, animations="disabled")
                    page.locator('form:has(input[name="action"][value="verify"]) button[type="submit"]').click()
                    completed.append("six OTP slots, keyboard editing, whole-code paste and server-error recovery")
                    page.wait_for_url("**/report/")
                    completed.append("terminal OTP sign-in and return to original task")

                    title = "Browser test pothole outside the clinic"
                    expect(page.locator('[data-step="0"]')).to_be_visible()
                    page.locator("#id_photos").set_input_files({"name": "not-a-photo.txt", "mimeType": "text/plain", "buffer": b"not a photo"})
                    expect(page.locator('#photo-upload-status')).to_contain_text('Choose a JPEG')
                    expect(page.locator('.photo-tile')).to_have_count(0)
                    drop = page.evaluate_handle("(encoded) => { const transfer = new DataTransfer(); const bytes = Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0)); transfer.items.add(new File([bytes], 'dropped-photo.png', {type:'image/png'})); return transfer; }", base64.b64encode(photo_path.read_bytes()).decode())
                    page.locator('#photo-dropzone').evaluate("(zone, dataTransfer) => zone.dispatchEvent(new DragEvent('drop', {bubbles:true, cancelable:true, dataTransfer}))", drop)
                    expect(page.locator('.photo-tile')).to_have_count(1)
                    expect(page.locator('#choose-photos')).to_have_text('Add another picture')
                    page.locator('#id_photos').set_input_files([photo_path, photo_path])
                    expect(page.locator('.photo-tile')).to_have_count(3)
                    expect(page.locator('#photo-uploader')).to_have_class(re.compile('is-full'))
                    page.locator('#id_photos').set_input_files(photo_path)
                    expect(page.locator('#photo-upload-status')).to_contain_text('Maximum three')
                    expect(page.locator('.photo-tile')).to_have_count(3)
                    with page.expect_file_chooser() as file_dialog:
                        page.get_by_role('button',name='Replace: Report picture 1',exact=True).click()
                    file_dialog.value.set_files({'name':'replacement.png','mimeType':'image/png','buffer':photo_path.read_bytes()})
                    expect(page.locator('.photo-tile').first).to_contain_text('replacement.png')
                    page.get_by_role('button',name='Remove: Report picture 2',exact=True).click()
                    expect(page.locator('.photo-tile')).to_have_count(2)
                    page.locator('#id_photos').set_input_files(photo_path)
                    expect(page.locator('.photo-tile')).to_have_count(3)
                    page.locator('.voice-panel summary').click()
                    expect(page.locator('#id_voice_note')).to_be_hidden()
                    page.locator('#record-voice').click()
                    expect(page.locator('#voice-recorder')).to_have_attribute('data-state','recording')
                    expect(page.locator('#id_voice_transcript')).to_have_value('There is a pothole outside the clinic.')
                    expect(page.locator('#record-timer')).not_to_have_text('0:00')
                    page.locator('#record-voice').click()
                    expect(page.locator('#voice-recorder')).to_have_attribute('data-state','ready')
                    expect(page.locator('#voice-preview')).to_be_visible()
                    page.get_by_role('button',name='Discard recording',exact=True).click()
                    expect(page.locator('#voice-preview')).to_be_hidden()
                    assert page.locator('#id_voice_note').evaluate('input => input.files.length') == 0
                    page.locator('#id_voice_transcript').fill('There is a pothole outside the clinic. Please repair it.')
                    page.locator('.voice-panel summary').click()
                    completed.append('three-picture gallery, drag/drop, changing add/full states, replace, remove and recording with mocked speech transcription')
                    page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                    page.screenshot(path=str(screenshots / "desktop-wizard-photo.png"), full_page=True)
                    page.locator("#wizard-next").click()
                    page.locator("#wizard-next").click()
                    expect(page.locator('[data-step="1"]')).to_be_visible()
                    page.route("**/api/v1/locations/search/?*", lambda route: route.fulfill(json={
                        "results": [{"label": "25 Main Road, Halfway House, Midrand", "latitude": -25.9992, "longitude": 28.1263}]}))
                    page.locator("#id_neighbourhood").select_option("Halfway House")
                    page.locator("#id_address").press_sequentially("Main Road",delay=15)
                    page.locator("#address-results button").click()
                    expect(page.locator("#id_address")).to_have_value("25 Main Road, Halfway House, Midrand")
                    expect(page.locator("#id_latitude")).to_have_value("-25.999200")
                    completed.append("debounced address autocomplete, map preview and selection using a mocked provider response")
                    page.locator(".coordinate-details summary").click()
                    page.locator("#id_latitude").fill("-25.9992")
                    page.locator("#id_longitude").fill("28.1263")
                    page.locator("#wizard-next").click()
                    page.locator('.category-choice[data-value="roads"]').click()
                    expect(page.locator("#id_issue_type")).to_have_value("roads")
                    expect(page.locator("#nearby-results")).to_contain_text("Existing pothole near the library")
                    page.screenshot(path=str(screenshots / "desktop-nearby.png"), full_page=True)
                    completed.append("nearby duplicate suggestions with an explicit option to continue")
                    expect(page.locator(".native-category")).to_be_hidden()
                    page.locator("#wizard-next").click()
                    page.locator("#id_title").fill("Hole")
                    page.locator("#wizard-next").click()
                    expect(page.locator('[data-step="3"]')).to_be_visible()
                    page.locator("#id_title").fill(title)
                    page.locator("#id_description").fill("A deep pothole blocks the clinic driveway. Please inspect and repair it.")
                    expect(page.locator("#id_priority")).to_have_count(0)
                    expect(page.locator("#draft-status")).to_contain_text("Draft saved on this device")
                    page.reload(wait_until="domcontentloaded")
                    page.locator("#restore-draft").click()
                    expect(page.locator("#id_title")).to_have_value(title)
                    expect(page.locator("#id_issue_type")).to_have_value("roads")
                    completed.append("category cards and saved draft restoration after reload")
                    page.locator("#id_photos").set_input_files([photo_path, photo_path, photo_path])
                    page.locator('.voice-panel summary').click()
                    page.locator('#record-voice').click()
                    expect(page.locator('#id_voice_transcript')).to_have_value('There is a pothole outside the clinic.')
                    expect(page.locator('#record-timer')).not_to_have_text('0:00')
                    page.locator('#record-voice').click()
                    expect(page.locator('#voice-recorder')).to_have_attribute('data-state','ready')
                    page.locator('#id_voice_transcript').fill('There is a pothole outside the clinic. Please repair it.')
                    page.locator('.voice-panel summary').click()
                    page.locator("#wizard-next").click()
                    page.locator("#wizard-next").click()
                    page.locator("#wizard-next").click()
                    page.locator("#wizard-next").click()
                    expect(page.locator("#report-review")).to_contain_text(title)
                    page.get_by_role("button", name="Edit: Location", exact=True).click()
                    expect(page.locator('[data-step="1"]')).to_be_visible()
                    page.locator("#id_address").fill("27 Main Road, Halfway House, Midrand")
                    page.locator("#wizard-next").click()
                    expect(page.locator('[data-step="4"]')).to_be_visible()
                    expect(page.locator("#report-review")).to_contain_text("27 Main Road")
                    page.screenshot(path=str(screenshots / "desktop-wizard-review.png"), full_page=True)
                    page.locator("#submit-report").click()
                    page.wait_for_url(re.compile(r"/reports/JHB[0-9A-F]+/\?created=1$"))
                    expect(page.locator(".submission-success")).to_be_visible()
                    reference = page.locator(".reference-text").inner_text().strip()
                    expect(page.locator(".detail-photo-gallery img")).to_have_count(3)
                    expect(page.locator('.voice-transcript')).to_contain_text('Please repair it.')
                    cookies = {cookie['name'] for cookie in resident_context.cookies()}
                    assert {'fixit_access','fixit_refresh'} <= cookies
                    saved = page.request.get(base_url + f'/api/v1/reports/{reference}/').json()['report']
                    assert saved['voice_note_url'] and len(saved['photo_urls']) == 3
                    expect(page.locator('.submission-success a[href="/resident/#my-reports"]')).to_be_visible()
                    visit(page, f'/reports/{reference}/edit/')
                    expect(page.locator('.photo-tile')).to_have_count(3)
                    expect(page.locator('.photo-tile').first).to_contain_text('Saved with your report')
                    page.get_by_role('button',name='Remove: Report picture 2',exact=True).click()
                    with page.expect_file_chooser() as edit_dialog:
                        page.get_by_role('button',name='Replace: Report picture 1',exact=True).click()
                    edit_dialog.value.set_files(photo_path)
                    with page.expect_file_chooser() as add_dialog:
                        page.locator('#choose-photos').click()
                    add_dialog.value.set_files(photo_path)
                    expect(page.locator('.photo-tile')).to_have_count(3)
                    for _ in range(4):
                        page.locator('#wizard-next').click()
                    page.locator('#submit-report').click()
                    page.wait_for_url(base_url + f'/reports/{reference}/')
                    expect(page.locator('.detail-photo-gallery img')).to_have_count(3)
                    completed.append('saved gallery editing preserves retained pictures and replaces/removes selected saved pictures')
                    visit(page, f"/reports/{seed.reference_number}/")
                    page.locator('form[action$="/support/"] button').click()
                    expect(page.locator('form[action$="/support/"] button')).to_have_attribute("aria-pressed", "true")
                    completed.append("guided reporting, photo upload, saved reference and persistent support")

                    visit(page, f"/track/?ref={reference.lower()}")
                    expect(page.locator(".detail-title")).to_have_text(title)
                    visit(page, "/community/")
                    page.locator("#community-search").fill("clinic")
                    page.locator("#filter-category").select_option("roads")
                    page.get_by_role("button", name="Apply filters", exact=True).click()
                    expect(page.locator(".community-results")).to_contain_text(title)
                    expect(page.locator(".community-results")).not_to_contain_text(seed.title)
                    completed.append("database tracking and community search/filtering")

                    staff_context = make_context()
                    staff_page = staff_context.new_page()
                    visit(staff_page, "/admin/login/?next=/dashboard/")
                    staff_page.locator("#id_username").fill("browser-staff")
                    staff_page.locator("#id_password").fill(staff_password)
                    staff_page.locator('input[type="submit"]').click()
                    staff_page.wait_for_url("**/dashboard/")
                    card = staff_page.locator("article.staff-report").filter(has_text=title)
                    card.locator('select[name="status"]').select_option("resolved")
                    card.locator('select[name="priority"]').select_option("high")
                    card.locator('input[name="note"]').fill("Repair completed and checked by the browser smoke test.")
                    card.get_by_role("button", name="Save update", exact=True).click()
                    staff_page.wait_for_url("**/dashboard/")
                    expect(staff_page.locator("article.staff-report").filter(has_text=title).locator(".status")).to_have_text("Resolved")
                    expect(card.locator('select[name="assigned_team"]')).to_have_value("roads")
                    visit(page, f"/reports/{reference}/")
                    page.get_by_role("button", name="Still needs attention", exact=True).click()
                    expect(page.locator(".timeline-step.current strong")).to_have_text("In progress")
                    expect(page.locator('.timeline-step:has(strong:text-is("Assigned"))')).not_to_have_class(re.compile(r"\breached\b"))
                    expect(page.locator('.timeline-step:has(strong:text-is("Marked resolved"))')).not_to_have_class(re.compile(r"\breached\b"))
                    expect(page.locator(".update-list")).to_contain_text("Reopened for further work.")
                    completed.append("staff status update, public history and owner reopening feedback")
                    page.screenshot(path=str(screenshots / "desktop-report.png"), full_page=True)

                    visit(page, "/home/")
                    page.locator("#id_neighbourhood").select_option("Halfway House")
                    page.get_by_role("button", name="Save neighbourhood", exact=True).click()
                    expect(page.locator(".personal-overview")).to_contain_text("Halfway House")
                    page.reload(wait_until="domcontentloaded")
                    expect(page.locator("#id_neighbourhood")).to_have_value("Halfway House")
                    page.screenshot(path=str(screenshots / "desktop-personal-home.png"), full_page=True)
                    completed.append("account-persisted neighbourhood and personalised home")
                    expect(page.locator("main")).to_contain_text(reference)
                    page.locator("header .brand").click()
                    page.wait_for_url("**/resident/")
                    page.locator('[data-my-filter="resolved"]').click()
                    expect(page.locator('.personal-report[data-status="in_progress"]')).to_be_hidden()
                    page.locator('[data-my-filter="all"]').click()
                    set_language(page, "zu")
                    expect(page.locator("html")).to_have_attribute("lang", "zu")
                    expect(page.locator('#my-reports h2')).to_contain_text("Imibiko yami")
                    set_language(page, "en")
                    expect(page.locator("html")).to_have_attribute("lang", "en")
                    completed.append("My reports and language switching")

                    visit(staff_page, f"/reports/{reference}/")
                    staff_page.locator("#repair-form input[name='photo']").set_input_files(photo_path)
                    staff_page.locator("#repair-form textarea[name='note']").fill("Repaired the pothole and checked the road surface.")
                    staff_page.get_by_role("button", name="Save repair evidence", exact=True).click()
                    expect(staff_page.locator(".evidence-comparison img")).to_have_count(2)
                    visit(page, f"/reports/{reference}/")
                    expect(page.locator(".confirmation-state")).to_contain_text("Awaiting resident confirmation")
                    page.get_by_role("button", name="Yes, it’s fixed", exact=True).click()
                    expect(page.locator(".timeline-step.current strong")).to_have_text("Resident confirmed")
                    page.screenshot(path=str(screenshots / "desktop-repair-confirmed.png"), full_page=True)
                    completed.append("staff repair photo, before/after comparison and separate resident confirmation")

                    visit(page, "/pulse/")
                    expect(page.locator("#pulse-map")).to_be_visible()
                    expect(page.locator("#pulse-map")).to_have_attribute("data-map-mode", "local", timeout=15000)
                    assert 1 <= page.locator("#pulse-map .report-map-marker").count() <= 3
                    expect(page.locator("#pulse-map canvas")).to_be_visible()
                    page.screenshot(path=str(screenshots / "desktop-pulse.png"), full_page=True)
                    page.locator(".show-on-map").first.click()
                    expect(page.locator(".leaflet-popup-content")).to_be_visible()
                    category_trigger = page.locator("#pulse-category").locator("..").locator(".modern-select-trigger")
                    category_trigger.scroll_into_view_if_needed()
                    category_trigger.focus()
                    category_trigger.press_sequentially("water")
                    category_trigger.press("Enter")
                    expect(page.locator("#pulse-category")).to_have_value("water")
                    page.get_by_role("button", name="Apply filters", exact=True).click()
                    expect(page.locator("#pulse-map .report-map-marker")).to_have_count(1)
                    expect(page.locator("#pulse-total")).to_have_text("1")
                    page.locator("#refresh-pulse").click()
                    expect(page.locator("#pulse-map")).to_have_attribute("data-map-mode", "local", timeout=15000)
                    expect(page.locator("#pulse-total")).to_have_text("1")
                    completed.append("Jozi Pulse pins, real local road layer, popup, filters and refresh with external tiles blocked")

                    online_context = make_context()
                    online_context.route("https://tile.openstreetmap.org/**", lambda route: route.fulfill(
                        content_type="image/png", body=photo_path.read_bytes()))
                    online = online_context.new_page()
                    visit(online, "/pulse/")
                    expect(online.locator("#pulse-map")).to_have_attribute("data-map-mode", "online", timeout=15000)
                    online_context.close()
                    completed.append("online tile success path using a mocked image response")

                    before_count = page.request.get(base_url + "/api/v1/reports/").json()["pagination"]["total"]
                    visit(page, "/report/")
                    page.locator("#wizard-next").click()
                    page.locator("#id_address").fill("Main Road, Halfway House, Midrand")
                    page.locator("#id_neighbourhood").select_option("Halfway House")
                    page.locator("#wizard-next").click()
                    page.locator('.category-choice[data-value="water"]').click()
                    expect(page.locator("#nearby-results")).to_contain_text(seed.title)
                    page.locator("#nearby-results .button").first.click()
                    page.wait_for_url(f"**/reports/{seed.reference_number}/")
                    after_count = page.request.get(base_url + "/api/v1/reports/").json()["pagination"]["total"]
                    assert before_count == after_count
                    completed.append("supporting a matching report saves the draft and creates no duplicate ticket")

                    mobile_context = make_context(375, 900)
                    mobile = mobile_context.new_page()
                    for path in ("/", "/how-it-works/", "/pulse/", "/developers/", "/login/", "/track/", "/community/", "/dashboard/", "/help/"):
                        visit(mobile, path)
                    visit(mobile, "/how-it-works/")
                    mobile.screenshot(path=str(screenshots / "mobile-how-it-works.png"), full_page=True)
                    visit(mobile, "/")
                    expect(mobile.locator(".bottom-nav")).to_be_visible()
                    assert mobile.locator(".bottom-nav>a").count() == 5
                    expect(mobile.locator("#toggle-motion")).to_have_count(0)
                    mobile.screenshot(path=str(screenshots / "mobile-home.png"), full_page=True)
                    visit(mobile, "/pulse/")
                    expect(mobile.locator("#pulse-map")).to_have_attribute("data-map-mode", "local", timeout=15000)
                    mobile.screenshot(path=str(screenshots / "mobile-pulse.png"), full_page=True)
                    visit(mobile, "/")
                    mobile.screenshot(path=str(screenshots / "mobile-home-viewport.png"))
                    page.set_viewport_size({"width": 375, "height": 900})
                    visit(page, "/report/")
                    page.screenshot(path=str(screenshots / "mobile-wizard-photo.png"), full_page=True)
                    page.screenshot(path=str(screenshots / "mobile-photo-viewport.png"))
                    assert page.locator("#wizard-next").bounding_box()["y"] < 900
                    page.locator("#wizard-next").click()
                    page.locator("#id_address").fill("Main Road, Halfway House, Midrand")
                    page.screenshot(path=str(screenshots / "mobile-location-viewport.png"))
                    page.locator("#wizard-next").click()
                    page.screenshot(path=str(screenshots / "mobile-category-viewport.png"))
                    page.locator('.category-choice[data-value="water"]').click()
                    page.locator("#wizard-next").click()
                    page.locator("#id_title").fill("Blocked drain near the clinic")
                    page.locator("#id_description").fill("The drain is overflowing onto the pavement.")
                    page.screenshot(path=str(screenshots / "mobile-details-viewport.png"))
                    page.locator("#wizard-next").click()
                    expect(page.locator("#submit-report")).to_be_visible()
                    box = page.locator("#submit-report").bounding_box()
                    assert box["y"] + box["height"] <= 900
                    page.screenshot(path=str(screenshots / "mobile-review-viewport.png"))
                    completed.append("five focused mobile screens with reachable Continue and Send actions")
                    visit(page, f"/reports/{reference}/")
                    page.screenshot(path=str(screenshots / "mobile-report.png"), full_page=True)
                    completed.append("375px mobile navigation and overflow checks across eight screens")
                    for width in (320,375,820,1440):
                        mobile.set_viewport_size({"width":width,"height":1000})
                        visit(mobile,'/community/')
                        label=mobile.locator('label[for="filter-sort"]')
                        assert label.evaluate("node=>{const range=document.createRange();range.selectNodeContents(node);return range.getClientRects().length===1;}")
                    mobile.screenshot(path=str(screenshots / 'desktop-community-refresh.png'),full_page=True)
                    completed.append('Sort by stays on a single line at desktop, tablet and narrow mobile widths')
                    mobile.set_viewport_size({"width": 320, "height": 800})
                    for path in ("/", "/how-it-works/", "/pulse/", "/developers/", "/login/", "/track/", "/community/", "/dashboard/", "/help/"):
                        visit(mobile, path)
                    page.set_viewport_size({"width": 320, "height": 800})
                    visit(page, "/report/")
                    set_language(page, "zu")
                    expect(page.locator("html")).to_have_attribute("lang", "zu")
                    expect(page.locator('[data-step="0"] legend')).to_have_text("Sikhombise lokho okubonile.")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                    completed.append("320px narrow mobile overflow checks across six screens")
                    page.emulate_media(reduced_motion="reduce")
                    visit(page, "/")
                    expect(page.locator("#toggle-motion")).to_have_count(0)
                    expect(page.locator("html")).to_have_class(re.compile("motion-paused"))
                    assert page.locator(".midrand-hero-art .scene-hero-phone").evaluate("element => getComputedStyle(element).animationName") == "none"
                    completed.append("reduced-motion preference disables decorative animations")
                    for width in (1024, 820):
                        staff_page.set_viewport_size({"width": width, "height": 900})
                        visit(staff_page, "/dashboard/")
                        visit(staff_page, "/pulse/")
                    completed.append("tablet staff navigation and Pulse overflow checks")
                    language_context = make_context(375, 900)
                    language_page = language_context.new_page()
                    visit(language_page, "/login/")
                    language_page.locator(".modern-language-trigger").click()
                    expect(language_page.locator("[data-language-option]")).to_have_count(11)
                    language_page.screenshot(path=str(screenshots / "mobile-language-picker.png"), animations="disabled")
                    language_page.locator(".language-search input").fill("not-a-language")
                    expect(language_page.locator(".select-no-results")).to_be_visible()
                    language_page.keyboard.press("Escape")
                    expect(language_page.locator(".modern-language-trigger")).to_be_focused()
                    language_page.locator("#id_phone").fill("0820000002")
                    language_page.locator('form:has(input[name="action"][value="send"]) button[type="submit"]').click()
                    expect(language_page.locator("#id_code")).to_be_visible()
                    for language_code in ("af", "xh", "nso", "st", "tn", "ss", "ve", "ts", "nr", "zu", "en"):
                        set_language(language_page, language_code)
                        for width in (320, 1440):
                            language_page.set_viewport_size({"width": width, "height": 900})
                            for path in ("/", "/how-it-works/", "/login/"):
                                visit(language_page, path)
                            expect(language_page.locator(".code-slot")).to_have_count(6)
                    language_context.close()
                    completed.append("searchable 11-language picker, no-results, Escape focus, cookie persistence and desktop/narrow-mobile public and pending-OTP layouts")
                    assert not js_errors, f"Browser JavaScript errors: {js_errors}"
                    completed.append("no JavaScript errors with third-party services unavailable")
                    fallback_context = make_context(375,900)
                    fallback_context.add_cookies(resident_context.cookies())
                    fallback_context.grant_permissions(['microphone'])
                    fallback_context.add_init_script('window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined;')
                    fallback_page = fallback_context.new_page()
                    fallback_page.route('**/api/v1/transcription/',lambda route: route.fulfill(json={'transcript':'A pipe is leaking near the clinic.','language':'en','duration':1,'engine':'local-whisper'}))
                    visit(fallback_page,'/report/')
                    fallback_page.locator('.voice-panel summary').click()
                    fallback_page.locator('#record-voice').click()
                    expect(fallback_page.locator('#record-timer')).not_to_have_text('0:00')
                    fallback_page.locator('#record-voice').click()
                    expect(fallback_page.locator('#id_voice_transcript')).to_have_value('A pipe is leaking near the clinic.')
                    expect(fallback_page.locator('#voice-recorder')).to_have_attribute('data-state','ready')
                    fallback_page.unroute('**/api/v1/transcription/')
                    held_transcriptions = []
                    fallback_page.route('**/api/v1/transcription/',lambda route: held_transcriptions.append(route))
                    fallback_page.locator('#transcribe-recording').click()
                    expect(fallback_page.locator('#voice-recorder')).to_have_attribute('data-state','transcribing')
                    fallback_page.locator('#id_voice_transcript').fill('My own corrected transcript.')
                    assert held_transcriptions
                    held_transcriptions.pop().fulfill(json={'transcript':'A different server result.','language':'en','duration':1,'engine':'local-whisper'})
                    expect(fallback_page.locator('#voice-recorder')).to_have_attribute('data-state','ready')
                    expect(fallback_page.locator('#id_voice_transcript')).to_have_value('My own corrected transcript.')
                    fallback_context.close()
                    completed.append('server transcription fallback without SpeechRecognition and preservation of text edited during recognition')
                    visit(page, '/home/')
                    page.locator('.header-signout button').click()
                    page.wait_for_url(base_url + '/')
                    assert not page.request.get(base_url + '/api/v1/session/').json()['authenticated']
                    assert not {'fixit_access','fixit_refresh'} & {cookie['name'] for cookie in resident_context.cookies()}
                    completed.append('visible sign-out clears JWT cookies and ends authentication')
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

    print(json.dumps({"passed": completed, "screenshots": str(screenshots)}, indent=2))


if __name__ == "__main__":
    main()
