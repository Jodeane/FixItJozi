"""Review rendered dark component states using disposable Edge/SQLite fixtures.

Checks ordinary cards/menus as layered forest surfaces, readable interactive
states, and light-mode recovery. Screenshots are ignored QA artifacts, not live
user data. No real credentials, verification codes or evidence are read.
"""
import os
from pathlib import Path
import re
import subprocess
import sys

from browser_smoke import temporary_test_directory, wait_for_server
from theme_smoke import contrast

PROJECT=Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:8785'

# Composite translucent backgrounds rather than treating their raw RGB as solid.
COLOURS="""node=>{
  const parse=value=>{const parts=value.match(/[\\d.]+/g).map(Number);return [...parts.slice(0,3),parts[3]??1];};
  const over=(front,back)=>front.slice(0,3).map((value,index)=>value*front[3]+back[index]*(1-front[3]));
  const chain=[];for(let parent=node;parent;parent=parent.parentElement)chain.unshift(parent);
  let background=[255,255,255];for(const parent of chain)background=over(parse(getComputedStyle(parent).backgroundColor),background);
  const foreground=over(parse(getComputedStyle(node).color),background);
  return {foreground:`rgb(${foreground.map(Math.round).join(',')})`,background:`rgb(${background.map(Math.round).join(',')})`,rgb:background};
}"""


