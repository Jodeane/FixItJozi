"""Administrator analytics and decoded QR → OTP → asset report, on isolated data."""
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import os
import re
import secrets
import subprocess
import sys

from browser_smoke import temporary_test_directory, wait_for_server, read_terminal_code

PROJECT = Path(__file__).resolve().parents[1]


def main():
    checks = []
    server = None
    with temporary_test_directory() as temporary:
        os.environ.update(DJANGO_SETTINGS_MODULE="fixitjozi.settings", DJANGO_DB_PATH=str(temporary/"insights.sqlite3"),
            DJANGO_MEDIA_ROOT=str(temporary/"media"), DJANGO_DEBUG="true", DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1")
        sys.path.insert(0,str(PROJECT))
        import django
        django.setup()
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections
        from django.utils import timezone
        from core.models import Report, RegisteredAsset
        from PIL import Image
        from playwright.sync_api import sync_playwright, expect
        import zxingcpp
        call_command("migrate", verbosity=0)
        password = secrets.token_urlsafe(24)
        get_user_model().objects.create_superuser("insights-browser-admin","",password)
        now = timezone.now()
        old = Report.objects.create(title="Old library road issue", issue_type="roads", neighbourhood="Vorna Valley")
        Report.objects.filter(pk=old.pk).update(created_at=now-timedelta(days=60))
        for hours in [24,48]:
            issue=Report.objects.create(title=f"Recorded repair {hours}", issue_type="roads", status="resolved", resolved_at=now-timedelta(days=1), neighbourhood="Vorna Valley")
            Report.objects.filter(pk=issue.pk).update(created_at=now-timedelta(days=1,hours=hours))
        connections.close_all()
        screenshots=PROJECT.parent/"test-results/browser"
        screenshots.mkdir(parents=True,exist_ok=True)
        base="http://127.0.0.1:8769"
        errors=[]
        try:
            with (temporary/"django.log").open("w",encoding="utf-8") as log:
                server=subprocess.Popen([sys.executable,"manage.py","runserver","127.0.0.1:8769","--noreload"],cwd=PROJECT,
                    env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                wait_for_server(server,base)
                def read_saved(model, **lookup):
                    # Playwright owns an event loop; use a separate thread for
                    # isolated fixture checks without disabling Django guards.
                    try:
                        return model.objects.get(**lookup)
                    finally:
                        connections.close_all()
                with ThreadPoolExecutor(max_workers=1) as database, sync_playwright() as p:
                    browser=p.chromium.launch(channel="msedge",headless=True)
                    def context(width=1440):
                        ctx=browser.new_context(viewport={"width":width,"height":1000})
                        ctx.route(re.compile(r"^https://"),lambda route:route.abort())
                        ctx.on("page",lambda page:page.on("pageerror",lambda error:errors.append(str(error))))
                        return ctx
                    def visit(page,path):
                        response=page.goto(base+path,wait_until="load")
                        assert response and response.status<400,path
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),f"Overflow: {path} at {page.viewport_size['width']}"
                    admin=context().new_page()
                    visit(admin,"/accounts/team/login/")
                    admin.locator("#id_username").fill("insights-browser-admin")
                    admin.locator("#id_password").fill(password)
                    admin.get_by_role("button",name="Sign in to workspace",exact=False).click()
                    admin.wait_for_url("**/administration/")
                    visit(admin,"/administration/analytics/")
                    admin.locator("#id_period").select_option("30")
                    admin.get_by_role("button",name="Update analytics",exact=True).click()
                    expect(admin.locator(".resolution-metrics")).to_contain_text("36.0 h")
                    expect(admin.locator(".ageing-report-list")).to_contain_text(old.title)
                    admin.screenshot(path=str(screenshots/"desktop-admin-analytics.png"),full_page=True)
                    checks.append("analytics filters, current backlog outside the reporting period, and recorded median/average")
                    visit(admin,"/administration/assets/")
                    admin.locator("#id_code").fill("MID-LIGHT-101")
                    admin.locator("#id_name").fill("Vorna Valley library light")
                    admin.locator("#id_asset_type").select_option("streetlight")
                    admin.locator("#id_category").select_option("electricity")
                    admin.locator("#id_address").fill("Library entrance, Vorna Valley, Midrand")
                    admin.locator("#id_neighbourhood").select_option("Vorna Valley")
                    admin.locator("#asset-map").click(position={"x":150,"y":120})
                    expect(admin.locator("#id_latitude")).not_to_have_value("")
                    admin.locator("#id_latitude").fill("-26.0091")
                    admin.locator("#id_longitude").fill("28.1124")
                    admin.locator("#id_longitude").dispatch_event("change")
                    expect(admin.locator("#asset-map")).to_have_attribute("data-asset-pin","ready")
                    admin.get_by_role("button",name="Register asset",exact=True).click()
                    admin.wait_for_url(re.compile(r"/administration/assets/\d+/$"))
                    asset=database.submit(read_saved,RegisteredAsset,code="MID-LIGHT-101").result()
                    asset_path=f"/assets/{asset.public_id}/"
                    expect(admin.locator(".asset-qr")).to_be_visible()
                    qr_image=Image.open(BytesIO(admin.locator(".asset-qr").screenshot())).convert("RGB")
                    decoded=zxingcpp.read_barcode(qr_image)
                    assert decoded and decoded.text==base+asset_path,"Generated QR failed independent read-back"
                    with admin.expect_download() as pending:
                        admin.get_by_role("link",name="Download QR SVG",exact=True).click()
                    assert pending.value.suggested_filename.endswith(".svg")
                    admin.screenshot(path=str(screenshots/"desktop-registered-asset.png"),full_page=True)
                    visit(admin,f"/administration/assets/{asset.pk}/label/")
                    expect(admin.get_by_role("button",name="Print label",exact=True)).to_be_visible()
                    pdf=admin.pdf(path=str(screenshots/"asset-label.pdf"),print_background=True)
                    assert pdf.startswith(b"%PDF-")
                    checks.append("map-based asset registration, downloadable SVG, independent QR decoding and printable PDF label")
                    resident=context(375).new_page()
                    response=resident.goto(decoded.text,wait_until="load")
                    assert response and response.status==200
                    expect(resident.locator("#asset-map")).to_have_attribute("data-asset-pin","ready")
                    resident.locator("#report-asset").click()
                    expect(resident.locator("#id_phone")).to_be_visible()
                    resident.locator("#id_phone").fill("0820000666")
                    resident.locator('form:has(input[name="action"][value="send"]) button[type="submit"]').click()
                    code=read_terminal_code(temporary/"django.log","+27820000666")
                    resident.locator("#id_code").fill(code)
                    resident.locator('form:has(input[name="action"][value="verify"]) button[type="submit"]').click()
                    resident.wait_for_url(re.compile(r"/resident/report/\?asset="))
                    expect(resident.locator("#id_asset_token")).to_have_value(str(asset.public_id))
                    expect(resident.locator("#id_latitude")).to_be_disabled()
                    expect(resident.locator("#id_address")).to_have_value(asset.address)
                    resident.locator("#wizard-next").click()
                    expect(resident.locator("#report-map")).to_be_visible()
                    expect(resident.locator("#use-location")).to_be_hidden()
                    resident.screenshot(path=str(screenshots/"mobile-qr-report-location.png"),full_page=True)
                    resident.locator("#wizard-next").click()
                    resident.locator("#wizard-next").click()
                    resident.locator("#id_title").fill("Library light is not working")
                    resident.locator("#id_description").fill("The registered light has been off since yesterday.")
                    resident.locator("#wizard-next").click()
                    expect(resident.locator("#report-review")).to_contain_text("MID-LIGHT-101")
                    resident.locator("#submit-report").click()
                    resident.wait_for_url(re.compile(r"/reports/JHB.*\?created=1"))
                    expect(resident.locator(".recorded-asset")).to_contain_text("MID-LIGHT-101")
                    saved=database.submit(read_saved,Report,title="Library light is not working").result()
                    assert saved.asset_id==asset.pk and saved.latitude==asset.latitude and saved.longitude==asset.longitude
                    assert saved.priority=="unreviewed"
                    checks.append("decoded QR link, terminal OTP return with asset context, locked registry location and saved asset report")
                    for width in [820,375,320]:
                        admin.set_viewport_size({"width":width,"height":1000})
                        for path in ["/administration/analytics/","/administration/assets/",f"/administration/assets/{asset.pk}/",f"/administration/assets/{asset.pk}/label/"]:
                            visit(admin,path)
                            if width==375 and path=="/administration/analytics/":
                                admin.screenshot(path=str(screenshots/"mobile-admin-analytics.png"),full_page=True)
                        resident.set_viewport_size({"width":width,"height":1000})
                        visit(resident,asset_path)
                    visit(admin,f"/administration/assets/{asset.pk}/")
                    admin.locator("#id_is_active").uncheck()
                    admin.get_by_role("button",name="Save asset",exact=True).click()
                    visit(resident,asset_path)
                    expect(resident.locator("#report-asset")).to_have_count(0)
                    expect(resident.get_by_text("This asset has been retired",exact=False)).to_be_visible()
                    checks.append("retired QR labels remain readable, with analytics/registry/label layouts at tablet, 375px and 320px")
                    assert not errors,errors
                    browser.close()
        finally:
            if server and server.poll() is None:
                server.terminate()
                server.wait(timeout=10)
            connections.close_all()
    print("\n".join("Passed: "+item for item in checks))


if __name__=="__main__":
    main()
