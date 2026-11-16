"use strict";
/* A local vector reference layer remains visible beneath ordinary online tiles. */
window.FixItMaps = (() => {
  const script = document.getElementById('map-library');
  const roadsURL = script?.dataset.roadsUrl;
  let roads;
  const data = () => roads ||= fetch(roadsURL, { credentials: 'same-origin' }).then(response => {
    if (!response.ok) throw new Error('Reference map unavailable'); return response.json();
  });
  const center = [-25.9992, 28.1263];
  // Canvas/vector layers cannot inherit CSS variables directly. Read the same
  // shared tokens used by controls so map previews follow the site palette.
  const readColors=()=>{const theme=getComputedStyle(document.documentElement);return Object.fromEntries(['ink','accent','surface','muted','link','map-road'].map(name=>[name,theme.getPropertyValue(`--${name}`).trim()]));};
  const colors=readColors(); document.addEventListener('theme:change',()=>Object.assign(colors,readColors()));
  function create(element, options = {}) {
    const map = L.map(element, { scrollWheelZoom: false, preferCanvas: true, ...options }).setView(center, 12);
    map.attributionControl.setPrefix('<a href="https://leafletjs.com/">Leaflet</a>');
    map.attributionControl.addAttribution('© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>');
    const status = document.createElement('div'); status.className = 'map-availability';
    const text = document.createElement('span'); text.textContent = 'Loading street map…';
    const retry = document.createElement('button'); retry.type = 'button'; retry.textContent = 'Retry street map'; retry.hidden = true;
    status.append(text, retry); element.after(status);
    let tiles, tileTimer, failures = 0, loaded = 0, failed = false, fallbackReady = false;
    const showFallback = () => {
      window.clearTimeout(tileTimer);
      failed = true;
      // Leaflet still reads its layer inside tileerror/load callbacks. Remove it
      // on the next turn, after that callback has finished using the map.
      const failedLayer = tiles;
      window.setTimeout(() => { if (failedLayer && map.hasLayer(failedLayer)) map.removeLayer(failedLayer); }, 0);
      text.textContent = fallbackReady ? 'Local reference map · principal roads and places. Street tiles unavailable.' : 'Street tiles unavailable. Report pins and the list remain usable.';
      retry.hidden = false; element.dataset.mapMode = fallbackReady ? 'local' : 'pins';
    };
    const loadTiles = () => {
      window.clearTimeout(tileTimer);
      failures = 0; loaded = 0; failed = false; retry.hidden = true; text.textContent = 'Loading street map…';
      tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, minZoom: 3, zIndex: 2,
        keepBuffer: 1, updateWhenIdle: true });
      tiles.on('tileload', () => { if (failed) return; window.clearTimeout(tileTimer); loaded++; text.textContent = 'OpenStreetMap · street details available.'; element.dataset.mapMode = 'online'; });
      tiles.on('tileerror', () => { failures++; if (failures >= 3) showFallback(); });
      tiles.on('load', () => { if (!loaded && failures) showFallback(); });
      tiles.addTo(map);
      tileTimer = window.setTimeout(() => { if (!loaded && !failed) showFallback(); }, 8000);
    };
    retry.addEventListener('click', loadTiles);
    data().then(collection => {
      const roadStyle=feature=>({ color: feature.properties.railway ? colors.muted : /motorway|trunk/.test(feature.properties.highway) ? colors.accent : colors['map-road'],
        weight: /motorway|trunk/.test(feature.properties.highway) ? 4 : 2.5, opacity: 1, dashArray: feature.properties.railway ? '3 5' : null });
      const roadLayer=L.geoJSON(collection, {
        filter: feature => feature.geometry.type !== 'Point',
        style: roadStyle,
        onEachFeature: (feature, layer) => { if (feature.properties.name) layer.bindTooltip(document.createTextNode(feature.properties.name), { sticky: true }); }
      }).addTo(map);
      document.addEventListener('theme:change',()=>roadLayer.setStyle(roadStyle));
      collection.features.filter(feature => feature.geometry.type === 'Point' && /^(Midrand|Halfway House|Halfway Gardens|Vorna Valley|Noordwyk|Carlswald|Rabie Ridge|Kaalfontein|Ivory Park|Ebony Park|Waterfall)$/i.test(feature.properties.name)).forEach(feature => {
        const label = document.createElement('span'); label.className = 'map-place-label'; label.textContent = feature.properties.name;
        L.marker([feature.geometry.coordinates[1], feature.geometry.coordinates[0]], { interactive: false, keyboard: false,
          icon: L.divIcon({ className: 'map-place', html: label, iconSize: [100, 18] }), zIndexOffset: -1000 }).addTo(map);
      });
      fallbackReady = true; if (failed) showFallback();
    }).catch(() => { if (failed) showFallback(); });
    loadTiles();
    return map;
  }
  return { create, center, colors };
})();
