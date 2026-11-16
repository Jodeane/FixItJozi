"use strict";
(async () => {
  const form = document.getElementById('report-form');
  if (!form) return;
  if (!await window.FixItDraftBootstrap) return;
  form.hidden=false;
  const saveDraft = () => window.FixItDrafts?.save();
  const assetBound = form.dataset.assetLocked === 'true';
  const messages = document.getElementById('report-translations').dataset;
  const field = name => form.elements.namedItem(name);
  const steps = [...form.querySelectorAll('[data-step]')];
  const progress = form.querySelector('.wizard-progress');
  const controls = form.querySelector('.wizard-controls');
  const back = document.getElementById('wizard-back');
  const next = document.getElementById('wizard-next');
  const submit = document.getElementById('submit-report');
  const originalSubmit = submit.innerHTML;
  const existingAudio = form.dataset.existingAudio;
  const stepLabel = document.getElementById('wizard-step-label');
  const categories = document.getElementById('category-options');
  const reviewElement = document.getElementById('report-review');
  const clientError = document.createElement('div');
  clientError.className = 'notice notice-error'; clientError.hidden = true;
  clientError.setAttribute('role', 'alert');
  progress.after(clientError);
  const showError = text => { clientError.textContent = text; clientError.hidden = false; };
  let current = 0;
  let furthest = 0;
  let editing = false;
  let checkNearby = () => {};
  let initialiseMap = () => {};
  let map, marker, previewMarker;
  const completedSteps = new Set();
  const indicators = [...progress.querySelectorAll('li')];
  const stepNames = indicators.map(item => item.querySelector('button').textContent.replace(/^\s*\d+\s*/, '').trim());
  const paintProgress = () => indicators.forEach((item, i) => {
    const completed = completedSteps.has(i) && i !== current;
    item.classList.toggle('completed', completed);
    if (i === current) item.setAttribute('aria-current', 'step'); else item.removeAttribute('aria-current');
    const button = item.querySelector('button'); button.disabled = i > furthest;
    button.setAttribute('aria-label', stepNames[i] + (completed ? `, ${messages.completed}` : ''));
  });
  form.addEventListener('input', event => {
    const index = steps.findIndex(step => step.contains(event.target));
    if (index >= 0) { for (let i = index; i < steps.length; i++) completedSteps.delete(i); paintProgress(); }
  });
  form.addEventListener('change', event => {
    const index = steps.findIndex(step => step.contains(event.target));
    if (index >= 0) { for (let i = index; i < steps.length; i++) completedSteps.delete(i); paintProgress(); }
  });
  const selectedLabel = name => {
    const control = field(name);
    return control.selectedOptions ? control.selectedOptions[0]?.textContent || messages.notAdded : control.value.trim() || messages.notAdded;
  };
  const review = () => {
    reviewElement.replaceChildren();
    const makeSection = (title, index, rows) => {
      const section = document.createElement('section'); section.className = 'review-section';
      const header = document.createElement('header'); const heading = document.createElement('h3'); heading.textContent = title;
      const edit = document.createElement('button'); edit.type = 'button'; edit.className = 'text-button'; edit.textContent = assetBound && index === 1 ? 'Review location' : messages.edit;
      edit.setAttribute('aria-label', `${messages.edit}: ${title}`);
      edit.addEventListener('click', () => { editing = true; showStep(index); });
      header.append(heading, edit); section.append(header);
      const list = document.createElement('dl');
      rows.forEach(([label, value]) => { const row = document.createElement('div'); const term = document.createElement('dt'); const description = document.createElement('dd'); term.textContent = label; description.textContent = value; row.append(term, description); list.append(row); });
      section.append(list); reviewElement.append(section); return section;
    };
    const evidence = makeSection(messages.photo, 0, []);
    const pictures = window.FixItPhotos?.items() || [];
    pictures.forEach(picture => { const image = document.createElement('img'); image.className = 'review-photo'; image.src = picture.url; image.alt = messages.photoAdded; evidence.append(image); });
    if (!pictures.length) { const note = document.createElement('p'); note.textContent = messages.notAdded; evidence.append(note); }
    const player = document.getElementById('voice-preview');
    if (player.getAttribute('src')) { const audio = document.createElement('audio'); audio.controls = true; audio.src = player.src; evidence.append(audio); }
    if (field('voice_transcript').value.trim()) { const text = document.createElement('p'); text.textContent = field('voice_transcript').value.trim(); evidence.append(text); }
    if (assetBound) makeSection('Registered asset', 1, [['Asset', document.querySelector('.asset-report-context h2, .asset-report-context strong').textContent]]);
    const locationRows = [[messages.location, selectedLabel('address')]];
    locationRows.push(['Map location', field('latitude').value ? field('location_accuracy').value === 'area' ? 'Approximate neighbourhood / street pin' : 'Selected location pin' : 'No pin. This report will appear in the list until a location is added.']);
    if (field('neighbourhood').value) locationRows.push([field('neighbourhood').labels[0].textContent, selectedLabel('neighbourhood')]);
    if (field('latitude').value && field('longitude').value) locationRows.push([messages.coordinates, `${field('latitude').value}, ${field('longitude').value}`]);
    makeSection(messages.location, 1, locationRows);
    makeSection(messages.category, 2, [[messages.category, selectedLabel('issue_type')]]);
    const detailRows = [[messages.title, selectedLabel('title')], [messages.description, selectedLabel('description')]];
    if (field('subcategory').value.trim()) detailRows.push([field('subcategory').labels[0].textContent.trim(), selectedLabel('subcategory')]);
    makeSection(messages.details, 3, detailRows);
  };
  const showStep = (index, focus = true) => {
    current = Math.max(0, Math.min(steps.length - 1, index));
    if (current !== 1) cancelReverse();
    furthest = Math.max(furthest, current);
    steps.forEach((step, i) => { step.hidden = i !== current; });
    paintProgress();
    back.disabled = current === 0 && !editing;
    next.hidden = current === steps.length - 1;
    submit.hidden = current !== steps.length - 1;
    next.textContent = editing ? messages.saveChanges : form.dataset.nextLabel;
    stepLabel.textContent = `${current + 1} / ${steps.length}`;
    if (current === steps.length - 1) { editing = false; review(); }
    if (current === 1) { initialiseMap(); if (map) window.setTimeout(() => map.invalidateSize(), 50); }
    if (current === 2 && field('issue_type').value) window.setTimeout(checkNearby, 0);
    if (focus) { const legend = steps[current].querySelector('legend'); legend.tabIndex = -1; legend.focus({ preventScroll: true }); form.scrollIntoView({ behavior: 'auto', block: 'start' }); }
  };
  const revealInvalid = control => {
    const index = steps.findIndex(step => step.contains(control));
    if (index >= 0) showStep(index);
    const details = control.closest('details'); if (details) details.open = true;
    control.focus(); control.reportValidity();
  };
  const validateStep = index => {
    if(window.FixItPhotos?.preparing()){showError(window.FixItPhotoProcessing.words().wait);showStep(0);document.getElementById('photo-upload-status').scrollIntoView({block:'center'});return false;}
    if (index === 0 && ['recording','finishing','transcribing'].includes(document.getElementById('voice-recorder').dataset.state)) { showError('Finish the recording or wait for transcription. You can cancel transcription to continue with your audio.'); return false; }
    if (index === 2 && !field('issue_type').value) { if (current !== index) showStep(index); showError(messages.categoryError); categories.querySelector('button')?.focus(); return false; }
    if (index === 3) {
      field('title').setCustomValidity(field('title').value.trim().length < 5 ? messages.titleError : '');
    }
    const invalid = [...steps[index].querySelectorAll('input,select,textarea')].find(control => !control.checkValidity());
    if (invalid) { revealInvalid(invalid); return false; }
    if (index === 1) {
      if (!field('latitude').value && !field('longitude').value) {
        const area = areaLocations[field('neighbourhood').value];
        if (area) choosePoint(area[0],area[1],true);
        else { showError('Choose an address suggestion, place a map pin, or select a neighbourhood so your report can appear on the map.'); field('address').focus(); return false; }
      }
      const lat = field('latitude').value.trim(), lon = field('longitude').value.trim();
      if (!field('address').value.trim() && !(lat && lon)) { if (current !== index) showStep(index); showError(messages.locationError); field('address').focus(); return false; }
      if (Boolean(lat) !== Boolean(lon)) { if (current !== index) showStep(index); showError(messages.pairError); field('latitude').closest('details').open = true; field('latitude').focus(); return false; }
    }
    if (index === 3 && !field('description').value.trim() && !(window.FixItPhotos?.items().length) && !field('voice_note').files.length && !field('voice_transcript').value.trim() && !existingAudio) { if (current !== index) showStep(index); showError(messages.evidenceError); field('description').focus(); return false; }
    completedSteps.add(index); paintProgress(); return true;
  };
  field('title').minLength = 5;
  field('title').addEventListener('input', () => field('title').setCustomValidity(''));
  field('description').rows = 3;
  const sprite = document.querySelector('.brand-mark use').getAttribute('href').split('#')[0];
  const initialCategory = new URLSearchParams(location.search).get('category');
  if (!field('issue_type').value && [...field('issue_type').options].some(option => option.value === initialCategory)) field('issue_type').value = initialCategory;
  const guidance = JSON.parse(document.getElementById('category-guidance-data').textContent);
  const guidancePanel = document.getElementById('category-guidance');
  const detailsHeading = document.getElementById('details-heading');
  const defaultHeading = detailsHeading.textContent;
  const defaultPlaceholders = Object.fromEntries(['title','description','subcategory'].map(name => [name,field(name).placeholder]));
  const refreshCategories = () => {
    const value = field('issue_type').value, item = guidance[value];
    categories.querySelectorAll('button').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.value === value)));
    guidancePanel.hidden = !item;
    detailsHeading.textContent = item?.heading || defaultHeading;
    steps[3].dataset.category = value;
    if (item) {
      document.getElementById('category-guidance-label').textContent = selectedLabel('issue_type');
      document.getElementById('category-guidance-hint').textContent = item.hint;
      guidancePanel.querySelector('use').setAttribute('href', `${sprite}#${value}`);
    }
    field('title').placeholder = item?.title || defaultPlaceholders.title;
    field('description').placeholder = item?.example || defaultPlaceholders.description;
    field('subcategory').placeholder = item?.specific || defaultPlaceholders.subcategory;
  };
  [...field('issue_type').options].filter(option => option.value).forEach(option => {
    const button = document.createElement('button'); button.type = 'button'; button.className = 'category-choice'; button.dataset.value = option.value;
    const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); icon.classList.add('icon'); icon.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS('http://www.w3.org/2000/svg', 'use'); use.setAttribute('href', `${sprite}#${option.value}`); icon.append(use);
    const label = document.createElement('span'); label.textContent = option.textContent;
    button.append(icon, label);
    button.addEventListener('click', () => { field('issue_type').value = option.value; field('issue_type').dispatchEvent(new Event('change', { bubbles: true })); refreshCategories(); clientError.hidden = true; checkNearby(); });
    categories.append(button);
  });
  categories.hidden = false; document.querySelector('.native-category').hidden = true; refreshCategories();
  field('issue_type').addEventListener('change', refreshCategories);
  form.noValidate = true; form.classList.add('js-wizard'); progress.hidden = false; controls.hidden = false; controls.append(submit);
  const firstError = steps.findIndex(step => step.querySelector('.has-error'));
  next.addEventListener('click', () => { clientError.hidden = true; if (validateStep(current)) showStep(editing ? steps.length - 1 : current + 1); });
  back.addEventListener('click', () => { clientError.hidden = true; showStep(editing ? steps.length - 1 : current - 1); });
  progress.querySelectorAll('[data-go-step]').forEach(button => button.addEventListener('click', () => {
    const destination = Number(button.dataset.goStep);
    if (destination <= furthest && (destination < current || validateStep(current))) { editing = current === steps.length - 1; showStep(destination); }
  }));
  form.addEventListener('submit', event => {
    clientError.hidden = true;
    if (current !== steps.length - 1) { event.preventDefault(); if (validateStep(current)) showStep(editing ? steps.length - 1 : current + 1); return; }
    for (let index = 0; index < steps.length; index += 1) { if (!validateStep(index)) { event.preventDefault(); return; } }
    event.preventDefault();
    if (window.FixItDrafts) window.FixItDrafts.submit();
    else showError('Draft storage is still preparing. Try again shortly.');
  });
  form.querySelectorAll('.error-summary a').forEach(link => link.addEventListener('click', event => {
    const control = document.getElementById(link.hash.slice(1)); if (!control) return;
    event.preventDefault(); const index = steps.findIndex(step => step.contains(control)); if (index >= 0) showStep(index);
    if (control.name === 'issue_type') { categories.querySelector('button')?.focus(); return; }
    const details = control.closest('details'); if (details) details.open = true; control.focus();
  }));
  window.addEventListener('pageshow', () => { if (!window.FixItDrafts?.pending?.()) { submit.disabled = false; submit.innerHTML = originalSubmit; } });

  const nearbyPanel = document.getElementById('nearby-panel');
  const nearbyStatus = document.getElementById('nearby-status');
  const nearbyResults = document.getElementById('nearby-results');
  let nearbyController, lastNearbyQuery;
  checkNearby = async () => {
    if (!field('issue_type').value) return;
    if (!navigator.onLine) { nearbyStatus.textContent='Nearby reports need a connection. Your offline report can continue.'; return; }
    nearbyPanel.hidden = false;
    const params = new URLSearchParams({ category: field('issue_type').value, latitude: field('latitude').value,
      longitude: field('longitude').value, neighbourhood: field('neighbourhood').value, exclude: form.dataset.editingReference || '' });
    if (field('location_accuracy').value === 'area') { params.delete('latitude'); params.delete('longitude'); }
    if (!field('latitude').value && !field('neighbourhood').value) { nearbyStatus.textContent = messages.nearbyLocation; nearbyResults.replaceChildren(); return; }
    if (lastNearbyQuery === params.toString()) return;
    lastNearbyQuery = params.toString(); nearbyController?.abort(); nearbyController = new AbortController();
    nearbyStatus.textContent = messages.nearbyLoading; nearbyResults.replaceChildren();
    try {
      const response = await fetch(`${form.dataset.nearbyUrl}?${params}`, { signal: nearbyController.signal, headers: { Accept: 'application/json' } });
      if (!response.ok) throw new Error('Nearby search unavailable');
      const body = await response.json();
      nearbyStatus.textContent = body.results.length ? (body.match_type === 'distance' ? 'Similar open reports within 150 metres.' : messages.nearbyArea) : messages.nearbyEmpty;
      body.results.forEach(report => {
        const card = document.createElement('article'); card.className = 'nearby-card';
        const title = document.createElement('strong'); title.textContent = report.title;
        const note = document.createElement('p'); note.textContent = `${report.status_label} · ${report.distance_metres === null ? report.neighbourhood : `${report.distance_metres} ${messages.nearbyDistance}`} · ${new Date(report.created_at).toLocaleDateString()}`;
        const address = document.createElement('p'); address.textContent = report.location.address;
        const support = document.createElement('button'); support.type = 'button'; support.className = 'button button-secondary'; support.textContent = messages.nearbySupport;
        support.addEventListener('click', async () => {
          support.disabled = true; support.textContent = messages.nearbySaving;
          try {
            const result = await fetch(report.support_url, { method: 'POST', credentials: 'same-origin',
              headers: { 'Content-Type': 'application/json', 'X-CSRFToken': field('csrfmiddlewaretoken').value }, body: JSON.stringify({ supported: true }) });
            if (!result.ok) throw new Error('Support unavailable');
            await saveDraft(); location.assign(report.url);
          } catch { support.disabled = false; support.textContent = messages.nearbySupport; nearbyStatus.textContent = messages.nearbyFailed; }
        });
        const link = document.createElement('a'); link.href = report.url; link.className = 'text-link'; link.textContent = messages.nearbyView;
        link.addEventListener('click', async event => { event.preventDefault(); try { await saveDraft(); location.assign(report.url); } catch { nearbyStatus.textContent='Save the draft before leaving this page.'; } });
        card.append(title, note, address, support, link); nearbyResults.append(card);
      });
    } catch (error) { if (error.name !== 'AbortError') { lastNearbyQuery = null; nearbyStatus.textContent = messages.nearbyFailed; } }
  };
  const latitude = field('latitude'), longitude = field('longitude');
  const mapElement = document.getElementById('report-map');
  const locationStatus = document.getElementById('location-status');
  const syncMarker = () => {
    if (!map || !latitude.value.trim() || !longitude.value.trim()) return;
    const point = [Number(latitude.value), Number(longitude.value)];
    if (!Number.isFinite(point[0]) || !Number.isFinite(point[1]) || Math.abs(point[0]) > 90 || Math.abs(point[1]) > 180) return;
    if (marker) marker.setLatLng(point); else marker = L.marker(point).addTo(map);
    map.setView(point, field('location_accuracy').value === 'area' ? 13 : 16);
  };
  const addressInput = field('address'), accuracy = field('location_accuracy');
  const pinState = document.getElementById('pin-state');
  const choosePoint = (lat, lon, approximate = false, lookupAddress = false) => {
    if (assetBound) return;
    cancelReverse(); clearTimeout(searchTimer); controller?.abort(); sequence++; hideResults();
    latitude.value = Number(lat).toFixed(6); longitude.value = Number(lon).toFixed(6); accuracy.value = approximate ? 'area' : 'pin';
    completedSteps.delete(1); paintProgress();
    if (previewMarker && map) { map.removeLayer(previewMarker); previewMarker = null; }
    syncMarker(); saveDraft()?.catch(()=>{}); pinState.textContent = approximate ? 'Approximate location' : 'Location selected';
    locationStatus.textContent = approximate ? 'Approximate street or area location. Tap the map to place the pin at the issue.' : messages.pinAdded;
    if (lookupAddress) {
      // Coordinates remain an honest, useful address fallback, even offline.
      addressInput.value = `${messages.mapPin}: ${latitude.value}, ${longitude.value}`;
      saveDraft()?.catch(()=>{});
      if (navigator.onLine) reverseTimer = setTimeout(() => lookupPointAddress(latitude.value, longitude.value), 450);
      else locationStatus.textContent = messages.pinAddressOffline;
    }
  };
  const areaLocations = JSON.parse(document.getElementById('area-locations').textContent);
  field('neighbourhood').addEventListener('change', () => {
    const point = areaLocations[field('neighbourhood').value];
    if (point && !latitude.value) choosePoint(point[0], point[1], true);
  });
  if (typeof window.L !== 'undefined') {
    initialiseMap = () => {
      if (map) return;
      mapElement.hidden = false; document.getElementById('map-help').hidden = false;
      map = FixItMaps.create(mapElement);
      if (!assetBound) map.on('click', event => choosePoint(event.latlng.lat, event.latlng.lng, false, true));
      else document.getElementById('map-help').textContent = 'This pin is the registered asset location. Start a general report for another place.';
      latitude.addEventListener('change', () => { accuracy.value = 'pin'; syncMarker(); }); longitude.addEventListener('change', syncMarker); syncMarker();
      if (latitude.value && longitude.value) pinState.textContent = assetBound ? 'Registered asset location' : accuracy.value === 'area' ? 'Approximate location' : 'Location selected';
    };
    if (current === 1) initialiseMap();
  }
  const findAddress = document.getElementById('find-address'), addressResults = document.getElementById('address-results');
  let searchTimer, controller, sequence = 0, activeResult = -1;
  let reverseController, reverseTimer, reverseSequence = 0;
  const cancelReverse = () => { clearTimeout(reverseTimer); reverseController?.abort(); reverseSequence++; };
  const lookupPointAddress = async (lat, lon, retry = false) => {
    const requestID = ++reverseSequence, originalAddress = addressInput.value;
    reverseController = new AbortController();
    const timeout = setTimeout(() => reverseController.abort(), 8000);
    locationStatus.textContent = messages.findingPinAddress;
    try {
      const response = await fetch(`${form.dataset.locationReverse}?${new URLSearchParams({latitude:lat,longitude:lon})}`, {
        credentials:'same-origin',headers:{Accept:'application/json'},signal:reverseController.signal});
      const current = () => requestID === reverseSequence && latitude.value === lat && longitude.value === lon && addressInput.value === originalAddress;
      if (!current()) return;
      if (response.status === 429 && !retry) { reverseTimer = setTimeout(() => lookupPointAddress(lat,lon,true), 2000); return; }
      if (!response.ok) throw new Error('Reverse lookup unavailable');
      const body = await response.json(); if (!current()) return;
      if (body.result?.label) {
        addressInput.value = body.result.label;
        locationStatus.textContent = messages.pinAddressFound;
        document.getElementById('geocoding-attribution').hidden = false;
      } else locationStatus.textContent = messages.pinAddressMissing;
      saveDraft()?.catch(()=>{});
    } catch { if (requestID === reverseSequence) locationStatus.textContent = messages.pinAddressMissing; }
    finally { clearTimeout(timeout); }
  };
  const hideResults = () => { addressResults.hidden = true; addressInput.setAttribute('aria-expanded','false'); addressInput.removeAttribute('aria-activedescendant'); activeResult = -1; };
  const searchAddress = async (retry = false) => {
    if (assetBound) return;
    const query = addressInput.value.trim(); const requestID = ++sequence;
    controller?.abort(); hideResults();
    if (query.length < 4) { locationStatus.textContent = 'Type at least four characters for suggestions.'; return; }
    controller = new AbortController(); const timeout = setTimeout(() => controller.abort(), 9000);
    locationStatus.textContent = messages.searching;
    try {
      const response = await fetch(`${form.dataset.locationSearch}?${new URLSearchParams({q:query,neighbourhood:field('neighbourhood').value})}`, {credentials:'same-origin', headers:{Accept:'application/json'}, signal:controller.signal});
      if (requestID !== sequence || query !== addressInput.value.trim()) return;
      if (response.status === 429 && !retry) { locationStatus.textContent = 'Looking for your address…'; searchTimer = setTimeout(() => searchAddress(true), 2000); return; }
      if (!response.ok) throw new Error('Location search unavailable');
      const body = await response.json(); if (requestID !== sequence || query !== addressInput.value.trim()) return;
      addressResults.replaceChildren();
      body.results.forEach((result, index) => {
        const item = document.createElement('li'); item.setAttribute('role','presentation'); const button = document.createElement('button');
        button.type = 'button'; button.id = `address-result-${index}`; button.setAttribute('role','option'); button.setAttribute('aria-selected','false'); button.tabIndex = -1;
        const text = document.createElement('span'); text.textContent = result.label; const hint = document.createElement('small'); hint.textContent = result.approximate ? 'Approximate street / area · adjust the pin' : 'Select to confirm this location'; button.append(text,hint);
        button.addEventListener('click', () => { addressInput.value = result.label; choosePoint(result.latitude,result.longitude,Boolean(result.approximate)); hideResults(); addressInput.focus({preventScroll:true}); document.getElementById('geocoding-attribution').hidden = false; });
        item.append(button); addressResults.append(item);
      });
      addressResults.hidden = !body.results.length; addressInput.setAttribute('aria-expanded',String(Boolean(body.results.length)));
      findAddress.hidden = Boolean(body.results.length);
      locationStatus.textContent = body.results.length ? 'Choose a matching address to confirm the pin. The map previews the first match.' : messages.noAddresses;
      if (map && body.results.length) {
        const first = body.results[0], point = [first.latitude,first.longitude];
        if (previewMarker) previewMarker.setLatLng(point); else previewMarker = L.circleMarker(point,{radius:10,color:FixItMaps.colors.link,fillColor:FixItMaps.colors.accent,fillOpacity:.8,dashArray:'4 3'}).addTo(map);
        map.setView(point,16); pinState.textContent = 'Preview · select a result';
      }
    } catch (error) { if (requestID === sequence) { locationStatus.textContent = messages.searchFailed; findAddress.hidden = false; } }
    finally { clearTimeout(timeout); }
  };
  addressInput.addEventListener('input', () => {
    cancelReverse();
    clearTimeout(searchTimer); controller?.abort(); sequence++; hideResults();
    latitude.value = ''; longitude.value = ''; accuracy.value = 'pin';
    if (marker && map) { map.removeLayer(marker); marker = null; } if (previewMarker && map) { map.removeLayer(previewMarker); previewMarker = null; }
    pinState.textContent = 'Searching for a location';
    findAddress.hidden = true; locationStatus.textContent = addressInput.value.trim().length >= 4 ? 'Looking for matching addresses…' : 'Type at least four characters for suggestions.';
    searchTimer = setTimeout(searchAddress, 850);
  });
  findAddress.addEventListener('click', () => { clearTimeout(searchTimer); searchAddress(); });
  addressInput.addEventListener('keydown', event => {
    const options = [...addressResults.querySelectorAll('button')];
    if (event.key === 'Escape') { hideResults(); return; }
    if (event.key === 'Enter' && activeResult < 0) { event.preventDefault(); clearTimeout(searchTimer); searchAddress(); return; }
    if (addressResults.hidden || !options.length) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault(); activeResult = Math.max(0, Math.min(options.length - 1, activeResult + (event.key === 'ArrowDown' ? 1 : -1)));
      options.forEach((option,index) => { option.classList.toggle('is-active',index === activeResult); option.setAttribute('aria-selected',String(index === activeResult)); });
      addressInput.setAttribute('aria-activedescendant',options[activeResult].id); options[activeResult].scrollIntoView({block:'nearest',behavior:'instant'});
    } else if (event.key === 'Enter' && activeResult >= 0) { event.preventDefault(); options[activeResult].click(); }
  });
  document.addEventListener('pointerdown', event => { if (!addressResults.contains(event.target) && event.target !== addressInput) hideResults(); });
  if (assetBound) locationStatus.textContent = 'Using the location registered for this asset.';
  const locate = document.getElementById('use-location');
  if (!assetBound && 'geolocation' in navigator) {
    locate.hidden = false;
    locate.addEventListener('click', () => { locate.disabled = true; locationStatus.textContent = messages.locating;
      navigator.geolocation.getCurrentPosition(position => { choosePoint(position.coords.latitude, position.coords.longitude, false, true); locate.disabled = false; }, () => { locationStatus.textContent = messages.locationUnavailable; locate.disabled = false; }, { enableHighAccuracy:true, timeout:10000, maximumAge:60000 });
    });
  }
  window.addEventListener('pagehide', () => { clearTimeout(searchTimer); controller?.abort(); cancelReverse(); });
  document.addEventListener('theme:change',()=>previewMarker?.setStyle({color:FixItMaps.colors.link,fillColor:FixItMaps.colors.accent}));
  showStep(firstError >= 0 ? firstError : 0, false);
  window.FixItReport={refresh:()=>{refreshCategories(); syncMarker(); showStep(current,false);},review:()=>showStep(4,false)};
  document.dispatchEvent(new Event('wizard:ready'));
})();
