"use strict";
(() => {
  document.documentElement.classList.add('has-toasts');
  let region=document.getElementById('toast-region');
  if (!region) { region=document.createElement('section'); region.id='toast-region'; region.className='toast-region'; region.setAttribute('aria-label','Notifications'); document.body.append(region); }
  const sprite=document.querySelector('.brand-mark use')?.getAttribute('href')?.split('#')[0];
  const icon=name=>{
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'); svg.classList.add('icon'); svg.setAttribute('aria-hidden','true');
    const use=document.createElementNS('http://www.w3.org/2000/svg','use'); use.setAttribute('href',`${sprite}#${name}`); svg.append(use); return svg;
  };
  const enhance=toast=>{
    if (toast.dataset.ready) return; toast.dataset.ready='true';
    const tone=toast.dataset.tone, close=toast.querySelector('.toast-close');
    toast.querySelector('.toast-icon').replaceChildren(icon(['error','warning'].includes(tone) ? 'warning' : tone==='success' ? 'check' : 'help'));
    close.hidden=false;
    let timer;
    const stop=()=>clearTimeout(timer);
    const remove=()=>{stop();document.removeEventListener('visibilitychange',visibility);toast.remove();};
    const start=()=>{ stop(); if (!document.hidden && !toast.matches(':hover,:focus-within') && !['error','warning'].includes(tone)) timer=setTimeout(remove,8000); };
    const visibility=()=>{if(document.hidden)stop();else start();};
    close.addEventListener('click',remove);
    toast.addEventListener('mouseenter',stop); toast.addEventListener('mouseleave',start);
    toast.addEventListener('focusin',stop); toast.addEventListener('focusout',start);
    document.addEventListener('visibilitychange',visibility);
    start();
  };
  const show=(text,{tone='info'}={})=>{
    if (!text?.trim()) return;
    tone=['success','info','warning','error'].includes(tone) ? tone : 'info';
    if ([...region.querySelectorAll('.toast-message')].some(node=>node.textContent===text)) return;
    const toast=document.createElement('div'); toast.className=`toast toast-${tone}`; toast.dataset.tone=tone;
    toast.setAttribute('role',tone==='error' ? 'alert' : 'status');
    const mark=document.createElement('span'); mark.className='toast-icon';
    const message=document.createElement('p'); message.className='toast-message'; message.textContent=text;
    const close=document.createElement('button'); close.type='button'; close.className='toast-close'; close.setAttribute('aria-label','Dismiss notification'); close.append(icon('close'));
    toast.append(mark,message,close); region.append(toast); enhance(toast); return toast;
  };
  region.querySelectorAll('[data-toast-message]').forEach(enhance);
  document.querySelectorAll('[data-toast],.auth-card .errorlist.nonfield').forEach(source=>{
    show(source.textContent.trim(),{tone:source.dataset.tone || (source.classList.contains('errorlist') ? 'error' : 'info')}); source.hidden=true;
  });
  window.FixItToasts={show};
})();