def main():
    server=None
    results=[]
    with temporary_test_directory() as temporary:
        database=temporary/'dark-review.sqlite3'
        os.environ.update(DJANGO_SETTINGS_MODULE='fixitjozi.settings',DJANGO_DB_PATH=str(database),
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
        from playwright.sync_api import sync_playwright,expect

        assert Path(settings.DATABASES['default']['NAME']).resolve()==database.resolve(),'Disposable database required.'
        call_command('migrate',verbosity=0)
        users=get_user_model()
        resident=users.objects.create_user('dark-review-resident')
        profile=UserProfile.objects.create(auth_user=resident,phone='+27820008888')
        worker=users.objects.create_user('dark-review-worker')
        TeamMember.objects.create(user=worker,role='worker',team='roads')
        administrator=users.objects.create_superuser('dark-review-admin','',None)
        issue=Report.objects.create(user=profile,assigned_to=worker,issue_type='roads',status='assigned',
            title='Dark review pavement',description='Damaged paving beside a public entrance.',
            address='Main Road, Midrand',neighbourhood='Halfway House',latitude=-25.9992,longitude=28.1263)

        def session(user):
            client=Client();client.force_login(user)
            return {'name':settings.SESSION_COOKIE_NAME,'value':client.cookies[settings.SESSION_COOKIE_NAME].value,
                'domain':'127.0.0.1','path':'/','sameSite':'Lax'}

        sessions={role:session(user) for role,user in [('resident',resident),('worker',worker),('admin',administrator)]}
        connections.close_all()
        screenshots=PROJECT.parent/'test-results/browser/dark-review';screenshots.mkdir(parents=True,exist_ok=True)
        try:
            with (temporary/'django.log').open('w',encoding='utf-8') as log:
                server=subprocess.Popen([sys.executable,'manage.py','runserver','127.0.0.1:8785','--noreload'],
                    cwd=PROJECT,env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                wait_for_server(server,BASE)
                with sync_playwright() as p:
                    browser=p.chromium.launch(channel='msedge',headless=True)
                    errors=[]

                    def context(role=None):
                        item=browser.new_context(viewport={'width':1440,'height':1000},color_scheme='light',reduced_motion='reduce')
                        item.add_init_script("if(location.origin==='http://127.0.0.1:8785')localStorage.setItem('theme','dark');")
                        item.route(re.compile(r'^https://'),lambda route:route.abort())
                        item.on('page',lambda page:page.on('pageerror',lambda error:errors.append(str(error))))
                        if role:item.add_cookies([sessions[role]])
                        return item

                    def visit(page,path):
                        response=page.goto(BASE+path,wait_until='load')
                        assert response and response.status<400,f'Failed page {path}'
                        expect(page.locator('html')).to_have_attribute('data-theme','dark')
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'Overflow on {path}'

                    def readable(page,selectors,minimum=4.5):
                        for node in page.locator(selectors).all():
                            if not node.is_visible() or node.is_disabled():continue
                            if node.evaluate("node=>Number(getComputedStyle(node).opacity)<0.99"):continue
                            colours=node.evaluate(COLOURS)
                            tag=node.evaluate('node=>node.tagName+"."+node.className')
                            assert contrast(colours['foreground'],colours['background'])>=minimum, f'Unreadable state: {tag}: {colours}'

                    def neutral(page,selectors):
                        for node in page.locator(selectors).all():
                            if not node.is_visible():continue
                            rgb=node.evaluate(COLOURS)['rgb']
                            assert max(rgb)<110 and rgb[1]>=rgb[0] and rgb[2]>=rgb[0], f'Ordinary surface is bright or tinted: {selectors}: {rgb}'

                    def capture(page,name):
                        # Full-page captures otherwise draw sticky/fixed chrome at
                        # the previous viewport's document offset after form focus.
                        page.evaluate('scrollTo(0,0)')
                        page.screenshot(path=str(screenshots/name),full_page=True)

                    normal_surfaces='.panel,.auth-card,.offline-draft-panel,.community-verification,.job-jump-nav a,.insight-panel,.asset-panel,.process-card'
                    normal_text='.button-primary,.button-secondary,.button-quiet,.text-button,.job-jump-nav a,.field-help,.optional,.detail-meta,.report-card h3,.insight-table th,.insight-table td,.midrand-hero h1 em,.personal-welcome em,.hero-kicker,.hero-art-note'
                    for role,paths in [(None,('/','/how-it-works/','/accounts/login/','/community/')),
                        ('resident',('/resident/','/resident/report/',f'/reports/{issue.reference_number}/')),
                        ('admin',('/administration/','/administration/analytics/','/administration/assets/')),
                        ('worker',('/worker/',f'/worker/reports/{issue.reference_number}/'))]:
                        portal=context(role);page=portal.new_page()
                        for width in (320,375,820,1440):
                            page.set_viewport_size({'width':width,'height':1000})
                            for path in paths:
                                visit(page,path);neutral(page,normal_surfaces);readable(page,normal_text)
                                if role is None and path in ('/','/how-it-works/') and width in (375,1440):
                                    capture(page,f'{"home" if path=="/" else "how-it-works"}-{width}.png')
                            if width in (320,375):
                                page.locator('[data-theme-menu] summary').click()
                                menu=page.locator('.theme-options')
                                expect(menu).to_be_visible();neutral(page,'.theme-options');readable(page,'.theme-options label')
                                box=menu.bounding_box()
                                assert box['x']>=8 and box['x']+box['width']<=width-8,'Appearance panel leaves the viewport.'
                                assert box['y']>=0 and box['y']+box['height']<=1000,'Appearance panel leaves the viewport.'
                                # This click also catches worker sticky navigation covering the popup.
                                page.locator('[data-theme-choice][value=dark]').click()
                                page.keyboard.press('Escape')
                                if role:
                                    glyph=page.locator('.header-signout .icon')
                                    expect(glyph).to_be_visible()
                                    assert glyph.bounding_box()['width']>=12,'Mobile sign-out glyph is missing.'
                                    expect(page.locator('.header-signout button')).to_have_accessible_name('Sign out')
                            capture(page,f'{role or "public"}-{width}.png')
                        portal.close()
                    results.append('layered forest surfaces and readable secondary text across all roles at 320,375,820,1440px')

                    portal=context('resident');page=portal.new_page();visit(page,'/resident/report/')
                    page.locator('[data-theme-menu] summary').click()
                    neutral(page,'.theme-options');readable(page,'.theme-options label,.theme-options legend')
                    page.keyboard.press('Escape')
                    expect(page.locator('[data-theme-menu] summary')).to_be_focused()
                    secondary=page.locator('#wizard-back')
                    # Back is intentionally disabled at the first step; check an active secondary control instead.
                    page.locator('#wizard-next').click()
                    secondary=page.locator('#wizard-back');secondary.hover();readable(page,'#wizard-back')
                    page.locator('#id_neighbourhood').select_option('Halfway House')
                    page.locator('#wizard-next').click()
                    page.locator('.category-choice[data-value=roads]').click()
                    readable(page,'.category-choice[aria-pressed=true]')
                    capture(page,'selected-category.png')
                    page.locator('#wizard-back').click()
                    trigger=page.locator('[data-step="1"] .modern-select-trigger').first
                    trigger.click()
                    neutral(page,'.modern-select-popover');readable(page,'.modern-select-option')
                    page.keyboard.press('ArrowDown');page.keyboard.press('Escape')
                    page.evaluate("FixItToasts.show('Please review the selected field.',{tone:'error'})")
                    neutral(page,'.toast');readable(page,'.toast-message')
                    capture(page,'error-toast.png')
                    page.evaluate("FixItTheme.set('light')")
                    colours=page.locator('body').evaluate(COLOURS)['rgb']
                    assert min(colours)>220,'Light mode did not restore a light canvas.'
                    readable(page,'.button-primary,.button-secondary,.form-field>label')
                    capture(page,'light-unchanged.png')
                    results.append('theme menu, hovered secondary action, selected category, select options, error toast and light recovery remain readable')

                    public=context();login=public.new_page();visit(login,'/')
                    login.locator('.skip-link').focus();readable(login,'.skip-link')
                    visit(login,'/accounts/login/')
                    login.locator('#id_phone').fill('0820000999')
                    login.locator('form:has(input[name=action][value=send]) button[type=submit]').click()
                    expect(login.locator('.code-slot')).to_have_count(6)
                    login.locator('#id_code').fill('0')
                    readable(login,'.code-slot.is-filled .code-slot-digit')
                    login.locator('#id_code').evaluate("node=>node.dispatchEvent(new Event('invalid'))")
                    readable(login,'.code-slot.is-filled .code-slot-digit')
                    neutral(login,'.auth-card')
                    login.locator('#id_code').fill('')
                    capture(login,'otp-error.png')
                    results.append('filled OTP digit and error state remain legible without exposing a verification code')
                    assert not errors,errors
                    browser.close()
        finally:
            if server and server.poll() is None:
                server.terminate()
                try:server.wait(timeout=10)
                except subprocess.TimeoutExpired:server.kill();server.wait(timeout=5)
            connections.close_all()
    for result in results:print('Passed: '+result)


if __name__=='__main__':main()
