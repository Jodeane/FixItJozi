"use strict";
(() => {
  const root = document.getElementById('voice-recorder'); if (!root) return;
  const button = document.getElementById('record-voice'), status = document.getElementById('record-status');
  const audio = document.getElementById('voice-preview'), input = document.getElementById('id_voice_note');
  const transcript = document.getElementById('id_voice_transcript'), interim = document.getElementById('transcript-interim');
  const timer = document.getElementById('record-timer');
  const transcribeButton = document.getElementById('transcribe-recording');
  let savedBlob;
  let transcriptionController, transcriptionRevision = 0;
  let recorder, stream, recognition, interval, deadline, started, url, finishing = false, edited = false;
  const discard = document.createElement('button'); discard.type = 'button'; discard.className = 'text-button'; discard.textContent = 'Discard recording'; discard.hidden = true; audio.after(discard);
  transcript.addEventListener('input', event => { if (event.isTrusted) edited = true; });
  discard.addEventListener('click', () => {
    transcriptionRevision++; transcriptionController?.abort(); transcribeButton.disabled = false; button.disabled = false; cancelTranscription.hidden = true;
    input.value = ''; savedBlob=null; if (url) URL.revokeObjectURL(url); url = null;
    const existing = input.form.dataset.existingAudio;
    if (existing) { audio.src = existing; audio.hidden = false; } else { audio.removeAttribute('src'); audio.hidden = true; }
    transcribeButton.hidden = !existing;
    discard.hidden = true; root.dataset.state = 'idle'; timer.textContent = '0:00'; button.textContent = 'Record a voice note'; status.textContent = 'Recording discarded. You can keep or edit the transcript.';
  });
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let liveFailed = !Recognition;
  const changed = () => transcript.dispatchEvent(new Event('input', {bubbles:true}));
  const cancelTranscription = document.createElement('button'); cancelTranscription.type = 'button'; cancelTranscription.className = 'text-button'; cancelTranscription.textContent = 'Cancel transcription'; cancelTranscription.hidden = true; transcribeButton.after(cancelTranscription);
  window.FixItRecorder = {
    snapshot:async()=>{
      const file=input.files[0];
      if (file) return {blob:file,name:file.name,type:file.type,saved:false};
      const existing=input.form.dataset.existingAudio;
      if (!existing) return null;
      if (!savedBlob) {
        const response=await fetch(existing,{credentials:'same-origin',signal:AbortSignal.timeout(15000)});
        if (!response.ok) throw new Error('The existing recording could not be saved offline.');
        savedBlob=await response.blob();
      }
      return {blob:savedBlob,name:'voice-note.webm',type:savedBlob.type,saved:true,originalUrl:existing};
    },
    restore:record=>{
      if (url) URL.revokeObjectURL(url);
      input.value='';
      if (!record?.blob) { savedBlob=null; input.form.dataset.existingAudio=''; audio.removeAttribute('src'); audio.hidden=true; return; }
      if (record.blob.size>10*1024*1024) throw new Error('The saved recording is too large.');
      savedBlob=record.blob; url=URL.createObjectURL(record.blob); audio.src=url; audio.hidden=false;
      if (!record.saved) { const transfer=new DataTransfer(); transfer.items.add(new File([record.blob],record.name,{type:record.type})); input.files=transfer.files; }
      else input.form.dataset.existingAudio=record.originalUrl;
      discard.hidden=false; transcribeButton.hidden=false; root.dataset.state='ready'; status.textContent='Recording restored from this device. Transcription requires a connection.';
    }
  };
  const transcribeRecording = async (explicit = false) => {
    if (!navigator.onLine) { status.textContent='Recording kept on this device. Reconnect to transcribe, or type the transcript.'; return; }
    const revision = ++transcriptionRevision;
    transcriptionController?.abort(); transcriptionController = new AbortController();
    const timeout = setTimeout(() => transcriptionController?.abort(), 120000);
    if (explicit) edited = false;
    root.dataset.state = 'transcribing'; button.disabled = true; transcribeButton.disabled = true; cancelTranscription.hidden = false;
    status.textContent = 'Transcribing your recording locally. This can take a little while…';
    try {
      let file = input.files[0];
      if (!file && audio.getAttribute('src')) { const response = await fetch(audio.src,{credentials:'same-origin',signal:transcriptionController.signal}); if (!response.ok) throw new Error('The saved recording could not be loaded.'); file = new File([await response.blob()],'voice-note.webm'); }
      if (!file) throw new Error('Record a voice note first.');
      const data = new FormData(); data.append('audio',file); data.append('language',document.documentElement.lang);
      const response = await fetch(transcribeButton.dataset.endpoint,{method:'POST',body:data,credentials:'same-origin',headers:{'X-CSRFToken':input.form.elements.csrfmiddlewaretoken.value},signal:transcriptionController.signal});
      const result = await response.json(); if (!response.ok) throw new Error(result.error?.message || 'Transcription is unavailable. You can type the transcript.');
      if (revision !== transcriptionRevision) return;
      if (!edited) { transcript.value = result.transcript; changed(); }
      interim.textContent = ''; status.textContent = edited ? 'Transcription finished. Your edited text has been kept.' : 'Transcript ready. Check the wording before sending.';
    } catch (error) { if (revision === transcriptionRevision) status.textContent = error.name === 'AbortError' ? 'Transcription stopped. Your recording is kept; you can type the transcript.' : error.message; }
    finally { clearTimeout(timeout); if (revision === transcriptionRevision) { root.dataset.state = 'ready'; button.disabled = false; transcribeButton.disabled = false; cancelTranscription.hidden = true; } }
  };
  transcribeButton.addEventListener('click', () => transcribeRecording(true));
  cancelTranscription.addEventListener('click', () => transcriptionController?.abort());
  if (audio.getAttribute('src')) transcribeButton.hidden = false;
  const stop = () => { if (recorder?.state === 'recording') { root.dataset.state = 'finishing'; button.disabled = true; recorder.stop(); recognition?.stop(); } };
  if (!window.MediaRecorder || !navigator.mediaDevices?.getUserMedia || !window.DataTransfer) {
    status.textContent = 'Recording is unavailable in this browser. Type your account of the issue in the transcript or description.'; return;
  }
  button.hidden = false;
  document.getElementById('transcription-support').textContent = Recognition ? 'Live transcription uses your browser’s speech service. If unavailable, the server transcribes the recording locally. Review the text before sending.' : 'After recording, the server transcribes your audio locally. You can also type or edit the transcript.';
  button.addEventListener('click', async () => {
    if (recorder?.state === 'recording') { stop(); return; }
    button.disabled = true;
    try {
      stream = await navigator.mediaDevices.getUserMedia({audio:true});
      const mime = ['audio/webm','audio/ogg','audio/mp4'].find(type => MediaRecorder.isTypeSupported(type));
      recorder = mime ? new MediaRecorder(stream, {mimeType:mime}) : new MediaRecorder(stream);
      const chunks = []; let bytes = 0; finishing = false; edited = false; liveFailed = !Recognition;
      recorder.addEventListener('dataavailable', event => { if (event.data.size) { chunks.push(event.data); bytes += event.data.size; if (bytes > 9 * 1024 * 1024) stop(); } });
      recorder.addEventListener('stop', () => {
        clearInterval(interval); clearTimeout(deadline); stream.getTracks().forEach(track => track.stop()); finishing = true;
        const type = recorder.mimeType || mime || 'audio/webm'; const extension = type.includes('ogg') ? 'ogg' : type.includes('mp4') ? 'm4a' : 'webm';
        const blob = new Blob(chunks, {type});
        if (blob.size && blob.size <= 10 * 1024 * 1024) {
          const transfer = new DataTransfer(); transfer.items.add(new File([blob], `voice-note.${extension}`, {type})); input.files = transfer.files;
          if (url) URL.revokeObjectURL(url); url = URL.createObjectURL(blob); audio.src = url; audio.hidden = false;
          status.textContent = 'Recording ready. Listen back and check the transcript before sending.'; discard.hidden = false; transcribeButton.hidden = false;
        } else status.textContent = 'The recording could not be saved. Try a shorter recording.';
        button.disabled = false; button.textContent = 'Record again'; root.dataset.state = 'ready'; changed();
        if (input.files.length && !edited && (liveFailed || !transcript.value.trim())) transcribeRecording();
      });
      if (Recognition) {
        recognition = new Recognition(); recognition.lang = `${document.documentElement.lang === 'en' ? 'en' : document.documentElement.lang}-ZA`; recognition.continuous = true; recognition.interimResults = true;
        let finalText = ''; let recognitionFailed = false;
        recognition.onresult = event => {
          if (finishing && edited) return;
          let pending = '';
          for (let index = event.resultIndex; index < event.results.length; index++) {
            if (event.results[index].isFinal) finalText += event.results[index][0].transcript + ' ';
            else pending += event.results[index][0].transcript;
          }
          transcript.value = finalText.trim().slice(0, 5000); interim.textContent = pending; changed();
        };
        recognition.onerror = event => { recognitionFailed = true; liveFailed = true; interim.textContent = 'Live transcription is unavailable. The server can transcribe the recording after you stop.'; };
        recognition.onend = () => { if (!finishing && recorder?.state === 'recording' && !recognitionFailed) { try { recognition.start(); } catch {} } else if (!recognitionFailed) interim.textContent = ''; };
        try { recognition.start(); transcript.value = ''; } catch { interim.textContent = 'Automatic transcription could not start. You can type a transcript.'; }
      }
      recorder.start(250); root.dataset.state = 'recording'; started = Date.now(); timer.textContent = '0:00';
      interval = setInterval(() => { const seconds = Math.floor((Date.now() - started) / 1000); timer.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2,'0')}`; }, 250);
      deadline = setTimeout(stop, 120000); button.textContent = 'Stop recording'; button.disabled = false; status.textContent = 'Recording. Tap Stop when you have finished.';
    } catch {
      stream?.getTracks().forEach(track => track.stop()); recognition?.abort(); button.disabled = false; root.dataset.state = 'idle';
      status.textContent = 'Microphone access is unavailable. Allow microphone access, or type your transcript.';
    }
  });
  window.addEventListener('pagehide', () => { transcriptionRevision++; transcriptionController?.abort(); clearInterval(interval); clearTimeout(deadline); stream?.getTracks().forEach(track => track.stop()); recognition?.abort(); if (url) URL.revokeObjectURL(url); });
  window.addEventListener('offline',()=>{ if (root.dataset.state==='transcribing') transcriptionController?.abort(); });
})();
