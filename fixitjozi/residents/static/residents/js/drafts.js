"use strict";
/* Durable snapshots and an explicit-send outbox. No credentials are stored. */
(() => {
  const form=document.getElementById('report-form');
  if (!form) return;
  const store=window.FixItDraftStore, field=name=>form.elements.namedItem(name);
  const panel=document.getElementById('offline-draft-panel'), status=document.getElementById('draft-status');
  const notify=text=>{ status.textContent=text; };
  const uid=()=>{
    if (crypto.randomUUID) return crypto.randomUUID();
    const bytes=crypto.getRandomValues(new Uint8Array(16));
    bytes[6]=(bytes[6]&15)|64; bytes[8]=(bytes[8]&63)|128;
    const hex=[...bytes].map(value=>value.toString(16).padStart(2,'0')).join('');
    return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
  };
  const locationFields=['neighbourhood','address','latitude','longitude','location_accuracy'];
  const names=['issue_type','subcategory','title','description',...locationFields,'voice_transcript'];
  const blocked=text=>{ form.hidden=true; panel.hidden=false; notify(text); return null; };
  const timedFetch=(url,options={})=>fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(30000),...options});
  async function bootstrap() {
    panel.hidden=false;
    try {
      await window.FixItOfflineReady;
      if (!window.indexedDB || typeof DataTransfer==='undefined') throw new Error('Offline file storage is unsupported.');
      let owner=document.body.dataset.accountKey;
      let role=document.body.dataset.accountRole;
      const shell=document.body.dataset.offlineShell==='true';
      if (shell && navigator.onLine) {
        try {
          const response=await timedFetch('/api/v1/session/',{signal:AbortSignal.timeout(3000)});
          const session=await response.json();
          if (session.authenticated) { owner=session.account_key; role=session.role; await store.activate(owner,role); }
        } catch { /* An offline shell can use the last locally active account. */ }
      }
      const active=await store.read('meta','active'); owner ||= active?.owner; role ||= active?.role;
      if (!owner) return blocked('Connect and sign in before preparing offline reports on this browser.');
      const params=new URLSearchParams(location.search);
      let id=form.dataset.draftKey;
      if (shell) {
        const edit=location.pathname.match(/^\/(?:resident\/)?reports\/([^/]+)\/edit\/$/);
        id=params.get('draft') || `fixitjozi-report-${owner}${edit ? '-'+edit[1] : params.get('asset') ? '-asset-'+params.get('asset') : ''}`;
      }
      if (id!==`fixitjozi-report-${owner}` && !id.startsWith(`fixitjozi-report-${owner}-`))
        return blocked('This draft belongs to a different account. Sign in to the account that saved it.');
      let record=await store.read('drafts',id);
      if (record && record.owner!==owner) return blocked('Sign in to the account that saved this draft.');
      if (!record) {
        try {
          const legacy=JSON.parse(localStorage.getItem(id) || 'null');
          if (legacy?.values) record={id,owner,values:legacy.values,photos:[],removed:[],audio:null,state:'draft',
            revision:0,submissionKey:field('submission_token').value || uid(),savedAt:legacy.savedAt,legacy:true};
        } catch { /* Unreadable older text drafts are not treated as saved evidence. */ }
      }
      if (shell) {
        if (params.has('asset') && !record) return blocked('Open this registered asset online once before drafting its QR report offline. You can start a general offline report instead.');
        if (/\/edit\/$/.test(location.pathname) && !record) return blocked('Open this report online and save its draft before editing it offline.');
        form.dataset.draftKey=id;
        form.dataset.editingReference=record?.editReference || '';
        form.dataset.existingAudio=record?.audio?.saved ? record.audio.originalUrl : '';
        if (record?.asset?.label) {
          form.dataset.assetLocked='true';
          const banner=document.createElement('section'); banner.className='asset-report-context';
          const title=document.createElement('strong'); title.textContent=record.asset.label;
          const help=document.createElement('p'); help.textContent='Saved asset location. The registry will be checked when you send.';
          banner.append(title,help); form.prepend(banner);
          locationFields.forEach(name=>{ field(name).disabled=true; field(name).value=record.values[name] || ''; });
        }
        field('asset_token').value=record?.asset?.token || '';
        document.querySelector('.report-page-heading h1').textContent=record?.editReference ? 'Edit local report draft' : 'Prepare an offline report';
      }
      field('submission_token').value=record?.submissionKey || field('submission_token').value || uid();
      return {owner,id,record,shell,role,logoutMarker:(await store.read('meta','logout'))?.value};
    } catch {
      if (document.body.dataset.offlineShell!=='true' && document.body.dataset.accountKey)
        return {owner:document.body.dataset.accountKey,id:form.dataset.draftKey,storageUnavailable:true};
      return blocked('Local draft storage is unavailable. Allow browser storage, then reload. Keep any unsaved attachments on this device.');
    }
  }
  window.FixItDraftBootstrap=bootstrap();
  (async()=>{
    const config=await window.FixItDraftBootstrap;
    if (!config) return;
    await new Promise(resolve=>document.addEventListener('wizard:ready',resolve,{once:true}));
    if (config.storageUnavailable) {
      notify('Offline saving is unavailable in this browser. Keep this page open and send only while connected.');
      const unavailable=()=>Promise.reject(new Error('Offline saving is unavailable. Keep this page open.'));
      window.FixItDrafts={save:unavailable,submit:()=>{
        if (navigator.onLine) HTMLFormElement.prototype.submit.call(form);
        else notify('Reconnect before sending. This browser cannot preserve an offline draft.');
      }};
      document.getElementById('save-full-draft').disabled=true;
      document.getElementById('protect-draft-storage').disabled=true;
      return;
    }
    const preparation=document.getElementById('offline-screen-status');
    if ('serviceWorker' in navigator && window.isSecureContext)
      navigator.serviceWorker.ready.then(()=>{ preparation.textContent='Offline reporting screen prepared for this browser.'; });
    else preparation.textContent='Drafts can be restored when online. Offline page reload requires HTTPS or localhost in a supported browser.';
    const {owner,id}=config;
    let record=config.record, revision=record?.revision || 0, restored=!record, restoring=false;
    let paused=false, dirty=false, writing=0, changeVersion=0, chain=Promise.resolve(), timer, retryTimer, attempts=0, busy=false;
    const lease=uid();
    const restore=document.getElementById('restore-draft'), discard=document.getElementById('clear-draft');
    const retry=document.getElementById('retry-submission'), delivery=document.getElementById('draft-delivery');
    const errorBox=document.getElementById('draft-errors'), signIn=document.getElementById('draft-sign-in');
    const saveNow=document.getElementById('save-full-draft'), protect=document.getElementById('protect-draft-storage');
    const originalDisabled=new Map([...form.elements].map(control=>[control,control.disabled]));
    const frozen=value=>{
      [...form.elements].forEach(control=>{ if (value) control.disabled=true; else control.disabled=originalDisabled.get(control) || false; });
      if (!value) window.FixItReport?.refresh();
    };
    function displayPending(text) {
      delivery.hidden=false; delivery.textContent=text; retry.hidden=false; restore.hidden=true; saveNow.disabled=true; frozen(true);
    }
    function storageError(error) {
      notify(error?.name==='QuotaExceededError' ? 'Draft not saved: this browser has run out of storage. Free space or discard another local draft, then save again.' : error.message || 'The draft could not be saved. Keep this page open.');
      panel.dataset.state='error';
    }
    async function snapshot() {
      if (['recording','finishing'].includes(document.getElementById('voice-recorder').dataset.state))
        throw new Error('Finish recording before its audio can be saved. Keep this page open.');
      const values=Object.fromEntries(names.map(name=>[name,field(name).value]));
      return {id,owner,values,photos:await window.FixItPhotos.snapshot(),removed:window.FixItPhotos.removed(),
        audio:await window.FixItRecorder.snapshot(),submissionKey:field('submission_token').value,
        editReference:form.dataset.editingReference || '',accountRole:config.role || 'resident',state:'draft',
        asset:{token:field('asset_token').value,label:document.querySelector('.asset-report-context h2, .asset-report-context strong')?.textContent || ''},
        savedAt:Date.now()};
    }
    function save() {
      clearTimeout(timer);
      if (paused) return Promise.reject(new Error('This account is no longer active in this tab.'));
      if (store.pending(record)) return Promise.resolve(record);
      if (!restored) return Promise.reject(new Error('Restore or discard the existing draft before replacing it.'));
      writing++; notify('Saving draft and attachments…');
      const operation=chain.catch(()=>{}).then(async()=>{
        const version=changeVersion;
        const next=await snapshot();
        if (paused) throw new Error('Saving stopped because the account changed.');
        record=await store.save(next,revision); revision=record.revision; dirty=version!==changeVersion;
        try { localStorage.removeItem(id); } catch {}
        discard.hidden=false; panel.dataset.state='saved';
        notify(dirty ? 'Saving newer draft changes…' : `Draft saved on this device · ${record.photos.length} picture${record.photos.length===1 ? '' : 's'}${record.audio ? ' · recording kept' : ''}.`);
        refreshList().catch(()=>{});
        return record;
      });
      chain=operation;
      operation.catch(storageError).finally(()=>{ writing--; });
      return operation;
    }
    async function apply(saved) {
      restoring=true;
      try {
        names.forEach(name=>{ if (!field(name).disabled && typeof saved.values[name]==='string') field(name).value=saved.values[name]; });
        field('submission_token').value=saved.submissionKey || uid();
        window.FixItPhotos.restore(saved.photos || [],saved.removed || []);
        window.FixItRecorder.restore(saved.audio);
        restored=true; restore.hidden=true;
        form.querySelectorAll('select').forEach(select=>select.dispatchEvent(new Event('change',{bubbles:true})));
        window.FixItReport.refresh();
        notify('Draft restored with its saved pictures, location and recording.');
      } finally { restoring=false; }
    }
    function changed() {
      if (restoring || paused || store.pending(record)) return;
      dirty=true; changeVersion++;
      if (!restored) { notify('A saved draft exists. Restore or discard it before saving new changes.'); return; }
      panel.dataset.state='saving'; notify('Unsaved changes · saving draft and attachments…');
      clearTimeout(timer); timer=setTimeout(()=>save().catch(()=>{}),300);
    }
    form.addEventListener('input',changed); form.addEventListener('change',changed); form.addEventListener('evidence:change',changed);
    restore.hidden=!record; discard.hidden=!record;
    if (record) notify(record.legacy ? 'An older text draft is available. Its attachments were not saved previously.' : 'A full draft is saved on this device. Restore it to continue.');
    else notify('Text, pictures, recording and location save on this device.');
    restore.addEventListener('click',()=>apply(record).catch(storageError));
    saveNow.addEventListener('click',()=>save().catch(storageError));
    discard.addEventListener('click',async()=>{
      clearTimeout(timer); clearTimeout(retryTimer);
      if (busy) { notify('Wait for the delivery check to finish before discarding its local copy.'); return; }
      try {
        paused=true; await chain.catch(()=>{}); await store.remove(id,owner); localStorage.removeItem(id);
        if (record?.editReference) {
          location.assign(navigator.onLine ? `/resident/reports/${encodeURIComponent(record.editReference)}/edit/` : '/offline/report/');
          return;
        }
        record=null; revision=0; restored=true; dirty=false;
        // Discarding does not silently keep attachments ready for a later send.
        window.FixItPhotos.restore([]); window.FixItRecorder.restore(null);
        names.forEach(name=>{ if (!field(name).disabled) field(name).value=''; });
        form.querySelectorAll('select').forEach(select=>select.dispatchEvent(new Event('change',{bubbles:true})));
        field('submission_token').value=uid(); paused=false;
        frozen(false); saveNow.disabled=false; window.FixItReport.refresh(); restore.hidden=true; discard.hidden=true; delivery.hidden=true; retry.hidden=true;
        notify('Local draft and attachments discarded. A report already received by the server is not withdrawn.');
        refreshList().catch(()=>{});
      } catch(error) { paused=false; storageError(error); }
    });
    protect.addEventListener('click',async()=>{
      try { const granted=await navigator.storage?.persist?.(); notify(granted ? 'Persistent browser storage enabled. Keep using this same browser; clearing site data still removes drafts.' : 'Drafts are saved, but this browser manages their storage. Keep a copy of important original pictures.'); }
      catch { notify('The browser could not grant persistent storage. Existing drafts are kept where storage is available.'); }
    });
    const signInURL=()=>(record?.accountRole && record.accountRole!=='resident' ? '/accounts/team/login/' : '/accounts/login/')+'?next='+encodeURIComponent('/offline/report/?draft='+encodeURIComponent(id));
    function showErrors(body) {
      errorBox.replaceChildren(); errorBox.hidden=false;
      const title=document.createElement('p'); title.textContent=body.error?.message || 'The report was not accepted. Review the fields and try again.'; errorBox.append(title);
      const list=document.createElement('ul');
      Object.entries(body.error?.fields || {}).forEach(([name,errors])=>errors.forEach(error=>{
        const item=document.createElement('li'); item.textContent=`${name}: ${error.message}`; list.append(item);
      })); errorBox.append(list);
    }
    async function received(body) {
      const target=new URL(body.url,location.origin);
      if (target.origin!==location.origin || !/^\/reports\/[^/]+\/$/.test(target.pathname)) throw new Error('Receipt contained an unexpected report link.');
      paused=true; clearTimeout(retryTimer); clearTimeout(timer); await store.remove(id,owner);
      notify(`Received by FixIt Jozi. Reference: ${body.reference || body.report?.reference}.`);
      location.assign(target.pathname+(record?.editReference ? '' : '?created=1'));
    }
    async function deliver() {
      if (busy || paused || !store.pending(record)) return;
      if (!navigator.onLine) { displayPending('Waiting for a connection. This is saved locally, not yet confirmed as received.'); return; }
      busy=true; retry.disabled=true; signIn.hidden=true;
      let claimed=false;
      try {
        displayPending('Checking account and delivery receipt…');
        const sessionResponse=await timedFetch('/api/v1/session/');
        if (sessionResponse.redirected || !sessionResponse.ok) {
          signIn.href=signInURL(); signIn.hidden=false; displayPending('Sign in to the same account to check delivery.'); return;
        }
        const session=await sessionResponse.json();
        if (!session.authenticated || session.account_key!==owner) {
          signIn.href=signInURL(); signIn.hidden=false;
          displayPending('Sign in to the account that saved this draft before it can be sent.'); return;
        }
        const operation=record.editReference ? 'edit' : 'create';
        const check=await timedFetch(`/api/v1/submissions/${record.submissionKey}/?operation=${operation}`);
        if (check.ok) { await received(await check.json()); return; }
        if (check.status!==404) throw new Error('Delivery could not be checked. Your draft is kept.');
        record=await store.claim(id,owner,lease);
        claimed=true;
        const data=new FormData();
        Object.entries(record.values).forEach(([name,value])=>data.append(name,value));
        data.append('submission_token',record.submissionKey); data.append('remove_photos',JSON.stringify(record.removed || []));
        if (record.asset?.token && !record.editReference) data.append('asset_token',record.asset.token);
        record.photos.filter(picture=>!picture.saved).forEach(picture=>data.append('photos',new File([picture.blob],picture.name,{type:picture.type})));
        if (record.audio && !record.audio.saved) data.append('voice_note',new File([record.audio.blob],record.audio.name,{type:record.audio.type}));
        const url=record.editReference ? `/resident/reports/${encodeURIComponent(record.editReference)}/edit/` : '/api/v1/reports/';
        displayPending('Sending the saved report. Keep this screen open while delivery is checked.');
        const media=window.FixItPhotoProcessing.words();
        const meter=document.getElementById('report-upload-progress'), uploadStatus=document.getElementById('report-upload-status');
        const progress=document.getElementById('report-upload'); progress.hidden=false; meter.removeAttribute('value'); uploadStatus.textContent=media.sending; let announced=-10;
        progress.scrollIntoView({block:'nearest',behavior:'instant'});
        const response=await window.FixItUpload.send(url,{headers:{Accept:'application/json','X-CSRFToken':session.csrf_token,
          'Idempotency-Key':record.submissionKey},body:data,onProgress:percent=>{
            if(percent===null)meter.removeAttribute('value');else meter.value=percent;
            if(percent===null || percent===100 || percent-announced>=10){announced=percent || 0;uploadStatus.textContent=percent===100 ? media.awaiting : `${media.sending}${percent===null ? '' : ` ${percent}%`}`;}
          }});
        if (response.redirected || response.status===401) {
          record=await store.state(id,owner,{state:'queued',leaseUntil:0,leaseOwner:null});
          signIn.href=signInURL(); signIn.hidden=false; displayPending('Your sign-in expired. Reconnect using the same account to check delivery.'); return;
        }
        let body;
        try { body=await response.json(); }
        catch { body={error:{message:'The server did not accept this update. Your draft is kept; review the report and your access before sending again.'}}; }
        if (response.ok) { await received({url:body.url || body.report?.url,reference:body.reference || body.report?.reference}); return; }
        if ([400,403,404,409,413,415].includes(response.status)) {
          record=await store.state(id,owner,{state:'validation',leaseUntil:0,leaseOwner:null});
          frozen(false); saveNow.disabled=false; retry.hidden=true; delivery.hidden=true; showErrors(body);
          notify('Not accepted by the server. Your full draft is kept; correct the problem and send again.'); return;
        }
        throw new Error('The server is temporarily unavailable. Your draft is kept for recovery.');
      } catch(error) {
        if (claimed) { try { record=await store.state(id,owner,{state:'uncertain',leaseUntil:0,leaseOwner:null}); } catch {} }
        const networkFailure=['TypeError','TimeoutError','SyntaxError','AbortError'].includes(error.name);
        displayPending(networkFailure ? 'Delivery could not be confirmed. Reconnect or sign in, then check again. Your full draft is kept.' : error.message || 'Delivery is unconfirmed. The receipt will be checked before retrying.');
        if (++attempts<=3 && navigator.onLine) retryTimer=setTimeout(deliver,[2000,10000,30000][attempts-1]);
      } finally { busy=false; retry.disabled=false; document.getElementById('report-upload').hidden=true; }
    }
    async function submit() {
      if (store.pending(record)) return deliver();
      errorBox.hidden=true;
      try {
        frozen(true);
        await save();
        record=await store.state(id,owner,{state:'queued',leaseUntil:0,leaseOwner:null});
        displayPending('Saved and waiting for delivery. It will be checked when a connection is available.');
        attempts=0; await deliver();
      } catch(error) { frozen(false); storageError(error); }
    }
    window.FixItDrafts={save,submit,pending:()=>store.pending(record)};
    const exit=document.querySelector('.report-exit'); if (exit) exit.hidden=false;
    retry.addEventListener('click',()=>{ attempts=0; clearTimeout(retryTimer); deliver(); });
    document.querySelector('.report-exit')?.addEventListener('click',async event=>{
      event.preventDefault();
      try { await save(); paused=true; location.assign(navigator.onLine ? '/resident/' : '/offline/report/'); } catch(error) { storageError(error); }
    });
    document.addEventListener('app:before-language-change',event=>{
      if (event.detail?.waitUntil) event.detail.waitUntil(!restored && !dirty ? Promise.resolve() : save());
    });
    window.addEventListener('online',()=>{ attempts=0; if (store.pending(record)) deliver(); else notify('Back online. Your draft remains on this device until you send it.'); });
    window.addEventListener('offline',()=>{ if (store.pending(record)) displayPending('Waiting for connection. Delivery has not been confirmed.'); else save().catch(storageError); });
    window.addEventListener('pagehide',()=>{ clearTimeout(timer); clearTimeout(retryTimer); });
    window.addEventListener('beforeunload',event=>{ if (!paused && !store.pending(record) && (dirty || writing)) { event.preventDefault(); event.returnValue=''; } });
    function hidePrivateView(message) {
      paused=true; clearTimeout(timer); clearTimeout(retryTimer); frozen(true); form.hidden=true;
      window.FixItPhotos.restore([]); window.FixItRecorder.restore(null);
      names.forEach(name=>{ field(name).value=''; });
      document.getElementById('local-drafts-list')?.replaceChildren(); errorBox.replaceChildren(); errorBox.hidden=true;
      restore.hidden=true; discard.hidden=true; retry.hidden=true; signIn.hidden=true; delivery.hidden=true;
      notify(message);
    }
    window.addEventListener('drafts:cleared',()=>hidePrivateView('Local drafts cleared. Reload after signing in to continue.'));
    window.addEventListener('drafts:account',event=>{ if (event.detail!==owner) hidePrivateView('A different account is active. Reload before continuing.'); });
    window.addEventListener('pageshow',async event=>{
      if (!event.persisted) return;
      try {
        const active=await store.read('meta','active'), marker=await store.read('meta','logout');
        if (active?.owner!==owner || marker?.value!==config.logoutMarker)
          hidePrivateView('The active account changed. Reload and sign in before continuing.');
      } catch { hidePrivateView('Local account context is unavailable. Reload while connected.'); }
    });
    if (store.pending(record)) { await apply(record); window.FixItReport.review(); displayPending('A previous send needs a delivery check.'); deliver(); }
    else if (config.shell && record) await apply(record);
    async function refreshList() {
      const drafts=document.getElementById('local-drafts-list');
      if (!drafts) return;
      const rows=await store.list(owner); if (paused) return; drafts.replaceChildren();
      rows.forEach(saved=>{ const link=document.createElement('a'); link.href='/offline/report/?draft='+encodeURIComponent(saved.id);
        link.textContent=`${saved.values?.title || 'Untitled report'} · ${saved.photos?.length || 0} pictures${store.pending(saved) ? ' · waiting for delivery' : ''}`; drafts.append(link); });
    }
    await refreshList();
  })().catch(error=>{ notify(error.message || 'Offline reporting could not start. Keep this page open.'); });
})();
