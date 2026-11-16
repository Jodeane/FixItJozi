"use strict";
(() => {
  const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
  const visuals = [...document.querySelectorAll('.civic-visual')];
  const visible = new Set();
  const play = element => {
    if (preference.matches || document.hidden) return;
    element.classList.add('is-animating');
  };
  const apply = () => {
    document.documentElement.classList.toggle('motion-paused', preference.matches);
    visuals.forEach(element => element.classList.remove('is-animating'));
    if (!preference.matches) visible.forEach(play);
  };
  apply();
  preference.addEventListener('change', apply);
  document.addEventListener('visibilitychange', apply);
  if ('IntersectionObserver' in window) {
    const motionObserver = new IntersectionObserver(entries => entries.forEach(entry => {
      if (entry.isIntersecting) { visible.add(entry.target); play(entry.target); }
      else { visible.delete(entry.target); entry.target.classList.remove('is-animating'); }
    }), { threshold: 0.25 });
    visuals.forEach(element => motionObserver.observe(element));
  } else {
    visuals.forEach(element => { visible.add(element); play(element); });
  }
  visuals.forEach(element => {
    element.addEventListener('pointerenter', () => { if (visible.has(element)) play(element); });
    const card = element.closest('.process-card,.how-detail-row,.local-callout,.midrand-hero');
    card?.addEventListener('focusin', () => { if (visible.has(element)) play(element); });
  });
  if ('IntersectionObserver' in window && !preference.matches) {
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (entry.isIntersecting) { entry.target.classList.add('revealed'); observer.unobserve(entry.target); }
    }), { threshold: 0.08 });
    document.querySelectorAll('.process-card,.marketing-section-heading,.pulse-intro,.personal-overview,.activity-item').forEach((element, index) => {
      element.classList.add('reveal-item'); element.style.setProperty('--reveal-delay', `${index % 3 * 70}ms`); observer.observe(element);
    });
  }
})();
