"""Exercise real offline reload, blobs and lost-response recovery in isolated Edge."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import os
import re
import secrets
import subprocess
import sys
import wave

from browser_smoke import temporary_test_directory, wait_for_server, read_terminal_code

PROJECT=Path(__file__).resolve().parents[1]


def main():
    checks=[]
    server=None
    with temporary_test_directory() as temporary:
        os.environ.update(DJANGO_SETTINGS_MODULE='fixitjozi.settings',DJANGO_DB_PATH=str(temporary/'offline.sqlite3'),
            DJANGO_MEDIA_ROOT=str(temporary/'media'),DJANGO_DEBUG='true',DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1')
        sys.path.insert(0,str(PROJECT))
        import django
        django.setup()
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import connections
        from core.models import Report,ReportUpdate,ReportEditReceipt
        from PIL import Image
        from playwright.sync_api import sync_playwright,expect
        call_command('migrate',verbosity=0)
        other=get_user_model().objects.create_user('offline-other-account')
        files=[]
        for index,color in enumerate(['#6b8c51','#829cc2','#b69e5b']):
            path=temporary/f'picture-{index}.png'
            Image.new('RGB',(100,80),color).save(path)
            files.append(str(path))
        audio=temporary/'recording.wav'
        with wave.open(str(audio),'wb') as output:
            output.setnchannels(1); output.setsampwidth(2); output.setframerate(16000); output.writeframes(b'\x00\x00'*1600)
        base='http://127.0.0.1:8771'
        screenshots=PROJECT.parent/'test-results/browser'
        screenshots.mkdir(parents=True,exist_ok=True)
        try:
            with (temporary/'django.log').open('w',encoding='utf-8') as log:
                server=subprocess.Popen([sys.executable,'manage.py','runserver','127.0.0.1:8771','--noreload'],cwd=PROJECT,
                    env=os.environ.copy(),stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                wait_for_server(server,base)
                def query(model, **lookup):
                    try:
                        return list(model.objects.filter(**lookup).values())
                    finally:
                        connections.close_all()
                with ThreadPoolExecutor(max_workers=1) as database,sync_playwright() as p:
                    browser=p.chromium.launch(channel='msedge',headless=True)
                    context=browser.new_context(viewport={'width':375,'height':900})
                    context.add_init_script("Object.defineProperty(crypto,'randomUUID',{value:undefined,configurable:true});")
                    context.route(re.compile(r'^https://'),lambda route:route.abort())
                    page=context.new_page()
                    errors=[]
                    page.on('pageerror',lambda error:errors.append(str(error)))
                    page.goto(base+'/resident/report/')
                    page.locator('#id_phone').fill('0820000555')
                    page.locator('form:has(input[name="action"][value="send"]) button[type="submit"]').click()
                    code=read_terminal_code(temporary/'django.log','+27820000555')
                    page.locator('#id_code').fill(code)
                    page.locator('form:has(input[name="action"][value="verify"]) button[type="submit"]').click()
                    page.wait_for_url('**/resident/report/')
                    page.evaluate("""async()=>{ await navigator.serviceWorker.ready;
                      if (!navigator.serviceWorker.controller) await new Promise(resolve=>navigator.serviceWorker.addEventListener('controllerchange',resolve,{once:true})); }""")
                    expect(page.locator('#save-full-draft')).to_be_enabled()
                    owner=page.locator('body').get_attribute('data-account-key')
                    key='fixitjozi-report-'+owner
                    page.locator('#id_photos').set_input_files(files)
                    page.locator('#id_voice_note').set_input_files(str(audio))
                    page.locator('.voice-panel summary').click()
                    page.locator('#id_voice_transcript').fill('The pavement is broken at the library.')
                    page.locator('#wizard-next').click()
                    page.locator('#id_address').fill('Library entrance, Halfway House, Midrand')
                    page.locator('#id_neighbourhood').select_option('Halfway House')
                    page.evaluate("""()=>{for(const [name,value] of [['latitude','-25.9992'],['longitude','28.1263']]){
                      const input=document.getElementById('id_'+name);input.value=value;input.dispatchEvent(new Event('change',{bubbles:true}));}}""")
                    page.locator('#wizard-next').click()
                    page.locator('.category-choice[data-value="roads"]').click()
                    page.locator('#wizard-next').click()
                    page.locator('#id_title').fill('Offline pavement at library')
                    page.locator('#id_description').fill('Broken paving on the entrance path.')
                    page.locator('#save-full-draft').click()
                    expect(page.locator('#draft-status')).to_contain_text('Draft saved on this device')
                    summary=page.evaluate("""async key=>{const row=await FixItDraftStore.read('drafts',key);return {
                      count:row.photos.length,bytes:row.photos.reduce((sum,picture)=>sum+picture.blob.size,0),
                      audio:row.audio.blob.size,latitude:row.values.latitude};} """,key)
                    assert summary['count']==3 and summary['bytes']>0 and summary['audio']>0 and summary['latitude']=='-25.9992'
                    context.set_offline(True)
                    page.reload(wait_until='load')
                    expect(page.locator('body')).to_have_attribute('data-offline-shell','true')
                    expect(page.locator('#photo-gallery img')).to_have_count(3)
                    assert page.locator('#photo-gallery img').evaluate_all('(images)=>images.every(image=>image.complete && image.naturalWidth>0)')
                    expect(page.locator('#id_title')).to_have_value('Offline pavement at library')
                    expect(page.locator('#id_latitude')).to_have_value('-25.9992')
                    assert page.locator('#id_voice_note').evaluate('(input)=>input.files[0].size')>0
                    cache_keys=page.evaluate('async()=>{const keys=await caches.keys();return (await Promise.all(keys.map(async key=>(await (await caches.open(key)).keys()).map(request=>new URL(request.url).pathname)))).flat();}')
                    assert '/offline/report/' in cache_keys
                    assert not any(path.startswith(('/api/','/accounts/','/media/','/administration/')) for path in cache_keys)
                    checks.append('three picture blobs, recording, text and exact location survive a real offline reload; cached pages contain no account/API/media responses')
                    page.locator('#wizard-next').click(); page.locator('#wizard-next').click(); page.locator('#wizard-next').click(); page.locator('#wizard-next').click()
                    page.locator('#submit-report').click()
                    expect(page.locator('#draft-delivery')).to_contain_text('Waiting for a connection')
                    page.screenshot(path=str(screenshots/'mobile-offline-pending.png'),full_page=True)
                    attempts=[]
                    def lose_reply(route):
                        attempts.append(1)
                        response=route.fetch()
                        assert response.status==201
                        route.abort()
                    page.route('**/api/v1/reports/',lose_reply)
                    context.set_offline(False)
                    expect(page.locator('#draft-delivery')).to_contain_text('Delivery could not be confirmed',timeout=15000)
                    context.set_offline(True)
                    page.reload(wait_until='load')
                    expect(page.locator('#draft-delivery')).to_contain_text('Waiting for a connection')
                    page.unroute('**/api/v1/reports/',lose_reply)
                    context.set_offline(False)
                    page.wait_for_url(re.compile(r'/reports/JHB.*\?created=1'))
                    assert len(attempts)==1
                    rows=database.submit(query,Report,title='Offline pavement at library').result()
                    assert len(rows)==1 and rows[0]['latitude']==-25.9992
                    saved=rows[0]; reference=saved['reference_number']
                    assert page.evaluate('async key=>!(await FixItDraftStore.read("drafts",key))',key)
                    checks.append('an explicitly queued send resumes online; a lost successful response is recovered by receipt after offline reload, without a second POST')
                    edit=f'/resident/reports/{reference}/edit/'
                    page.goto(base+edit)
                    expect(page.locator('#save-full-draft')).to_be_enabled()
                    for _ in range(3): page.locator('#wizard-next').click()
                    page.locator('#id_description').fill('Updated after a second look at the same pavement.')
                    page.locator('#save-full-draft').click()
                    expect(page.locator('#draft-status')).to_contain_text('Draft saved on this device')
                    context.set_offline(True); page.reload(wait_until='load')
                    expect(page.locator('#photo-gallery img')).to_have_count(3)
                    page.get_by_role('button',name='Remove: Report picture 1',exact=True).click()
                    page.locator('#id_photos').set_input_files(files[0])
                    page.locator('#save-full-draft').click()
                    expect(page.locator('#draft-status')).to_contain_text('Draft saved on this device')
                    for _ in range(4): page.locator('#wizard-next').click()
                    page.locator('#submit-report').click()
                    cookies=context.cookies()
                    context.clear_cookies()
                    context.set_offline(False)
                    expect(page.locator('#draft-sign-in')).to_be_visible(timeout=15000)
                    # A different server identity must not receive this draft.
                    page.route('**/api/v1/session/',lambda route:route.fulfill(json={'authenticated':True,'account_key':str(other.pk),'csrf_token':'not-used'}))
                    page.locator('#retry-submission').click()
                    expect(page.locator('#draft-delivery')).to_contain_text('account that saved')
                    assert not database.submit(query,ReportEditReceipt,report_id=saved['id']).result()
                    page.unroute('**/api/v1/session/')
                    context.add_cookies(cookies)
                    page.locator('#retry-submission').click()
                    page.wait_for_url(re.compile('^'+re.escape(base)+'/reports/'+reference+r'/(?:\?.*)?$'))
                    assert len(database.submit(query,ReportEditReceipt,report_id=saved['id']).result())==1
                    assert len(database.submit(query,ReportUpdate,report_id=saved['id'],kind='edit').result())==1
                    expect(page.locator('.detail-photo-gallery img')).to_have_count(3)
                    checks.append('offline edits preserve existing evidence, removal/replacement and audio; missing or different sign-in cannot send, and recovery creates one edit receipt/history event')
                    page.goto(base+'/resident/report/')
                    expect(page.locator('#save-full-draft')).to_be_enabled()
                    page.evaluate("()=>{window.realDraftSave=FixItDraftStore.save;FixItDraftStore.save=async()=>{throw new DOMException('Storage quota exceeded','QuotaExceededError');};}")
                    page.locator('#id_photos').set_input_files(files[0])
                    page.locator('#save-full-draft').click()
                    expect(page.locator('#draft-status')).to_contain_text('Draft not saved')
                    page.evaluate('()=>{FixItDraftStore.save=window.realDraftSave;}')
                    page.locator('#save-full-draft').click()
                    expect(page.locator('#draft-status')).to_contain_text('Draft saved on this device')
                    other_tab=context.new_page()
                    other_tab.goto(base+'/offline/report/?draft='+key)
                    expect(other_tab.locator('#photo-gallery img')).to_have_count(1)
                    page.get_by_role('button',name='Sign out',exact=True).click()
                    page.wait_for_url(base+'/')
                    expect(other_tab.locator('#report-form')).to_be_hidden()
                    expect(other_tab.locator('#local-drafts-list a')).to_have_count(0)
                    assert page.evaluate('async()=>!(await FixItDraftStore.read("meta","active"))')
                    assert page.evaluate('async owner=>(await FixItDraftStore.list(owner)).length',owner)==0
                    checks.append('storage quota errors are explicit; successful sign-out clears local draft blobs and account context')
                    assert not errors,errors
                    browser.close()
        finally:
            if server and server.poll() is None:
                server.terminate(); server.wait(timeout=10)
            connections.close_all()
    print('\n'.join('Passed: '+item for item in checks))


if __name__=='__main__':
    main()
