"use strict";
/* Private draft payloads live in IndexedDB, never in the HTTP response cache. */
window.FixItDraftStore = (() => {
  let connection;
  const channel=typeof BroadcastChannel==='function' ? new BroadcastChannel('fixit-drafts') : null;
  channel?.addEventListener('message',event=>{
    if (event.data?.type==='cleared') window.dispatchEvent(new Event('drafts:cleared'));
    if (event.data?.type==='account') window.dispatchEvent(new CustomEvent('drafts:account',{detail:event.data.owner}));
  });
  const open = () => connection ||= new Promise((resolve,reject) => {
    const request = indexedDB.open('fixit-offline-drafts',1);
    request.onupgradeneeded = () => {
      const db=request.result;
      db.createObjectStore('drafts',{keyPath:'id'}).createIndex('owner','owner');
      db.createObjectStore('meta',{keyPath:'id'});
    };
    request.onerror=()=>reject(request.error);
    request.onblocked=()=>reject(new Error('Close older FixIt Jozi tabs to enable local storage.'));
    request.onsuccess=()=>{ request.result.onversionchange=()=>request.result.close(); resolve(request.result); };
  });
  async function read(store,key) {
    const db=await open();
    return new Promise((resolve,reject)=>{ const request=db.transaction(store).objectStore(store).get(key);
      request.onsuccess=()=>resolve(request.result); request.onerror=()=>reject(request.error); });
  }
  async function writeMeta(value) {
    const db=await open();
    return new Promise((resolve,reject)=>{ const tx=db.transaction('meta','readwrite'); tx.objectStore('meta').put(value);
      tx.oncomplete=()=>resolve(value); tx.onerror=()=>reject(tx.error); tx.onabort=()=>reject(tx.error); });
  }
  async function update(id,owner,change) {
    const db=await open();
    return new Promise((resolve,reject)=>{
      const tx=db.transaction('drafts','readwrite'), store=tx.objectStore('drafts'); let result;
      const request=store.get(id);
      request.onsuccess=()=>{
        try {
          const previous=request.result;
          if (previous && previous.owner!==owner) throw new Error('This draft belongs to another account.');
          result=change(previous);
          if (result===null) store.delete(id); else store.put(result);
        } catch(error) { tx.abort(); reject(error); }
      };
      tx.oncomplete=()=>resolve(result); tx.onerror=()=>reject(tx.error); tx.onabort=()=>reject(tx.error || new Error('Draft could not be saved.'));
    });
  }
  async function list(owner) {
    const db=await open();
    return new Promise((resolve,reject)=>{ const request=db.transaction('drafts').objectStore('drafts').index('owner').getAll(owner);
      request.onsuccess=()=>resolve(request.result.sort((a,b)=>b.savedAt-a.savedAt)); request.onerror=()=>reject(request.error); });
  }
  const pending = record => ['queued','sending','uncertain'].includes(record?.state);
  async function save(record,revision) {
    return update(record.id,record.owner,previous=>{
      if (pending(previous)) throw new Error('This draft is waiting for delivery. Check its receipt before editing.');
      if (previous && previous.revision!==revision) throw new Error('This draft changed in another tab. Reload and restore its latest version.');
      return {...record,revision:(previous?.revision || 0)+1,savedAt:Date.now()};
    });
  }
  const state = (id,owner,values) => update(id,owner,previous=>{
    if (!previous) throw new Error('Save this draft before sending.');
    return {...previous,...values};
  });
  const claim = (id,owner,token) => update(id,owner,previous=>{
    if (!previous || !pending(previous)) throw new Error('No pending submission.');
    if (previous.leaseUntil>Date.now() && previous.leaseOwner!==token) throw new Error('Another tab is checking delivery. Try again shortly.');
    return {...previous,state:'sending',leaseOwner:token,leaseUntil:Date.now()+90000};
  });
  async function clearAll() {
    const db=await open();
    await new Promise((resolve,reject)=>{ const tx=db.transaction(['drafts','meta'],'readwrite');
      tx.objectStore('drafts').clear(); tx.objectStore('meta').clear(); tx.oncomplete=resolve; tx.onerror=()=>reject(tx.error); });
    for (const key of Object.keys(localStorage)) if (key.startsWith('fixitjozi-report-')) localStorage.removeItem(key);
    channel?.postMessage({type:'cleared'}); window.dispatchEvent(new Event('drafts:cleared'));
  }
  async function activate(owner,role='resident') {
    await writeMeta({id:'active',owner,role}); channel?.postMessage({type:'account',owner});
    window.dispatchEvent(new CustomEvent('drafts:account',{detail:owner}));
  }
  return {read,writeMeta,activate,list,save,state,claim,pending,remove:(id,owner)=>update(id,owner,()=>null),clearAll};
})();
