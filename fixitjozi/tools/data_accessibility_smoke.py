"""Check device-side preparation, accessible appearance and real upload recovery.

Uses only a temporary database/media directory and installed Edge. No account
credentials, evidence contents or terminal codes are printed.
"""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from browser_smoke import temporary_test_directory, wait_for_server
from theme_smoke import contrast

PROJECT=Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:8784'


def main():
    server=None
    checks=[]
    with temporary_test_directory() as temporary:
        os.environ.update(DJANGO_SETTINGS_MODULE='fixitjozi.settings',DJANGO_DB_PATH=str(temporary/'features.sqlite3'),
            DJANGO_MEDIA_ROOT=str(temporary/'media'),DJANGO_DEBUG='true',DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1')
        sys.path.insert(0,str(PROJECT))
        import django
        django.setup()
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections
        from django.test import Client
        from core.models import Report,TeamMember,UserProfile
        from PIL import Image
        from playwright.sync_api import sync_playwright,expect

        assert Path(settings.DATABASES['default']['NAME']).resolve()==temporary/'features.sqlite3'
        call_command('migrate',verbosity=0)
        users=get_user_model()
        resident=users.objects.create_user('feature-resident')
        profile=UserProfile.objects.create(auth_user=resident,phone='+27820007777')
        worker=users.objects.create_user('feature-worker')
        TeamMember.objects.create(user=worker,role='worker',team='roads')
        admin=users.objects.create_superuser('feature-admin','',None)
        issue=Report.objects.create(user=profile,assigned_to=worker,issue_type='roads',status='assigned',title='Theme sample report',
            description='A broken pavement near the entrance.',address='Main Road, Midrand',neighbourhood='Halfway House',latitude=-25.9992,longitude=28.1263)
        def cookie(user):
            client=Client();client.force_login(user)
            return {'name':settings.SESSION_COOKIE_NAME,'value':client.cookies[settings.SESSION_COOKIE_NAME].value,'domain':'127.0.0.1','path':'/','sameSite':'Lax'}
        cookies={role:cookie(user) for role,user in [('resident',resident),('worker',worker),('admin',admin)]}
        connections.close_all()
        large=temporary/'large-photo.png'
        Image.effect_noise((3200,2400),100).convert('RGB').save(large)
        assert 5*1024*1024<large.stat().st_size<20*1024*1024
        tiny=temporary/'small.png';Image.new('RGB',(100,80),'#FFD758').save(tiny)
        rotated=temporary/'portrait.jpg'
        exif=Image.Exif();exif[274]=6
        Image.new('RGB',(2400,1200),'#2BBBD7').save(rotated,exif=exif,quality=95)
        screenshots=PROJECT.parent/'test-results/browser';screenshots.mkdir(parents=True,exist_ok=True)
        try:
            with (temporary/'django.log').open('w',encoding='utf-8') as log:
                server=subprocess.Popen([sys.executable,'manage.py','runserver','127.0.0.1:8784','--noreload'],cwd=PROJECT,
                    env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                wait_for_server(server,BASE)
                with sync_playwright() as p,ThreadPoolExecutor(max_workers=1) as database:
                    browser=p.chromium.launch(channel='msedge',headless=True)
                    errors=[]
                    def context(role=None,**options):
                        item=browser.new_context(viewport={'width':1440,'height':1000},reduced_motion='reduce',**options)
                        item.route(re.compile(r'^https://'),lambda route:route.abort())
                        item.on('page',lambda page:page.on('pageerror',lambda error:errors.append(str(error))))
                        if role:item.add_cookies([cookies[role]])
                        return item
                    def visit(page,path):
                        response=page.goto(BASE+path,wait_until='load')
                        assert response and response.status<400,path
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'Overflow at {path}'
                    def readable(page,selector):
                        for node in page.locator(selector).all():
                            if not node.is_visible():continue
                            colours=node.evaluate("""node=>{let parent=node,bg;while(parent){bg=getComputedStyle(parent).backgroundColor;if(!bg.endsWith(', 0)')&&bg!=='transparent')break;parent=parent.parentElement;}return [getComputedStyle(node).color,bg];}""")
                            assert contrast(*colours)>=4.5,f'Low contrast {selector}: {colours}'

                    public=context(color_scheme='dark');page=public.new_page()
                    for folder in ('core','accounts','residents','administration','workers'):
                        for source in (PROJECT/folder/'static').rglob('*.js'):
                            if 'vendor' not in source.parts and source.name!='offline-worker.js':
                                try:page.evaluate('code=>{new Function(code);}',source.read_text(encoding='utf-8'))
                                except Exception as error:raise AssertionError(f'Invalid script: {source.relative_to(PROJECT)}') from error
                    visit(page,'/')
                    expect(page.locator('html')).to_have_attribute('data-theme','dark')
                    page.locator('[data-theme-menu] summary').click()
                    page.locator('[data-theme-choice][value=light]').focus();page.keyboard.press('Space')
                    expect(page.locator('html')).to_have_attribute('data-theme','light')
                    page.keyboard.press('Escape');expect(page.locator('[data-theme-menu] summary')).to_be_focused()
                    page.reload();expect(page.locator('html')).to_have_attribute('data-theme','light')
                    second=public.new_page();visit(second,'/community/')
                    page.evaluate("FixItTheme.set('dark')")
                    expect(second.locator('html')).to_have_attribute('data-theme','dark')
                    page.evaluate("FixItTheme.set('auto')");page.emulate_media(color_scheme='light')
                    expect(page.locator('html')).to_have_attribute('data-theme','light')
                    page.emulate_media(color_scheme='dark');expect(page.locator('html')).to_have_attribute('data-theme','dark')
                    checks.append('device automatic mode, keyboard choices/Escape, reload persistence and cross-tab theme updates')

                    for role,paths in [(None,('/','/how-it-works/','/accounts/login/','/community/','/pulse/')),
                        ('resident',('/resident/','/resident/report/')),
                        ('admin',('/administration/','/administration/analytics/','/administration/assets/')),
                        ('worker',('/worker/',f'/worker/reports/{issue.reference_number}/'))]:
                        portal=context(role);screen=portal.new_page();visit(screen,'/');screen.evaluate("FixItTheme.set('dark')")
                        for width in (320,375,820,1440):
                            screen.set_viewport_size({'width':width,'height':1000})
                            for path in paths:
                                visit(screen,path)
                                readable(screen,'.button-primary,.text-link,.form-field>label,.page-heading h1,.auth-card h2,.team-page-heading h1,.status,.job-jump-nav a,.wizard-progress [aria-current=step] button>span,.theme-options label')
                            if width==375:screen.screenshot(path=str(screenshots/f'dark-{role or "public"}.png'),full_page=True)
                        if role=='worker':
                            upload=screen.locator('[data-file-upload]')
                            upload.locator('input[type=file]').set_input_files(str(large))
                            expect(upload).not_to_have_attribute('aria-busy','true')
                            expect(upload.locator('[data-file-message]')).to_contain_text('Less data to send')
                            assert upload.locator('input[type=file]').evaluate('input=>input.files[0].size')<large.stat().st_size*.5
                        portal.close()
                    checks.append('dark layouts and sampled 4.5:1 text contrast across public, resident, administrator and worker pages at four widths')

                    resident_context=context('resident');screen=resident_context.new_page();visit(screen,'/resident/report/')
                    screen.locator('#id_photos').set_input_files(str(large))
                    expect(screen.locator('.photo-tile')).to_have_count(1)
                    expect(screen.locator('#photo-uploader')).not_to_have_attribute('aria-busy','true')
                    result=screen.evaluate("""async()=>{const item=FixItPhotos.items()[0],bitmap=await createImageBitmap(item.file);return {size:item.file.size,original:item.originalSize,width:bitmap.width,height:bitmap.height,type:item.file.type};}""")
                    assert result['size']<result['original']*.5 and max(result['width'],result['height'])<=1600 and result['type']=='image/jpeg'
                    expect(screen.locator('.photo-data-saving')).to_be_visible()
                    await_draft=screen.evaluate("async()=>{await FixItDrafts.save();return (await FixItPhotos.snapshot())[0].blob.size;}")
                    assert await_draft==result['size']
                    screen.evaluate("FixItTheme.set('dark')")
                    assert screen.evaluate('FixItPhotos.items()[0].file.size')==result['size']
                    screen.screenshot(path=str(screenshots/'dark-compressed-photo.png'),full_page=True)
                    screen.evaluate("""async()=>{await navigator.serviceWorker.ready;if(!navigator.serviceWorker.controller)await new Promise(resolve=>navigator.serviceWorker.addEventListener('controllerchange',resolve,{once:true}));}""")
                    resident_context.set_offline(True);screen.reload(wait_until='load')
                    expect(screen.locator('.photo-tile')).to_have_count(1)
                    assert screen.evaluate('FixItPhotos.items()[0].file.size')==result['size']
                    expect(screen.locator('html')).to_have_attribute('data-theme','dark')
                    resident_context.set_offline(False)
                    checks.append('prepared photo bytes and remembered dark appearance survive an actual offline reload')
                    screen.locator('#id_photos').set_input_files(str(tiny));expect(screen.locator('.photo-tile')).to_have_count(2)
                    assert screen.evaluate('FixItPhotos.items()[1].file.size')==tiny.stat().st_size
                    screen.locator('#id_photos').set_input_files({'name':'bad.gif','mimeType':'image/gif','buffer':b'bad'})
                    expect(screen.locator('#photo-uploader')).to_have_class(re.compile('has-upload-error'))
                    expect(screen.locator('.photo-tile')).to_have_count(2)
                    checks.append('large original becomes a smaller 1600px JPEG before draft/submission; small originals stay small; invalid selection preserves prior pictures')
                    with screen.expect_file_chooser() as selection:
                        screen.get_by_role('button',name='Replace: Report picture 2',exact=True).click()
                    selection.value.set_files(str(rotated))
                    expect(screen.locator('#photo-uploader')).not_to_have_attribute('aria-busy','true')
                    orientation=screen.evaluate("""async()=>{const image=await createImageBitmap(FixItPhotos.items()[1].file);return [image.width,image.height];}""")
                    assert orientation==[800,1600],orientation
                    fallback=screen.evaluate("""async()=>{const original=HTMLCanvasElement.prototype.getContext;try{HTMLCanvasElement.prototype.getContext=()=>null;const input=FixItPhotos.items()[0].file;const result=await FixItPhotoProcessing.prepare(input);return result.fallback&&result.file.size===input.size;}finally{HTMLCanvasElement.prototype.getContext=original;}}""")
                    assert fallback
                    checks.append('camera orientation is retained and unavailable canvas preparation keeps an accepted original')

                    # Force a slow encoder: navigation must not use an unfinished original.
                    screen.evaluate("""()=>{const original=FixItPhotoProcessing.prepare;FixItPhotoProcessing.prepare=file=>new Promise(resolve=>{window.finishPreparation=async()=>resolve(await original(file));});}""")
                    screen.locator('#id_photos').set_input_files(str(tiny))
                    expect(screen.locator('#photo-uploader')).to_have_attribute('aria-busy','true')
                    screen.locator('#wizard-next').click()
                    expect(screen.locator('[data-step="0"]')).to_be_visible()
                    screen.evaluate('finishPreparation()')
                    expect(screen.locator('.photo-tile')).to_have_count(3)
                    checks.append('pending preparation blocks progression and keeps the three-picture limit')

                    # Exercise the real upload and its durable idempotency contract.
                    screen.locator('#wizard-next').click()
                    screen.locator('#id_address').fill('Main Road, Midrand')
                    screen.locator('#id_neighbourhood').select_option('Halfway House')
                    screen.evaluate("""()=>{for(const [name,value] of [['latitude','-25.9992'],['longitude','28.1263']]){const field=document.getElementById('id_'+name);field.value=value;field.dispatchEvent(new Event('change',{bubbles:true}));}}""")
                    screen.locator('#wizard-next').click();screen.locator('.category-choice[data-value=roads]').click();screen.locator('#wizard-next').click()
                    screen.locator('#id_title').fill('Compressed picture at entrance')
                    screen.locator('#id_description').fill('The damaged pavement needs attention.')
                    screen.locator('#wizard-next').click()
                    upload_states=[]
                    screen.expose_function('recordUploadStatus',lambda value:upload_states.append(value))
                    screen.evaluate("""()=>{const status=document.getElementById('report-upload-status');new MutationObserver(()=>recordUploadStatus(status.textContent).catch(()=>{})).observe(status,{childList:true,subtree:true,characterData:true});}""")
                    screen.locator('#submit-report').click();screen.wait_for_url('**/reports/**/?created=1')
                    def record_exists():
                        try:return Report.objects.filter(title='Compressed picture at entrance').count()
                        finally:connections.close_all()
                    assert database.submit(record_exists).result()==1
                    assert any('Uploading report' in state for state in upload_states),upload_states
                    assert any('Waiting for the server' in state for state in upload_states),upload_states
                    checks.append('prepared photos submit through the progress-enabled upload and create one persistent report')

                    blocked=context(color_scheme='dark')
                    blocked.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Blocked','SecurityError');}})")
                    blocked_page=blocked.new_page();visit(blocked_page,'/accounts/login/')
                    expect(blocked_page.locator('html')).to_have_attribute('data-theme','dark')
                    blocked_page.evaluate("FixItTheme.set('light')");expect(blocked_page.locator('html')).to_have_attribute('data-theme','light')
                    forced=context(forced_colors='active');forced_page=forced.new_page();visit(forced_page,'/accounts/login/')
                    forced_page.locator('#id_phone').focus();expect(forced_page.locator('#id_phone')).to_be_focused()
                    expect(forced_page.locator('[data-theme-menu] summary')).to_be_visible()
                    assert not errors,errors
                    checks.append('blocked preference storage degrades to a working in-page theme with no JavaScript errors')
                    browser.close()
        finally:
            if server and server.poll() is None:
                server.terminate()
                try:server.wait(timeout=10)
                except subprocess.TimeoutExpired:server.kill();server.wait(timeout=5)
            connections.close_all()
    for check in checks:print('Passed: '+check)


if __name__=='__main__':main()
