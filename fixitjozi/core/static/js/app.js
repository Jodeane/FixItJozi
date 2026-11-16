"use strict";
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-my-filter]').forEach(button => {
    button.addEventListener('click', () => {
      const list = document.querySelector('[data-my-list]');
      if (!list) return;
      document.querySelectorAll('[data-my-filter]').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
      let visible = 0;
      list.querySelectorAll('[data-status]').forEach(report => {
        report.hidden = button.dataset.myFilter === 'open' ? report.dataset.status === 'resolved' : button.dataset.myFilter === 'resolved' ? report.dataset.status !== 'resolved' : false;
        if (!report.hidden) visible += 1;
      });
      const empty = list.querySelector('.filtered-empty');
      if (empty) empty.hidden = visible > 0;
    });
  });
  const updatePersonalNav = () => {
    if (Boolean(document.getElementById('my-reports')) || location.pathname === '/') {
      document.querySelectorAll('[data-home-nav]').forEach(link => {
        if (location.hash === '#my-reports') link.removeAttribute('aria-current');
        else link.setAttribute('aria-current', 'page');
      });
    }
    document.querySelectorAll('[data-personal-nav]').forEach(link => {
      if (Boolean(document.getElementById('my-reports')) && location.hash === '#my-reports') link.setAttribute('aria-current', 'page');
      else if (location.pathname !== '/track/') link.removeAttribute('aria-current');
    });
  };
  updatePersonalNav();
  window.addEventListener('hashchange', updatePersonalNav);
  document.querySelectorAll('.account-menu').forEach(menu => {
    document.addEventListener('click', event => { if (!menu.contains(event.target)) menu.open = false; });
    menu.addEventListener('keydown', event => { if (event.key === 'Escape') { menu.open = false; menu.querySelector('summary').focus(); } });
  });
  window.addEventListener('pageshow', () => {
    document.querySelectorAll('[data-busy-form] button[type="submit"]').forEach(button => {
      button.disabled = false;
      if (button.dataset.originalLabel) button.innerHTML = button.dataset.originalLabel;
    });
  });
  const menu = document.querySelector('.menu-toggle');
  const nav = document.querySelector('#main-nav');
  if (menu && nav) {
    menu.hidden = false;
    const narrow = window.matchMedia('(max-width: 760px)');
    const update = () => { nav.hidden = narrow.matches && menu.getAttribute('aria-expanded') !== 'true'; };
    menu.addEventListener('click', () => { menu.setAttribute('aria-expanded', String(menu.getAttribute('aria-expanded') !== 'true')); update(); });
    document.addEventListener('keydown', event => { if (event.key === 'Escape' && narrow.matches && !nav.hidden) { menu.setAttribute('aria-expanded', 'false'); update(); menu.focus(); } });
    narrow.addEventListener('change', update);
    update();
  }
  document.querySelectorAll('[data-busy-form]').forEach(form => {
    form.addEventListener('submit', () => {
      const button = form.querySelector('button[type="submit"]');
      if (button) { button.dataset.originalLabel = button.innerHTML; button.disabled = true; button.textContent = button.dataset.busyLabel || button.textContent; }
    });
  });
  document.querySelectorAll('[data-countdown]').forEach(button => {
    const status = button.parentElement.querySelector('[data-countdown-status]');
    const end = Date.now() + Number(button.dataset.countdown || 0) * 1000;
    let timer;
    const tick = () => {
      const remaining = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      button.disabled = remaining > 0;
      if (status) status.textContent = remaining > 0 ? `${remaining}s` : '';
      if (!remaining) window.clearInterval(timer);
    };
    tick(); timer = window.setInterval(tick, 1000);
  });
  document.querySelectorAll('[data-copy-link]').forEach(button => {
    if (!navigator.clipboard || !window.isSecureContext) return;
    button.hidden = false;
    button.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(button.dataset.copyLink); window.FixItToasts?.show(button.dataset.copiedLabel || 'Link copied',{tone:'success'}); }
      catch { window.FixItToasts?.show('Unable to copy the link. You can copy the address from your browser.',{tone:'error'}); }
    });
  });
  document.querySelectorAll('[data-clear-draft]').forEach(element => {
    try { window.localStorage.removeItem(element.dataset.clearDraft); } catch { /* Browser storage is optional. */ }
  });
  const mapElement = document.getElementById('community-map');
  const mapButton = document.getElementById('toggle-community-map');
  const mapData = document.getElementById('community-map-data');
  if (!mapElement || !mapButton || !mapData || typeof window.L === 'undefined') return;
  let reports;
  try { reports = JSON.parse(mapData.textContent); } catch { return; }
  if (typeof reports === 'string') { try { reports = JSON.parse(reports); } catch { return; } }
  if (!Array.isArray(reports)) return;
  const locatedReports = reports.filter(item => Number.isFinite(Number(item.latitude ?? item.lat)) && Number.isFinite(Number(item.longitude ?? item.lng ?? item.lon)) && (item.latitude ?? item.lat) != null && (item.longitude ?? item.lng ?? item.lon) != null);
  if (!locatedReports.length) return;
  mapButton.hidden = false;
  let map;
  const showText = mapButton.innerHTML;
  mapButton.addEventListener('click', () => {
    const open = mapButton.getAttribute('aria-expanded') !== 'true';
    mapButton.setAttribute('aria-expanded', String(open));
    mapElement.hidden = !open;
    const note = document.getElementById('community-map-note');
    if (note) note.hidden = !open;
    if (open) mapButton.textContent = mapButton.dataset.hideLabel || 'Hide map';
    else mapButton.innerHTML = showText;
    if (!open) return;
    if (!map) {
      map = FixItMaps.create(mapElement);
      const bounds = [];
      locatedReports.forEach(item => {
        const point = [Number(item.latitude ?? item.lat), Number(item.longitude ?? item.lng ?? item.lon)];
        const content = document.createElement('div');
        const title = document.createElement('strong'); title.textContent = item.title || item.reference_number || item.ref || 'Community report'; content.append(title);
        if (item.approximate) { const note = document.createElement('p'); note.textContent = 'Approximate neighbourhood location'; content.append(note); }
        const reference = item.reference_number || item.reference || item.ref;
        if (reference) { const line = document.createElement('p'); const link = document.createElement('a'); link.href = `/reports/${encodeURIComponent(reference)}/`; link.textContent = 'View report →'; line.append(link); content.append(line); }
        L.marker(point).addTo(map).bindPopup(content); bounds.push(point);
      });
      if (bounds.length) map.fitBounds(bounds, { padding: [25, 25], maxZoom: 15 });
    }
    window.setTimeout(() => map.invalidateSize(), 50);
  });
});
