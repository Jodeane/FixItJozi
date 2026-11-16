"use strict";
(() => {
  const print = document.querySelector('.print-label');
  if (print) { print.hidden = false; print.addEventListener('click', () => window.print()); }
  const element = document.getElementById('asset-map');
  if (!element) return;
  const status = document.getElementById('asset-pin-status');
  if (!window.L || !window.FixItMaps) { status.textContent = 'Map unavailable. The written address and coordinates remain usable.'; return; }
  const editable = element.dataset.editable === 'true';
  const lat = editable ? document.getElementById('id_latitude') : null;
  const lon = editable ? document.getElementById('id_longitude') : null;
  const map = FixItMaps.create(element);
  let marker;
  const sync = () => {
    const a = editable ? lat.value.trim() : element.dataset.latitude;
    const b = editable ? lon.value.trim() : element.dataset.longitude;
    if (!a || !b || !Number.isFinite(Number(a)) || !Number.isFinite(Number(b)) || Math.abs(Number(a)) > 90 || Math.abs(Number(b)) > 180) {
      status.textContent = 'Select a valid asset position or enter both coordinates.'; return;
    }
    const point = [Number(a), Number(b)];
    if (marker) marker.setLatLng(point); else marker = L.marker(point).addTo(map);
    map.setView(point,16); element.dataset.assetPin = 'ready';
    status.textContent = editable ? 'Asset position selected. Save the form to register it.' : 'Registered asset location.';
  };
  if (editable) {
    map.on('click', event => { lat.value = event.latlng.lat.toFixed(6); lon.value = event.latlng.lng.toFixed(6); sync(); });
    lat.addEventListener('change',sync); lon.addEventListener('change',sync);
  }
  sync();
})();
