"use strict";
(() => {
  const root = document.querySelector('[data-code-slots]'); if (!root) return;
  const input = root.querySelector('input'); const form = input.form;
  const slots = [...root.querySelectorAll('[data-slot]')]; const status = document.getElementById('otp-entry-status');
  const words = document.getElementById('control-messages').dataset;
  const expiry = document.querySelector('[data-code-expiry]');
  if (expiry) {
    const expiresAt = Date.parse(expiry.dataset.codeExpiry);
    const tick = () => {
      const seconds = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
      if (!Number.isFinite(seconds)) return;
      if (seconds) expiry.querySelector('[data-code-time]').textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
      else { expiry.textContent = expiry.dataset.expired; expiry.setAttribute('role', 'status'); clearInterval(timer); }
    };
    const timer = setInterval(tick, 1000); tick();
    window.addEventListener('pageshow', tick);
    document.addEventListener('visibilitychange', tick);
  }
  root.classList.add('code-slots-enhanced'); input.setAttribute('aria-describedby', 'otp-entry-status');
  if (root.dataset.error === 'true') { root.classList.add('code-slots-error'); input.setAttribute('aria-invalid', 'true'); }
  let previous = input.value;
  const paint = () => {
    const active = Math.min(input.selectionStart ?? input.value.length, 5);
    slots.forEach((slot, index) => {
      const digit = input.value[index] || '';
      slot.querySelector('.code-slot-digit').textContent = digit;
      slot.classList.toggle('is-filled', Boolean(digit)); slot.classList.toggle('is-active', index === active && document.activeElement === input);
      if (digit && previous[index] !== digit) { slot.classList.remove('digit-arrived'); void slot.offsetWidth; slot.classList.add('digit-arrived'); }
    });
    status.textContent = input.value.length === 6 ? words.otpComplete : words.otpProgress.replace('%(count)s', String(input.value.length));
    previous = input.value;
  };
  input.addEventListener('input', () => {
    const cursor = input.selectionStart;
    input.value = input.value.replace(/\D/g, '').slice(0, 6);
    if (cursor !== null) input.setSelectionRange(Math.min(cursor, input.value.length), Math.min(cursor, input.value.length));
    input.setCustomValidity(''); input.removeAttribute('aria-invalid'); root.classList.remove('code-slots-error'); paint();
  });
  input.addEventListener('paste', event => {
    event.preventDefault(); const digits = event.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!digits) return; input.value = digits; input.setSelectionRange(digits.length, digits.length); input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  root.addEventListener('pointerdown', event => {
    event.preventDefault(); input.focus(); const rect = root.querySelector('.code-slots-row').getBoundingClientRect();
    const index = Math.max(0, Math.min(Math.floor((event.clientX - rect.left) / (rect.width / 6)), input.value.length, 5));
    input.setSelectionRange(index, Math.min(index + 1, input.value.length)); paint();
  });
  ['focus', 'blur', 'click', 'keyup', 'select'].forEach(event => input.addEventListener(event, paint));
  input.addEventListener('invalid', () => { root.classList.add('code-slots-error'); input.setAttribute('aria-invalid', 'true'); status.textContent = words.otpIncomplete; });
  form.addEventListener('submit', () => { root.classList.add('code-slots-checking'); root.setAttribute('aria-busy', 'true'); input.readOnly = true; status.textContent = words.otpChecking; });
  window.addEventListener('pageshow', () => { input.readOnly = false; root.classList.remove('code-slots-checking'); root.removeAttribute('aria-busy'); paint(); });
  paint();
})();
