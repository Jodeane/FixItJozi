"use strict";
(() => {
  const root = document.getElementById('photo-uploader'); if (!root) return;
  const input = root.querySelector('input[type=file]'), gallery = document.getElementById('photo-gallery');
  const choose = document.getElementById('choose-photos'), status = document.getElementById('photo-upload-status');
  const removeField = document.getElementById('id_remove_photos'), zone = document.getElementById('photo-dropzone');
  const saved = JSON.parse(document.getElementById('saved-photos').textContent);
  const processor=window.FixItPhotoProcessing, words=processor.words();
  input.setAttribute('aria-describedby',[input.getAttribute('aria-describedby'),'photo-upload-status'].filter(Boolean).join(' '));
  let preparing=false, generation=0, ready=Promise.resolve();
  let items = Array.isArray(saved) ? saved.map(item => ({...item, saved:true})) : [];
  const removed = new Set(); let replaceIndex = null;
  // The chooser is separate from the submitted file list, so cancel/reselect
  // cannot clear existing attachments or suppress a same-file change event.
  const picker = document.createElement('input'); picker.type = 'file'; picker.accept = input.accept; picker.hidden = true; root.append(picker);
  const openPicker = (index = null) => { replaceIndex = index; picker.multiple = index === null; picker.value = ''; picker.click(); };
  const sync = () => {
    const transfer = new DataTransfer(); items.filter(item => item.file).forEach(item => transfer.items.add(item.file)); input.files = transfer.files;
    removeField.value = JSON.stringify([...removed]);
    root.classList.toggle('has-photos', Boolean(items.length)); root.classList.toggle('is-full', items.length === 3);
    document.getElementById('photo-count').textContent = `${items.length} / 3`;
    choose.textContent = items.length ? words.add : words.select; choose.disabled = preparing || items.length === 3;
    document.getElementById('photo-drop-title').textContent = items.length === 3 ? words.full : items.length ? words.another : words.drop;
    document.getElementById('photo-drop-hint').textContent = items.length === 3 ? words.fullHelp : words.dropHelp;
    gallery.replaceChildren();
    items.forEach((item, index) => {
      const card = document.createElement('article'); card.className = 'photo-tile'; card.dataset.evidenceItem = '';
      const image = document.createElement('img'); image.src = item.url; image.alt = `${words.picture} ${index + 1}`;
      const copy = document.createElement('div'); copy.className = 'photo-tile-copy'; const name = document.createElement('strong'); name.textContent = item.file?.name || `${words.savedPicture} ${index + 1}`;
      const state = document.createElement('span'); state.textContent = item.saved ? words.saved : `${words.prepared} · ${processor.format(item.file.size)}`; copy.append(name, state);
      if(item.file && item.originalSize>item.file.size){const saving=document.createElement('small');saving.className='photo-data-saving';saving.textContent=`${words.savedData}: ${Math.round((1-item.file.size/item.originalSize)*100)}% (${processor.format(item.originalSize)} → ${processor.format(item.file.size)})`;copy.append(saving);}
      const actions = document.createElement('div'); actions.className = 'photo-tile-actions';
      const replace = document.createElement('button'); replace.type = 'button'; replace.textContent = words.replace; replace.setAttribute('aria-label', `${words.replace}: ${words.picture} ${index + 1}`); replace.disabled=preparing;
      replace.addEventListener('click', () => openPicker(index));
      const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = words.remove; remove.setAttribute('aria-label', `${words.remove}: ${words.picture} ${index + 1}`); remove.disabled=preparing;
      remove.addEventListener('click', () => { if (item.saved) removed.add(item.key); else URL.revokeObjectURL(item.url); items.splice(index, 1); status.textContent = words.removed; sync(); choose.focus(); });
      actions.append(replace, remove); card.append(image, copy, actions); gallery.append(card);
    });
    root.dispatchEvent(new Event('evidence:change', {bubbles:true}));
  };
  const accept = files => {
    if(preparing){status.textContent=words.wait;return;}
    const additions = [...files]; const index = replaceIndex; replaceIndex = null;
    if (!additions.length) { sync(); return; }
    if (index !== null && additions.length !== 1) { status.textContent = words.replaceOne; sync(); return; }
    if (items.length + additions.length - (index !== null ? 1 : 0) > 3) { status.textContent = words.limit; sync(); return; }
    const version=++generation, returnFocus=root.contains(document.activeElement); preparing=true; root.setAttribute('aria-busy','true'); input.setCustomValidity(words.wait); status.textContent=words.preparing;
    choose.disabled=true; gallery.querySelectorAll('button').forEach(button=>button.disabled=true);
    ready=(async()=>{
      try {
        const prepared=[]; for(const file of additions)prepared.push(await processor.prepare(file));
        if(version!==generation)return;
        const next=prepared.map(item=>({...item,url:URL.createObjectURL(item.file)}));
        if(index!==null){const previous=items[index];if(previous.saved)removed.add(previous.key);else URL.revokeObjectURL(previous.url);items.splice(index,1,next[0]);}
        else items.push(...next);
        root.classList.remove('has-upload-error'); status.textContent=prepared.some(item=>item.fallback) ? words.fallback : words.readyHelp;
      } catch(error){if(version===generation){root.classList.add('has-upload-error');status.textContent=error.message || words.invalidPhoto;}}
      finally {if(version===generation){preparing=false;root.removeAttribute('aria-busy');input.setCustomValidity('');sync();if(returnFocus && document.activeElement===document.body)choose.focus({preventScroll:true});}}
    })();
  };
  if (typeof DataTransfer === 'undefined') { status.textContent = 'Choose up to three pictures together. They will be sent with the report.'; return; }
  root.classList.add('enhanced-gallery'); choose.hidden = false;
  choose.addEventListener('click', () => openPicker());
  picker.addEventListener('change', () => accept(picker.files));
  picker.addEventListener('cancel', () => { replaceIndex = null; });
  input.addEventListener('change', () => accept(input.files));
  input.addEventListener('cancel', () => { replaceIndex = null; sync(); });
  ['dragenter','dragover'].forEach(type => zone.addEventListener(type, event => { event.preventDefault(); zone.classList.add('is-dragging'); }));
  zone.addEventListener('dragleave', () => zone.classList.remove('is-dragging'));
  zone.addEventListener('drop', event => { event.preventDefault(); zone.classList.remove('is-dragging'); replaceIndex = null; accept(event.dataTransfer.files); });
  const snapshot = async () => { await ready; return Promise.all(items.map(async item=>{
    let blob=item.file || item.blob;
    const originalUrl=item.originalUrl || (item.saved ? item.url : '');
    if (!blob && item.saved) {
      const response=await fetch(originalUrl,{credentials:'same-origin',signal:AbortSignal.timeout(15000)});
      if (!response.ok) throw new Error('An existing picture could not be saved offline. Keep this page open and reconnect.');
      blob=await response.blob(); item.blob=blob;
    }
    return {saved:Boolean(item.saved),key:item.key || '',originalUrl,blob,name:item.file?.name || 'saved-picture.jpg',type:blob.type,originalSize:item.originalSize || blob.size};
  })); };
  const restore = (pictures,removedKeys=[]) => {
    generation++; preparing=false; root.removeAttribute('aria-busy'); input.setCustomValidity('');
    if (!Array.isArray(pictures) || pictures.length>3) throw new Error('This saved picture list is invalid.');
    items.forEach(item=>{ if (item.url?.startsWith('blob:')) URL.revokeObjectURL(item.url); });
    items=pictures.map(item=>{
      if (!(item.blob instanceof Blob) || item.blob.size>5*1024*1024) throw new Error('A saved picture is unavailable.');
      const restored={...item,url:URL.createObjectURL(item.blob)};
      if (!item.saved) restored.file=new File([item.blob],item.name || 'photo.jpg',{type:item.type || item.blob.type});
      return restored;
    });
    removed.clear(); removedKeys.forEach(key=>removed.add(key)); sync();
    status.textContent=words.restored;
  };
  window.FixItPhotos = {items: () => items,snapshot,restore,ready:()=>ready,preparing:()=>preparing,removed:()=>[...removed]}; sync();
})();
