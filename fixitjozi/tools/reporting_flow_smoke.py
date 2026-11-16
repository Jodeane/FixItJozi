"""Exercise OTP, pin-address races, adaptive prompts and progress in disposable Edge fixtures."""
import os
from pathlib import Path
import re
import subprocess
import sys
from io import BytesIO
from datetime import timedelta
from unittest.mock import patch
from browser_smoke import temporary_test_directory, wait_for_server
from theme_smoke import contrast

PROJECT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8786'


def main():
    with temporary_test_directory() as temporary:
        database = temporary / 'flow.sqlite3'
        os.environ.update(DJANGO_SETTINGS_MODULE='fixitjozi.settings', DJANGO_DB_PATH=str(database),
            DJANGO_MEDIA_ROOT=str(temporary/'media'), DJANGO_DEBUG='true', DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1')
        sys.path.insert(0, str(PROJECT))
        import django
        django.setup()
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections
        from django.test import Client
        from django.urls import reverse
        from django.utils import timezone
        from core.models import OTP, UserProfile, Report, ReportUpdate
        from playwright.sync_api import sync_playwright, expect

        assert Path(settings.DATABASES['default']['NAME']).resolve() == database.resolve()
        call_command('migrate', verbosity=0)
        resident = get_user_model().objects.create_user('flow-review-resident')
        profile = UserProfile.objects.create(auth_user=resident, phone='+27820008889')
        issue = Report.objects.create(user=profile, issue_type='roads', status='in_progress',
            title='Damaged road near library', description='Synthetic browser review.',
            address='Main Road, Midrand', neighbourhood='Halfway House', latitude=-25.9992, longitude=28.1263)
        for status in ('logged', 'assigned', 'in_progress'):
            ReportUpdate.objects.create(report=issue, status=status)
        resident_client=Client(); resident_client.force_login(resident)
        otp_client=Client(HTTP_HOST='localhost')
        with patch('accounts.views.resident.deliver_otp'):
            otp_client.post(reverse('accounts:login'), {'action':'send','phone':'0820008890'})
        OTP.objects.filter(pk=otp_client.session['pending_otp_id']).update(created_at=timezone.now()-timedelta(seconds=65))

        def cookies(client):
            return [{'name': name, 'value': item.value, 'domain':'127.0.0.1', 'path':'/', 'sameSite':'Lax'}
                for name,item in client.cookies.items()]
        resident_cookies, otp_cookies = cookies(resident_client), cookies(otp_client)
        connections.close_all()
        screenshots=PROJECT.parent/'test-results/browser/reporting-flow'; screenshots.mkdir(parents=True,exist_ok=True)
        server=None
        try:
            with (temporary/'django.log').open('w',encoding='utf-8') as log:
                server=subprocess.Popen([sys.executable,'manage.py','runserver','127.0.0.1:8786','--noreload'],
                    cwd=PROJECT,env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                wait_for_server(server,BASE)
                with sync_playwright() as playwright:
                    browser=playwright.chromium.launch(channel='msedge',headless=True)
                    errors=[]
                    def context(cookies=(),theme='dark',width=1440):
                        ctx=browser.new_context(viewport={'width':width,'height':1000},reduced_motion='reduce')
                        ctx.add_init_script(f"if(location.origin==='{BASE}')localStorage.setItem('theme','{theme}');")
                        ctx.route(re.compile(r'^https://'),lambda route:route.abort())
                        ctx.add_cookies(cookies)
                        ctx.on('page',lambda page:page.on('pageerror',lambda error:errors.append(str(error))))
                        return ctx

                    otp=context(otp_cookies,width=375); page=otp.new_page()
                    page.goto(BASE+'/accounts/login/')
                    expect(page.get_by_role('button',name='Resend code')).to_be_enabled()
                    expect(page.locator('.auth-team-login')).to_have_count(0)
                    expect(page.locator('.toast')).to_have_count(0)
                    expect(page.locator('[data-code-time]')).to_have_text(re.compile(r'0:[0-5]\d'))
                    page.get_by_role('button',name='Resend code').click()
                    expect(page.locator('[data-code-time]')).to_have_text(re.compile(r'[12]:\d\d'))
                    expect(page.get_by_role('button',name='Resend code')).to_be_disabled()
                    page.screenshot(path=str(screenshots/'otp-375.png'),full_page=True)
                    otp.close()

                    ctx=context(resident_cookies); page=ctx.new_page()
                    page.route('**/api/v1/reports/nearby/?*',lambda route:route.fulfill(json={'results':[]}))
                    reverse_requests=[]
                    page.route('**/api/v1/locations/reverse/?*',lambda route:reverse_requests.append(route))
                    page.route('**/api/v1/locations/search/?*',lambda route:route.fulfill(json={'results':[
                        {'label':'703 Kite Street, Rabie Ridge, Midrand','latitude':-26.01,'longitude':28.16,'approximate':False}]}))
                    page.goto(BASE+'/resident/report/')
                    expect(page.locator('.js-wizard')).to_be_visible()
                    page.locator('#wizard-next').click()
                    expect(page.locator('[data-step-indicator="0"] .step-check')).to_be_visible()
                    active_circle=page.locator('[aria-current=step] .step-circle')
                    active_number=active_circle.locator('.step-number')
                    assert contrast(active_number.evaluate('node=>getComputedStyle(node).color'),
                        active_circle.evaluate('node=>getComputedStyle(node).backgroundColor'))>=4.5
                    page.locator('#report-map').click(position={'x':220,'y':130})
                    expect(page.locator('#id_address')).to_have_value(re.compile(r'^Map pin:'))
                    page.wait_for_timeout(600)
                    assert reverse_requests, 'Map pin did not request a nearby address.'
                    lat=page.locator('#id_latitude').input_value(); lon=page.locator('#id_longitude').input_value()
                    reverse_requests.pop().fulfill(json={'result':{'label':'Main Road, Halfway House, Midrand'}})
                    expect(page.locator('#id_address')).to_have_value('Main Road, Halfway House, Midrand')
                    assert page.locator('#id_latitude').input_value()==lat and page.locator('#id_longitude').input_value()==lon
                    page.locator('#report-map').click(position={'x':240,'y':150})
                    page.wait_for_timeout(600)
                    late=reverse_requests.pop()
                    page.locator('#id_address').fill('703 Kite Street Rabie Ridge Midrand')
                    try: late.fulfill(json={'result':{'label':'Old stale address'}})
                    except Exception: pass  # Aborted requests may already have left the browser.
                    expect(page.locator('#id_address')).to_have_value('703 Kite Street Rabie Ridge Midrand')
                    page.locator('#address-results button').click()
                    expect(page.locator('#id_address')).to_have_value('703 Kite Street, Rabie Ridge, Midrand')
                    expect(page.locator('#id_latitude')).to_have_value('-26.010000')
                    page.locator('#id_address').evaluate('node=>node.blur()')
                    page.evaluate("scrollTo({top:0,behavior:'instant'})")
                    page.screenshot(path=str(screenshots/'location-1440.png'),full_page=True)
                    page.locator('#wizard-next').click()
                    page.locator('.category-choice[data-value=water]').click();page.locator('#wizard-next').click()
                    expect(page.locator('#details-heading')).to_have_text('Tell us about the water problem.')
                    expect(page.locator('#id_description')).to_have_attribute('placeholder',re.compile('water is coming from'))
                    page.locator('#id_title').fill('My own title'); page.locator('#id_description').fill('My own observation')
                    page.locator('#wizard-back').click(); page.locator('.category-choice[data-value=roads]').click(); page.locator('#wizard-next').click()
                    expect(page.locator('#id_title')).to_have_value('My own title')
                    expect(page.locator('#id_description')).to_have_value('My own observation')
                    expect(page.locator('#details-heading')).to_have_text('Tell us about the road problem.')
                    page.locator('#wizard-next').click()
                    expect(page.locator('.wizard-progress li.completed')).to_have_count(4)
                    page.evaluate("scrollTo({top:0,behavior:'instant'})")
                    page.screenshot(path=str(screenshots/'review-1440.png'),full_page=True)
                    # A reviewed, invalid edit clears completion rather than falsely showing a tick.
                    page.locator('[data-go-step="3"]').click();page.locator('#id_title').fill('x')
                    expect(page.locator('[data-step-indicator="3"]')).not_to_have_class(re.compile('completed'))
                    page.locator('#wizard-next').click();expect(page.locator('[data-step="3"]')).to_be_visible()
                    ctx.close()

                    for theme in ('light','dark'):
                        ctx=context(resident_cookies,theme=theme);page=ctx.new_page()
                        for width in (320,375,1440):
                            page.set_viewport_size({'width':width,'height':1000})
                            for path,label in [('/','home'),('/how-it-works/','how'),(f'/reports/{issue.reference_number}/','tracking')]:
                                page.goto(BASE+path)
                                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'Overflow: {label} {width}'
                                if label=='tracking':
                                    expect(page.locator('.report-lifecycle [aria-current=step]')).to_have_count(1)
                                    expect(page.locator('.report-lifecycle .reached:not(.current) .icon')).to_have_count(2)
                                else:
                                    expect(page.locator('.civic-visual').first).to_be_visible()
                                    expect(page.locator('img[src*="report-snap"],img[src*="midrand-hero"]')).to_have_count(0)
                                if width in (375,1440):page.screenshot(path=str(screenshots/f'{label}-{theme}-{width}.png'),full_page=True)
                        page.emulate_media(reduced_motion='no-preference');page.goto(BASE+'/')
                        hero=page.locator('.civic-visual-hero')
                        expect(hero).to_have_class(re.compile('is-animating'))
                        focus=hero.locator('.scene-hero-phone')
                        assert focus.evaluate('node=>getComputedStyle(node).animationName')=='scene-phone-float'
                        before=focus.evaluate('node=>getComputedStyle(node).transform')
                        page.wait_for_timeout(900)
                        assert focus.evaluate('node=>getComputedStyle(node).transform')!=before,'Illustration did not visibly move.'
                        page.wait_for_timeout(5100)
                        assert hero.evaluate("node=>node.getAnimations({subtree:true}).some(item=>item.playState==='running'&&item.currentTime>5000)"),'The scene stopped instead of looping.'
                        for elapsed,phase in [(1000,'capture'),(5000,'location'),(9000,'repair')]:
                            hero.evaluate('(node,time)=>node.getAnimations({subtree:true}).forEach(item=>item.currentTime=time)',elapsed)
                            assert float(hero.locator(f'[data-scene-phase={phase}]').evaluate('node=>getComputedStyle(node).opacity'))>.9
                        if theme=='dark':
                            from PIL import Image
                            frames=[]
                            for elapsed in range(0,12000,500):
                                hero.evaluate('(node,time)=>node.getAnimations({subtree:true}).forEach(item=>{item.pause();item.currentTime=time;})',elapsed)
                                frames.append(Image.open(BytesIO(hero.screenshot())).convert('RGB'))
                            frames[0].save(screenshots/'neighbourhood-preview.gif',save_all=True,append_images=frames[1:],duration=500,loop=0)
                            hero.evaluate('node=>node.getAnimations({subtree:true}).forEach(item=>item.play())')
                        process=page.locator('.process-card .civic-visual').first
                        process.scroll_into_view_if_needed();expect(process).to_have_class(re.compile('is-animating'))
                        expect(hero).not_to_have_class(re.compile('is-animating'))
                        assert focus.evaluate('node=>getComputedStyle(node).animationPlayState')=='paused'
                        cards=page.locator('.process-card .civic-scene')
                        expect(cards.nth(0).locator('.scene-camera-phone')).to_have_count(1)
                        expect(cards.nth(1).locator('.scene-map-pin')).to_have_count(1)
                        expect(cards.nth(2).locator('.scene-worker-tool')).to_have_count(1)
                        page.emulate_media(reduced_motion='reduce')
                        expect(process).not_to_have_class(re.compile('is-animating'))
                        assert process.locator('.scene-camera-phone').evaluate('node=>getComputedStyle(node).animationName')=='none'
                        page.emulate_media(reduced_motion='no-preference');page.goto(BASE+'/how-it-works/')
                        process=page.locator('.process-card .civic-visual').first
                        process.scroll_into_view_if_needed();expect(process).to_have_class(re.compile('is-animating'))
                        page.emulate_media(reduced_motion='reduce')
                        expect(process).not_to_have_class(re.compile('is-animating'))
                        ctx.close()
                    assert not errors, 'Browser JavaScript errors occurred: '+str(errors)
                    browser.close()
        finally:
            if server:
                server.terminate();server.wait(timeout=10)
            connections.close_all()
    print('PASS: reporting/OTP flow, responsive themes, distinct SVG scenes, continuous motion, three hero phases, off-screen pause and reduced-motion support.')


if __name__=='__main__':
    main()
