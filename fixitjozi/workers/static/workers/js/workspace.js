"use strict";
(() => {
  const element = document.getElementById("worker-job-map");
  const source = document.getElementById("worker-map-data");
  const status = document.getElementById("job-map-status");
  if (!element || !source) return;
  if (!window.L || !window.FixItMaps) {
    status.textContent = "The map could not load. Use the written addresses and Open map links.";
    return;
  }
  const jobs = JSON.parse(source.textContent);
  const map = FixItMaps.create(element);
  const markers = [];
  jobs.forEach(job => {
    if (!Number.isFinite(job.latitude) || !Number.isFinite(job.longitude)) return;
    const popup = document.createElement("div");
    const link = document.createElement("a");
    link.href = job.url; link.textContent = job.title;
    const details = document.createElement("p");
    details.textContent = `${job.reference} · ${job.status} · Priority: ${job.priority}`;
    const address = document.createElement("p");
    address.textContent = job.address + (job.approximate ? " · approximate area pin" : "");
    popup.append(link, details, address);
    markers.push(L.marker([job.latitude, job.longitude]).addTo(map).bindPopup(popup));
  });
  const fitJobs = () => {
    if (markers.length === 1) map.setView(markers[0].getLatLng(), 16);
    else if (markers.length) map.fitBounds(L.featureGroup(markers).getBounds(), {padding: [30, 30], maxZoom: 16});
  };
  fitJobs();
  element.dataset.jobPins = String(markers.length);
  status.textContent = `${markers.length} job location${markers.length === 1 ? "" : "s"} shown. Approximate pins are labelled in the popups.`;
  const disclosure = element.closest("details");
  disclosure?.addEventListener("toggle", () => {
    if (disclosure.open) window.requestAnimationFrame(() => { map.invalidateSize(); fitJobs(); });
  });
})();
