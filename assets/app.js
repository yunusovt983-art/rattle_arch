(() => {
  const progress = document.createElement('div');
  progress.className = 'toc-top';
  progress.setAttribute('aria-hidden', 'true');
  document.body.appendChild(progress);
  const onScroll = () => {
    const d = document.documentElement;
    const max = d.scrollHeight - innerHeight;
    progress.style.width = (max > 0 ? Math.min(100, Math.max(0, scrollY / max * 100)) : 0) + '%';
  };
  addEventListener('scroll', onScroll, {passive: true});
  addEventListener('resize', onScroll);
  onScroll();

  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const reveals = [...document.querySelectorAll('.reveal')];
  if (reduce || !('IntersectionObserver' in window)) reveals.forEach(el => el.classList.add('is-in'));
  else {
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
    }), {rootMargin: '0px 0px -8% 0px', threshold: .05});
    reveals.forEach(el => io.observe(el));
    // First paint: reveal anything already in the viewport (headless/print-safe).
    reveals.forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.top < innerHeight && r.bottom > 0) el.classList.add('is-in');
    });
  }

  // Close the mobile menu after navigation.
  document.querySelectorAll('.topbar-mobile a').forEach(a => a.addEventListener('click', () => {
    const d = a.closest('details'); if (d) d.open = false;
  }));

  // All external links open in a new tab.
  document.querySelectorAll('a[href^="http"]').forEach(a => {
    if (!a.dataset.local) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
  });
})();
