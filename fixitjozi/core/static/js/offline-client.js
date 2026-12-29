"use strict";
window.FixItOfflineReady = (async () => {
  const store=window.FixItDraftStore;
  if (!store) return;
  const owner=document.body.dataset.accountKey;
  const cookie=document.cookie.split('; ').find(row=>row.startsWith('fixit_offline_logout='))?.split('=')[1];
  try {
    const marker=await store.read('meta','logout');
    if (cookie && marker?.value!==cookie) { await store.clearAll(); await store.writeMeta({id:'logout',value:cookie}); }
    if (owner) await store.activate(owner,document.body.dataset.accountRole || 'resident');
  } catch { /* The report screen displays storage errors without claiming a save. */ }
  const clear=async()=>{
    await store.clearAll();
    window.dispatchEvent(new Event('drafts:cleared'));
  };
  document.querySelectorAll('form[action$="/logout/"]').forEach(form=>{
    form.addEventListener('submit',event=>{
      event.preventDefault();
      clear().finally(()=>HTMLFormElement.prototype.submit.call(form));
    });
  });
  if ('serviceWorker' in navigator && window.isSecureContext) {
    try { await navigator.serviceWorker.register('/offline-worker.js',{scope:'/'}); }
    catch { /* IDB saving still works; the report screen explains offline reload support. */ }
  }
  const list=document.getElementById('local-drafts-list');
  if (list && owner) {
    const hide=()=>{ list.replaceChildren(); list.textContent='Local drafts cleared or another account is active.'; };
    window.addEventListener('drafts:cleared',hide);
    window.addEventListener('drafts:account',event=>{ if (event.detail!==owner) hide(); });
    window.addEventListener('pageshow',async event=>{ if (!event.persisted) return;
      try { if ((await store.read('meta','active'))?.owner!==owner) hide(); } catch { hide(); } });
    try {
      const drafts=await store.list(owner);
      if ((await store.read('meta','active'))?.owner!==owner) { hide(); return; }
      list.replaceChildren();
      drafts.forEach(draft=>{
        const row=document.createElement('article'), link=document.createElement('a'), note=document.createElement('p');
        link.href='/offline/report/?draft='+encodeURIComponent(draft.id); link.textContent=draft.values?.title || 'Untitled local report';
        note.textContent=`${draft.photos?.length || 0} pictures · ${store.pending(draft) ? 'Waiting for delivery' : 'Saved on this device'} · ${new Date(draft.savedAt).toLocaleString()}`;
        row.append(link,note); list.append(row);
      });
      if (!drafts.length) list.textContent='No offline drafts saved on this device.';
    } catch { list.textContent='Local draft storage is unavailable in this browser.'; }
  }
})();
