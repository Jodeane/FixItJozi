"use strict";
/* Runs before styles to avoid a light flash; a preference contains no account data. */
(() => {
  const root=document.documentElement, device=matchMedia('(prefers-color-scheme: dark)');
  const valid=value=>['light','dark','auto'].includes(value) ? value : 'auto';
  let preference='auto'; try {preference=valid(localStorage.getItem('theme'));} catch { /* Session-only appearance. */ }
  function apply(value,persist=false) {
    preference=valid(value); root.dataset.themePreference=preference;
    root.dataset.theme=preference==='auto' ? device.matches ? 'dark' : 'light' : preference;
    root.style.colorScheme=root.dataset.theme;
    if (persist) {try {localStorage.setItem('theme',preference);} catch {}}
    const meta=document.querySelector('meta[name="theme-color"]'); if(meta)meta.content=root.dataset.theme==='dark' ? '#051F20' : '#F5F8F3';
    document.querySelectorAll('[data-theme-choice]').forEach(input=>{input.checked=input.value===preference;});
    document.dispatchEvent(new CustomEvent('theme:change',{detail:root.dataset.theme}));
  }
  apply(preference);
  device.addEventListener('change',()=>{if(preference==='auto')apply('auto');});
  window.addEventListener('storage',event=>{if(event.key==='theme' || event.key===null)apply(valid(event.newValue));});
  document.addEventListener('DOMContentLoaded',()=>{
    apply(preference);
    document.querySelectorAll('[data-theme-choice]').forEach(input=>input.addEventListener('change',()=>apply(input.value,true)));
    document.querySelectorAll('[data-theme-menu]').forEach(menu=>{
      menu.hidden=false;
      menu.addEventListener('keydown',event=>{if(event.key==='Escape'){menu.open=false;menu.querySelector('summary').focus();}});
      document.addEventListener('pointerdown',event=>{if(!menu.contains(event.target))menu.open=false;});
    });
  });
  window.FixItTheme={set:value=>apply(value,true),get:()=>preference};
})();
