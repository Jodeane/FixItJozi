"""Exercise admin → worker assignment and repair in Edge with isolated data."""
from pathlib import Path
import os
import re
import secrets
import subprocess
import sys

from browser_smoke import temporary_test_directory, wait_for_server, read_terminal_code

PROJECT = Path(__file__).resolve().parents[1]


def main():
    completed = []
    server = None
    with temporary_test_directory() as temporary:
        os.environ.update(DJANGO_SETTINGS_MODULE='fixitjozi.settings',DJANGO_DB_PATH=str(temporary/'roles.sqlite3'),
            DJANGO_MEDIA_ROOT=str(temporary/'media'),DJANGO_DEBUG='true',DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1')
        sys.path.insert(0,str(PROJECT))
        import django
        django.setup()
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.management import call_command
        from django.db import connections
        from core.models import PlatformAdministrator, Report, TeamMember, UserProfile
        from core.roles import apply_role
        from PIL import Image
        from playwright.sync_api import expect, sync_playwright
        call_command('migrate',verbosity=0)
        password = secrets.token_urlsafe(24)
        new_password = secrets.token_urlsafe(24)
        admin = get_user_model().objects.create_superuser('role-browser-admin','',password)
        TeamMember.objects.create(user=admin,role='admin')
        apply_role(admin,'admin')
        system_admin = get_user_model().objects.create_user('role-browser-system-admin',password=password)
        PlatformAdministrator.objects.create(user=system_admin,granted_by=admin)
        resident = get_user_model().objects.create_user('role-browser-resident')
        profile = UserProfile.objects.create(auth_user=resident,phone='+27820008888')
        job = Report.objects.create(user=profile,title='Repair the clinic entrance',issue_type='roads',description='Damaged road at the clinic.',address='Main Road, Midrand',neighbourhood='Halfway House',latitude=-25.9992,longitude=28.1263)
        other = get_user_model().objects.create_user('other-worker')
        TeamMember.objects.create(user=other,role='worker')
        other_job = Report.objects.create(title='A different workers job',issue_type='water',assigned_to=other,status='assigned')
        photo = temporary/'repair.png'
        Image.new('RGB',(640,400),'#b8cf81').save(photo)
        job.photo.save('before.png',SimpleUploadedFile('before.png',photo.read_bytes()))
        connections.close_all()
        screenshots = PROJECT.parent/'test-results/browser'
        screenshots.mkdir(parents=True,exist_ok=True)
        base = 'http://127.0.0.1:8767'
        errors = []
        try:
            with (temporary/'django.log').open('w',encoding='utf-8') as log:
                server = subprocess.Popen([sys.executable,'manage.py','runserver','127.0.0.1:8767','--noreload'],cwd=PROJECT,
                    env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                wait_for_server(server,base)
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless=True)
                    def context():
                        item = browser.new_context(viewport={'width':1440,'height':1000})
                        item.route(re.compile(r'^https://'),lambda route:route.abort())
                        item.on('page',lambda page:page.on('pageerror',lambda error:errors.append(str(error))))
                        return item
                    def visit(page,path):
                        response = page.goto(base+path,wait_until='load')
                        assert response and response.status < 400, path
                        dimensions = page.evaluate('''() => ({width: document.documentElement.scrollWidth, viewport: innerWidth,
                            wide: [...document.querySelectorAll('body *')].map(node => ({tag: node.tagName, className: String(node.className || ''),
                                width: Math.round(node.getBoundingClientRect().right), text: (node.innerText || '').slice(0, 50)}))
                                .filter(node => node.width > innerWidth + 1).slice(0, 5)})''')
                        assert dimensions['width'] <= dimensions['viewport'] + 1, f'Overflow on {path}: {dimensions}'
                    def sign_in(page,username,secret):
                        visit(page,'/accounts/team/login/')
                        page.locator('#id_username').fill(username)
                        page.locator('#id_password').fill(secret)
                        page.get_by_role('button',name='Sign in to workspace',exact=False).click()
                    admin_context = context()
                    admin_page = admin_context.new_page()
                    sign_in(admin_page,'role-browser-admin',password)
                    admin_page.wait_for_url('**/administration/')
                    assert admin_page.request.get(base+'/administration/users/').status == 403
                    system_context = context()
                    system_page = system_context.new_page()
                    sign_in(system_page,'role-browser-system-admin',password)
                    system_page.wait_for_url('**/platform/')
                    visit(system_page,'/platform/accounts/create/')
                    system_page.locator('#id_username').fill('created-worker')
                    system_page.locator('#id_first_name').fill('Test')
                    system_page.locator('#id_last_name').fill('Worker')
                    system_page.locator('#id_role').select_option('worker')
                    system_page.locator('#id_team').select_option('roads')
                    system_page.locator('#id_password1').fill(password)
                    system_page.locator('#id_password2').fill(password)
                    system_page.get_by_role('button',name='Create staff account',exact=True).click()
                    created_row = system_page.get_by_role('row',name=re.compile(r'Test Worker created-worker'))
                    expect(created_row).to_contain_text('Worker')
                    worker_id = created_row.get_by_role('link',name='Manage',exact=False).get_attribute('href').strip('/').split('/')[-1]
                    completed.append('System Administrator creates a worker account without admin privileges')
                    system_page.screenshot(path=str(screenshots/'desktop-system-users.png'),full_page=True)
                    visit(admin_page,'/administration/')
                    card = admin_page.locator('.staff-report').filter(has_text=job.title)
                    card.locator('select[name=status]').select_option('assigned')
                    card.locator('select[name=priority]').select_option('high')
                    card.locator('select[name=assigned_to]').select_option(worker_id)
                    card.locator('select[name=assigned_team]').select_option('roads')
                    card.locator('input[name=note]').fill('Assigned to the roads worker for inspection.')
                    card.get_by_role('button',name='Save update',exact=True).click()
                    expect(card.locator('.status')).to_have_text('Assigned')
                    expect(card.locator('select[name=priority]')).to_have_value('high')
                    worker_context = context()
                    worker_page = worker_context.new_page()
                    sign_in(worker_page,'created-worker',password)
                    worker_page.wait_for_url('**/accounts/password/')
                    worker_page.locator('#id_old_password').fill(password)
                    worker_page.locator('#id_new_password1').fill(new_password)
                    worker_page.locator('#id_new_password2').fill(new_password)
                    worker_page.get_by_role('button',name='Save new password',exact=True).click()
                    worker_page.wait_for_url('**/accounts/team/login/')
                    sign_in(worker_page,'created-worker',new_password)
                    worker_page.wait_for_url('**/worker/')
                    worker_page.locator('.job-map-disclosure summary').click()
                    expect(worker_page.locator('#worker-job-map')).to_have_attribute('data-job-pins','1')
                    expect(worker_page.locator('#worker-job-map')).to_have_attribute('data-map-mode','local',timeout=15000)
                    worker_page.locator('#worker-job-map .leaflet-marker-icon:not(.map-place)').click()
                    expect(worker_page.locator('.leaflet-popup-content')).to_contain_text(job.title)
                    expect(worker_page.locator('.worker-jobs')).to_contain_text(job.title)
                    expect(worker_page.locator('.worker-jobs')).to_contain_text('Priority: High')
                    expect(worker_page.locator('.worker-jobs')).not_to_contain_text(other_job.title)
                    assert worker_page.request.get(base+'/administration/users/').status == 403
                    session_info = worker_page.request.get(base+'/api/v1/session/').json()
                    assert session_info['role'] == 'worker' and not session_info['is_staff']
                    assert worker_page.request.post(base+f'/reports/{other_job.reference_number}/status/',form={'status':'in_progress','note':'Forbidden worker update'},headers={'X-CSRFToken':session_info['csrf_token']}).status == 403
                    completed.append('first-login password change, JWT worker sign-in and assigned-only workspace')
                    worker_page.get_by_role('button',name='Start work',exact=True).click()
                    expect(worker_page.locator('.worker-job .status')).to_have_text('In progress')
                    worker_page.screenshot(path=str(screenshots/'desktop-worker-jobs.png'),full_page=True)
                    worker_page.get_by_role('link',name='Open job',exact=False).click()
                    worker_page.wait_for_url(f'**/worker/reports/{job.reference_number}/')
                    expect(worker_page.locator('#worker-job-map')).to_have_attribute('data-job-pins','1')
                    worker_page.screenshot(path=str(screenshots/'desktop-worker-job-detail.png'),full_page=True)
                    expect(worker_page.locator('#repair-form')).to_be_visible()
                    expect(worker_page.locator('select[name=assigned_to]')).to_have_count(0)
                    expect(worker_page.locator('select[name=priority]')).to_have_count(0)
                    worker_page.locator('#repair-form input[name=photo]').set_input_files(photo)
                    worker_page.locator('#repair-form textarea[name=note]').fill('Repaired and checked the clinic entrance surface.')
                    worker_page.get_by_role('button',name='Save repair evidence',exact=True).click()
                    expect(worker_page.locator('.confirmation-state')).to_contain_text('Awaiting resident confirmation')
                    expect(worker_page.locator('.evidence-comparison img')).to_have_count(2)
                    expect(worker_page.locator('#repair-form')).to_have_count(0)
                    completed.append('assigned worker starts work, posts repair evidence and leaves confirmation to the resident')
                    neighbour_context = context()
                    neighbour_page = neighbour_context.new_page()
                    visit(neighbour_page,f'/reports/{job.reference_number}/')
                    neighbour_page.get_by_role('link',name='Sign in to add an observation',exact=True).click()
                    neighbour_page.locator('#id_phone').fill('0820000777')
                    neighbour_page.locator('form:has(input[name="action"][value="send"]) button[type="submit"]').click()
                    code = read_terminal_code(temporary/'django.log','+27820000777')
                    neighbour_page.locator('#id_code').fill(code)
                    neighbour_page.locator('form:has(input[name="action"][value="verify"]) button[type="submit"]').click()
                    neighbour_page.wait_for_url(f'**/reports/{job.reference_number}/')
                    neighbour_page.get_by_role('button',name='I have seen this issue too',exact=True).click()
                    expect(neighbour_page.locator('.verification-summary strong')).to_have_text('1')
                    expect(neighbour_page.locator('.verification-alert')).to_contain_text('administrator review')
                    visit(admin_page,'/administration/?community_review=1')
                    expect(admin_page.locator('.staff-report')).to_contain_text(job.title)
                    neighbour_page.get_by_role('button',name='Withdraw my observation',exact=True).click()
                    expect(neighbour_page.locator('.verification-summary strong')).to_have_text('0')
                    neighbour_page.get_by_role('button',name='I have seen this issue too',exact=True).click()
                    neighbour_page.screenshot(path=str(screenshots/'desktop-community-verification.png'),full_page=True)
                    visit(admin_page,'/administration/?community_review=1')
                    expect(admin_page.locator('.staff-report')).to_contain_text('Review this repair')
                    completed.append('neighbour terminal OTP sign-in, still-here observation, withdrawal and administrator repair-review queue')
                    for width in (375,320,820):
                        worker_page.set_viewport_size({'width':width,'height':900})
                        visit(worker_page,'/worker/?status=all')
                        if width == 375:
                            worker_page.screenshot(path=str(screenshots/'mobile-worker-jobs.png'),full_page=True)
                        visit(worker_page,f'/worker/reports/{job.reference_number}/')
                        if width == 375:
                            worker_page.screenshot(path=str(screenshots/'mobile-worker-job-detail.png'),full_page=True)
                        neighbour_page.set_viewport_size({'width':width,'height':900})
                        visit(neighbour_page,f'/reports/{job.reference_number}/')
                        if width == 375:
                            neighbour_page.screenshot(path=str(screenshots/'mobile-community-verification.png'),full_page=True)
                        admin_page.set_viewport_size({'width':width,'height':900})
                        visit(admin_page,'/administration/')
                        visit(admin_page,'/administration/departments/')
                        visit(admin_page,'/administration/workers/')
                        system_page.set_viewport_size({'width':width,'height':900})
                        visit(system_page,'/platform/accounts/')
                        visit(system_page,'/platform/departments/')
                        visit(system_page,'/platform/teams/')
                    completed.append('assigned-job map with local road fallback, job detail and community observations at desktop, tablet, 375px and 320px')
                    visit(system_page,f'/platform/accounts/{worker_id}/')
                    system_page.locator('#id_is_active').uncheck()
                    system_page.locator('input[name=confirm_access_change]').check()
                    system_page.get_by_role('button',name='Save access changes',exact=True).click()
                    visit(worker_page,'/worker/')
                    worker_page.wait_for_url('**/accounts/team/login/**')
                    expect(worker_page.locator('#id_username')).to_be_visible()
                    assert not worker_page.request.get(base+'/api/v1/session/').json()['authenticated']
                    completed.append('administrator deactivation immediately ends worker access')
                    assert not errors,errors
                    browser.close()
        finally:
            if server and server.poll() is None:
                server.terminate()
                server.wait(timeout=10)
            connections.close_all()
    print('\n'.join('Passed: '+item for item in completed))


if __name__ == '__main__':
    main()
