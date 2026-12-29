"use strict";
(() => {
  const words = document.getElementById('control-messages')?.dataset;
  if (!words) return;
  const sprite = document.querySelector('.brand-mark use')?.getAttribute('href').split('#')[0];
  const icon = name => {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.classList.add('icon'); svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS('http://www.w3.org/2000/svg', 'use'); use.setAttribute('href', `${sprite}#${name}`); svg.append(use); return svg;
  };
  let closeCurrent = () => {};
  const normalise = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase();

  // Keep native selects as the source of truth and as the no-JavaScript fallback.
  document.querySelectorAll('select:not([multiple])').forEach((select, number) => {
    if (select.size > 1) return;
    const language = select.id === 'site-language';
    const wrapper = document.createElement('div'); wrapper.className = `modern-select${language ? ' modern-language' : ''}`;
    select.before(wrapper); wrapper.append(select); select.classList.add('native-select-source'); select.tabIndex = -1; select.setAttribute('aria-hidden', 'true');
    const trigger = document.createElement('button'); trigger.type = 'button'; trigger.className = `modern-select-trigger${language ? ' modern-language-trigger' : ''}`;
    const label = document.createElement('span'); label.className = 'modern-select-value'; label.id = `select-value-${number}`;
    const short = document.createElement('span'); short.className = 'language-short'; short.setAttribute('aria-hidden', 'true');
    if (language) trigger.append(icon('globe'));
    trigger.append(label); if (language) trigger.append(short); trigger.append(icon('chevron-down')); wrapper.append(trigger);
    const panel = document.createElement('div'); panel.className = 'modern-select-popover'; panel.hidden = true; panel.id = `select-panel-${number}`;
    const list = document.createElement('div'); list.className = 'modern-select-options'; list.id = `select-options-${number}`; list.setAttribute('role', 'listbox');
    const nativeLabel = select.labels[0];
    if (nativeLabel) { nativeLabel.id ||= `select-label-${number}`; trigger.setAttribute('aria-labelledby', `${nativeLabel.id} ${label.id}`); list.setAttribute('aria-labelledby', nativeLabel.id); nativeLabel.addEventListener('click', event => { event.preventDefault(); trigger.focus(); }); }
    else trigger.setAttribute('aria-label', select.getAttribute('aria-label') || words.selectOption);
    trigger.setAttribute('aria-expanded', 'false');
    for (const attribute of ['aria-describedby', 'aria-invalid', 'aria-required']) {
      if (select.hasAttribute(attribute)) trigger.setAttribute(attribute, select.getAttribute(attribute));
    }
    if (select.required) trigger.setAttribute('aria-required', 'true');
    let search;
    if (language) {
      panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', words.chooseLanguage);
      trigger.setAttribute('aria-haspopup', 'dialog'); trigger.setAttribute('aria-controls', panel.id);
      const heading = document.createElement('strong'); heading.className = 'language-picker-heading'; heading.textContent = words.chooseLanguage;
      const searchBox = document.createElement('div'); searchBox.className = 'language-search'; searchBox.append(icon('search'));
      search = document.createElement('input'); search.type = 'search'; search.placeholder = words.searchLanguages; search.autocomplete = 'off';
      search.setAttribute('aria-label', words.searchLanguages); search.setAttribute('role', 'combobox'); search.setAttribute('aria-controls', list.id); search.setAttribute('aria-autocomplete', 'list'); search.setAttribute('aria-expanded', 'false');
      searchBox.append(search); panel.append(heading, searchBox);
      const hint = document.createElement('p'); hint.className = 'language-reload-note'; hint.textContent = words.languageReload;
      panel.append(list, hint);
      const apply = select.form.querySelector('.language-apply'); if (apply) apply.hidden = true;
      select.form.querySelectorAll(':scope > .icon').forEach(element => element.hidden = true);
    } else { trigger.setAttribute('role', 'combobox'); trigger.setAttribute('aria-haspopup', 'listbox'); trigger.setAttribute('aria-controls', list.id); panel.append(list); }
    wrapper.append(panel);
    let active = 0, visible = [], optionButtons = [], prefix = '', prefixTimer;
    const update = (clearError = false) => {
      label.textContent = select.selectedOptions[0]?.textContent || words.selectOption; short.textContent = select.value.toUpperCase(); trigger.disabled = select.disabled;
      if (clearError && select.validity.valid) { trigger.classList.remove('is-invalid'); trigger.removeAttribute('aria-invalid'); }
    };
    const position = () => {
      if (panel.hidden) return;
      const rect = trigger.getBoundingClientRect(); const viewport = window.visualViewport;
      const height = viewport?.height || innerHeight;
      if (rect.bottom < 0 || rect.top > height) { close(); return; }
      const width = Math.min(language ? 340 : Math.max(rect.width, 220), innerWidth - 24);
      const availableBelow = height - rect.bottom - 20;
      const above = availableBelow < 160 && rect.top > availableBelow;
      const available = Math.max(120, above ? rect.top - 20 : availableBelow);
      panel.style.width = `${width}px`; panel.style.maxHeight = `${Math.min(available, 450)}px`;
      panel.style.left = `${Math.max(12, Math.min(language ? rect.right - width : rect.left, innerWidth - width - 12))}px`;
      panel.style.top = above ? 'auto' : `${rect.bottom + 7}px`; panel.style.bottom = above ? `${innerHeight - rect.top + 7}px` : 'auto';
      list.style.maxHeight = `${Math.max(90, Math.min(available, 450) - (language ? 130 : 12))}px`;
    };
    const highlight = index => {
      if (!visible.length) return;
      active = Math.max(0, Math.min(index, visible.length - 1));
      optionButtons.forEach(button => button.classList.toggle('is-active', button === visible[active]));
      (search || trigger).setAttribute('aria-activedescendant', visible[active].id);
      // Scroll only the list; scrollIntoView can move the page under a fixed panel.
      const item = visible[active];
      const offset = item.getBoundingClientRect().top - list.getBoundingClientRect().top;
      if (offset < 0) list.scrollTop += offset;
      else if (offset + item.offsetHeight > list.clientHeight) list.scrollTop += offset + item.offsetHeight - list.clientHeight;
    };
    const close = (focus = false) => { panel.hidden = true; trigger.setAttribute('aria-expanded', 'false'); trigger.removeAttribute('aria-activedescendant'); if (search) search.setAttribute('aria-expanded', 'false'); if (focus) trigger.focus(); };
    const choose = async option => {
      const changed = select.value !== option.value; select.value = option.value; update(); select.dispatchEvent(new Event('change', { bubbles: true })); close(true);
      if (language && changed) {
        const pending=[];
        document.dispatchEvent(new CustomEvent('app:before-language-change',{detail:{waitUntil:promise=>pending.push(promise)}}));
        try { await Promise.all(pending); } catch { return; }
        const next = select.form.elements.namedItem('next'); if (next) next.value = location.pathname + location.search + location.hash;
        select.form.requestSubmit();
      }
    };
    const render = () => {
      list.replaceChildren(); optionButtons = [];
      const query = normalise(search?.value || '');
      [...select.options].forEach((option, index) => {
        if (option.hidden || option.disabled || (query && !normalise(`${option.textContent} ${option.dataset.english || ''} ${option.value}`).includes(query))) return;
        const button = document.createElement('button'); button.type = 'button'; button.className = 'modern-select-option'; button.id = `select-option-${number}-${index}`;
        button.tabIndex = -1; button.setAttribute('role', 'option'); button.setAttribute('aria-selected', String(option.selected));
        const copy = document.createElement('span'); const name = document.createElement('span'); name.textContent = option.textContent; copy.append(name);
        if (language && option.dataset.english && option.dataset.english !== option.textContent) { const secondary = document.createElement('small'); secondary.textContent = option.dataset.english; copy.append(secondary); }
        button.append(copy, icon('check')); button.addEventListener('click', () => choose(option));
        button.addEventListener('pointermove', () => { const index = visible.indexOf(button); if (index >= 0) highlight(index); });
        if (language) button.dataset.languageOption = option.value;
        list.append(button); optionButtons.push(button);
      });
      visible = optionButtons;
      if (!visible.length) { const empty = document.createElement('p'); empty.className = 'select-no-results'; empty.setAttribute('role', 'status'); empty.textContent = words.noResults; list.append(empty); (search || trigger).removeAttribute('aria-activedescendant'); }
      else highlight(Math.max(0, visible.findIndex(button => button.getAttribute('aria-selected') === 'true')));
    };
    const open = () => {
      closeCurrent(); closeCurrent = () => close(); panel.hidden = false; trigger.setAttribute('aria-expanded', 'true');
      if (search) { search.value = ''; search.setAttribute('aria-expanded', 'true'); panel.querySelector('.language-reload-note').hidden = ![...document.querySelectorAll('input[type="file"]')].some(input => input.files.length); }
      position(); render(); position(); if (search) search.focus({ preventScroll: true });
    };
    trigger.addEventListener('click', () => panel.hidden ? open() : close());
    const keydown = event => {
      if (event.key === 'Escape') { if (!panel.hidden) { event.preventDefault(); event.stopPropagation(); close(true); } return; }
      if (event.key === 'Tab') { close(); return; }
      if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
        event.preventDefault(); const wasClosed = panel.hidden; if (wasClosed) open();
        if (event.key === 'Home') highlight(0); else if (event.key === 'End') highlight(visible.length - 1); else if (!wasClosed) highlight(active + (event.key === 'ArrowDown' ? 1 : -1)); return;
      }
      if (event.key === 'Enter' || (event.key === ' ' && event.target === trigger)) {
        event.preventDefault(); if (panel.hidden) open(); else visible[active]?.click(); return;
      }
      if (!search && event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
        event.preventDefault(); if (panel.hidden) open(); prefix += normalise(event.key); clearTimeout(prefixTimer); prefixTimer = setTimeout(() => { prefix = ''; }, 600);
        const index = visible.findIndex(button => normalise(button.textContent.trim()).startsWith(prefix)); if (index >= 0) highlight(index);
      }
    };
    trigger.addEventListener('keydown', keydown); search?.addEventListener('keydown', keydown); search?.addEventListener('input', () => { render(); position(); });
    document.addEventListener('pointerdown', event => { if (!wrapper.contains(event.target)) close(); });
    document.addEventListener('focusin', event => { if (!wrapper.contains(event.target)) close(); });
    window.addEventListener('resize', position); window.visualViewport?.addEventListener('resize', position);
    window.addEventListener('scroll', position, { capture: true, passive: true });
    select.addEventListener('change', update); select.addEventListener('invalid', event => { event.preventDefault(); trigger.focus(); trigger.classList.add('is-invalid'); trigger.setAttribute('aria-invalid', 'true'); });
    select.form?.addEventListener('reset', () => setTimeout(() => update(true), 0)); update();
  });

  document.querySelectorAll('[data-file-upload]').forEach(container => {
    const input = container.querySelector('input[type="file"]'); if (!input) return;
    container.classList.add('enhanced-upload'); input.tabIndex = -1;
    const choose = container.querySelector('[data-choose-file]'); choose.hidden = false;
    if (input.hasAttribute('aria-describedby')) choose.setAttribute('aria-describedby', input.getAttribute('aria-describedby'));
    if (input.hasAttribute('aria-invalid')) choose.setAttribute('aria-invalid', input.getAttribute('aria-invalid'));
    input.addEventListener('invalid', event => { event.preventDefault(); choose.setAttribute('aria-invalid', 'true'); choose.focus(); });
    const entry = container.querySelector('[data-file-entry]'); const state = container.querySelector('[data-file-state]');
    const name = container.querySelector('[data-file-name]'); const size = container.querySelector('[data-file-size]');
    const remove = container.querySelector('[data-remove-file]'); const retry = container.querySelector('[data-retry-file]');
    const message = container.querySelector('[data-file-message]'); const dropzone = container.querySelector('.file-dropzone');
    const audio = container.dataset.kind === 'audio';
    const describe = bytes => new Intl.NumberFormat(document.documentElement.lang, { style: 'unit', unit: bytes >= 1048576 ? 'megabyte' : 'kilobyte', maximumFractionDigits: 1 }).format(bytes / (bytes >= 1048576 ? 1048576 : 1024));
    let version=0, preparing=false;
    const render = async () => {
      const current=++version;
      preparing=false; container.removeAttribute('aria-busy'); choose.disabled=false;
      const file = input.files[0]; input.setCustomValidity(''); entry.classList.remove('file-entry-error'); message.textContent = ''; retry.hidden = true;
      if (!file) {
        entry.hidden = !container.dataset.existingUrl; remove.hidden = true;
        if (container.dataset.existingUrl) { name.textContent = words.saved; size.textContent = ''; state.replaceChildren(); const link = document.createElement('a'); link.href = container.dataset.existingUrl; link.textContent = words.viewFile; link.target = '_blank'; link.rel = 'noopener'; state.append(link); }
        return;
      }
      entry.hidden = false; remove.hidden = false; name.textContent = file.name; size.textContent = describe(file.size);
      if (!audio && window.FixItPhotoProcessing && typeof DataTransfer!=='undefined') {
        const processor=window.FixItPhotoProcessing, media=processor.words();
        preparing=true; container.setAttribute('aria-busy','true'); choose.disabled=true; input.setCustomValidity(media.wait); state.textContent=media.preparing;
        try {
          const result=await processor.prepare(file); if(current!==version)return;
          const transfer=new DataTransfer();transfer.items.add(result.file);input.files=transfer.files;
          name.textContent=result.file.name;size.textContent=describe(result.file.size);
          message.textContent=result.fallback ? media.fallback : result.optimized ? `${media.savedData}: ${Math.round((1-result.file.size/result.originalSize)*100)}%` : media.unchanged;
        } catch(error){if(current===version){input.setCustomValidity(error.message);state.textContent=error.message;entry.classList.add('file-entry-error');retry.hidden=false;choose.setAttribute('aria-invalid','true');}return;}
        finally {if(current===version){preparing=false;container.removeAttribute('aria-busy');choose.disabled=false;}}
      }
      let error = '';
      if (input.files[0].size > (audio ? 10 : 5) * 1024 * 1024) error = audio ? words.audioSize : words.photoSize;
      if (!audio && !['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) error = words.photoType;
      if (audio && !/\.(webm|ogg|mp3|wav|m4a|mp4)$/i.test(file.name)) error = words.fileError;
      state.textContent = error || words.ready; entry.classList.toggle('file-entry-error', Boolean(error)); retry.hidden = !error;
      if (error) choose.setAttribute('aria-invalid', 'true'); else choose.removeAttribute('aria-invalid');
      if (error) message.textContent = words.fileError;
      input.setCustomValidity(error);
    };
    choose.addEventListener('click', () => input.click()); retry.addEventListener('click', () => input.click());
    remove.addEventListener('click', () => { input.value = ''; input.setCustomValidity(''); input.dispatchEvent(new Event('change', { bubbles: true })); choose.focus(); });
    input.addEventListener('change', () => { choose.removeAttribute('aria-invalid'); render(); });
    input.form?.addEventListener('submit',event=>{if(preparing){event.preventDefault();event.stopImmediatePropagation();message.textContent=window.FixItPhotoProcessing.words().wait;choose.focus();}},true);
    input.form?.addEventListener('submit',event=>{if(!event.defaultPrevented && input.files.length && !preparing)state.textContent=window.FixItPhotoProcessing?.words().sending || words.ready;});
    const clearDrag = () => dropzone.classList.remove('is-dragging');
    ['dragenter', 'dragover'].forEach(type => dropzone.addEventListener(type, event => { event.preventDefault(); dropzone.classList.add('is-dragging'); }));
    dropzone.addEventListener('dragleave', event => { if (!dropzone.contains(event.relatedTarget)) clearDrag(); });
    dropzone.addEventListener('drop', event => {
      event.preventDefault(); clearDrag();
      if (event.dataTransfer.files.length !== 1) { message.textContent = words.singleFile; return; }
      try { input.files = event.dataTransfer.files; input.dispatchEvent(new Event('change', { bubbles: true })); }
      catch { message.textContent = words.fileError; choose.focus(); }
    });
    input.form?.addEventListener('reset', () => setTimeout(render, 0)); render();
  });
})();
