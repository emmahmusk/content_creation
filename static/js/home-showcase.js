(() => {
  const showcase = document.querySelector('[data-home-showcase]');
  if (!showcase) return;

  const slides = [...showcase.querySelectorAll('[data-showcase-slide]')];
  const dots = [...showcase.querySelectorAll('[data-showcase-dot]')];
  const kicker = showcase.querySelector('.home-showcase-kicker');
  const toggle = showcase.querySelector('[data-showcase-toggle]');
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let active = 0;
  let paused = prefersReducedMotion.matches;
  let inView = false;
  let timer;

  function show(index) {
    active = (index + slides.length) % slides.length;
    slides.forEach((slide, i) => { slide.hidden = i !== active; });
    const currentPoster = slides[active].querySelector('img[loading="lazy"]');
    if (currentPoster) currentPoster.loading = 'eager';
    const nextPoster = slides[(active + 1) % slides.length].querySelector('img[loading="lazy"]');
    if (nextPoster) nextPoster.loading = 'eager';
    dots.forEach((dot, i) => {
      dot.classList.toggle('is-active', i === active);
      if (i === active) dot.setAttribute('aria-current', 'true');
      else dot.removeAttribute('aria-current');
    });
    kicker.innerHTML = `THE KRAFTAA STAGE <span>·</span> ${String(active + 1).padStart(2, '0')} / ${String(slides.length).padStart(2, '0')}`;
  }

  function schedule() {
    window.clearInterval(timer);
    if (!paused && inView && !document.hidden && !showcase.matches(':hover') && !showcase.matches(':focus-within')) {
      timer = window.setInterval(() => show(active + 1), 5000);
    }
  }

  dots.forEach((dot, index) => dot.addEventListener('click', () => { show(index); schedule(); }));
  showcase.querySelector('[data-showcase-ad-preview]')?.addEventListener('click', () => { show(slides.length - 1); schedule(); });
  showcase.querySelector('[data-showcase-prev]').addEventListener('click', () => { show(active - 1); schedule(); });
  showcase.querySelector('[data-showcase-next]').addEventListener('click', () => { show(active + 1); schedule(); });
  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.textContent = paused ? 'Play' : 'Pause';
    toggle.setAttribute('aria-label', paused ? 'Play slides' : 'Pause slides');
    schedule();
  });
  showcase.addEventListener('mouseenter', schedule);
  showcase.addEventListener('mouseleave', schedule);
  showcase.addEventListener('focusin', schedule);
  showcase.addEventListener('focusout', () => window.requestAnimationFrame(schedule));
  document.addEventListener('visibilitychange', schedule);
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(entries => {
      inView = entries[0].isIntersecting;
      schedule();
    }, { threshold: 0.35 }).observe(showcase);
  } else inView = true;
  prefersReducedMotion.addEventListener('change', event => {
    paused = event.matches;
    toggle.textContent = paused ? 'Play' : 'Pause';
    toggle.setAttribute('aria-label', paused ? 'Play slides' : 'Pause slides');
    schedule();
  });

  show(0);
  const warmPosters = () => slides.forEach(slide => {
    const poster = slide.querySelector('img[loading="lazy"]');
    if (poster) poster.loading = 'eager';
  });
  if ('requestIdleCallback' in window) window.requestIdleCallback(warmPosters, { timeout: 3000 });
  else window.setTimeout(warmPosters, 1800);
  toggle.textContent = paused ? 'Play' : 'Pause';
  toggle.setAttribute('aria-label', paused ? 'Play slides' : 'Pause slides');
  schedule();
})();
