"use strict";
(() => {
  const element = document.getElementById('pulse-map');
  if (!element || !window.L || !window.FixItMaps) return;
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
  element.hidden = false;
  const map = FixItMaps.create(element);
  const markers = new Map(); const layer = L.layerGroup().addTo(map);
  let activeData;
  const draw = (data, fit = true) => {
    activeData = data;
    layer.clearLayers(); markers.clear(); const bounds = [];
    const groups = new Map();
    data.reports.forEach(report => {
      const point = map.project([report.latitude, report.longitude], map.getZoom());
      const key = `${Math.round(point.x / 44)},${Math.round(point.y / 44)}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(report); bounds.push([report.latitude, report.longitude]);
    });
    groups.forEach(reports => {
      const report = reports[0];
      const icon = document.createElement('span'); icon.className = `report-pin pin-${report.confirmed ? 'confirmed' : report.status}`;
      if (reports.some(item => item.approximate)) icon.classList.add('pin-approximate');
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.classList.add('icon'); svg.setAttribute('aria-hidden', 'true');
      const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
      const sprite = document.querySelector('.brand-mark use').getAttribute('href').split('#')[0];
      use.setAttribute('href', `${sprite}#${reports.length > 1 ? 'map' : report.confirmed ? 'shield' : report.category}`); svg.append(use); icon.append(svg);
      if (reports.length > 1) { icon.classList.add('pin-cluster'); const count = document.createElement('span'); count.className = 'pin-cluster-count'; count.textContent = reports.length; icon.append(count); }
      const content = document.createElement('div');
      reports.forEach(item => {
        const row = document.createElement('div'); row.className = 'popup-report';
        const title = document.createElement('strong'); title.textContent = item.title;
        const status = document.createElement('p'); status.textContent = item.confirmed ? 'Resident confirmed' : item.status_label;
        const address = document.createElement('p'); address.textContent = item.address || item.neighbourhood;
        if (item.approximate) address.append(document.createTextNode(' · Approximate location'));
        const link = document.createElement('a'); link.href = item.url; link.textContent = 'View report and progress';
        row.append(title, status, address, link); content.append(row);
      });
      const latitude = reports.reduce((sum, item) => sum + item.latitude, 0) / reports.length;
      const longitude = reports.reduce((sum, item) => sum + item.longitude, 0) / reports.length;
      const marker = L.marker([latitude, longitude], { title: reports.length > 1 ? `${reports.length} reports near this location` : `${report.title} · ${report.status_label}`,
        icon: L.divIcon({ className: 'report-map-marker', html: icon, iconSize: [34, 40], iconAnchor: [17, 38] }) }).bindPopup(content).addTo(layer);
      reports.forEach(item => markers.set(item.reference, marker));
    });
    if (fit && bounds.length) map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
    document.getElementById('pulse-total').textContent = data.total;
    document.getElementById('pulse-open').textContent = data.open;
    document.getElementById('pulse-confirmed').textContent = data.confirmed;
    document.getElementById('pulse-coverage').textContent = `${data.located_total} reports have a location pin. ${data.unlocated_total || 0} still need a location correction.${data.truncated ? ' Map limited to 500 pins; narrow your filters.' : ''} Dashed pins are approximate area locations.`;
    document.getElementById('pulse-updated').textContent = `Map updated ${new Date(data.updated_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}. Counts reflect saved reports.`;
  };
  draw(JSON.parse(document.getElementById('pulse-data').textContent));
  map.on('zoomend', () => draw(activeData, false));
  document.querySelectorAll('.show-on-map').forEach(button => {
    button.hidden = false;
    button.addEventListener('click', () => {
      const open = () => markers.get(button.dataset.reference)?.openPopup();
      map.once('moveend', open);
      map.setView([Number(button.dataset.latitude), Number(button.dataset.longitude)], 16, { animate: false });
      open();
      element.scrollIntoView({ behavior: 'auto', block: 'center' }); element.tabIndex = 0; element.focus({ preventScroll: true });
    });
  });
  const refresh = document.getElementById('refresh-pulse'); refresh.hidden = false;
  refresh.addEventListener('click', () => {
    refresh.disabled = true;
    // Reload the filtered view so pins, counts and the accessible list agree.
    location.reload();
  });
  fetch(document.getElementById('map-library').dataset.roadsUrl).then(response => response.json()).then(data => {
    if (data.source_timestamp) document.getElementById('map-source-date').textContent = `Reference data: ${new Date(data.source_timestamp).toLocaleDateString()}.`;
  }).catch(() => {});
})();
