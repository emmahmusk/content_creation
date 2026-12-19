(() => {
  const gallery = document.querySelector('[data-founder-slideshow]');
  if (!gallery) return;
  const slides = [...gallery.querySelectorAll('.founder-slide')];
  const selectors = [...gallery.querySelectorAll('[data-slide]')];
  const toggle = gallery.querySelector('.founder-slide-toggle');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const duration = 3000;
  let active = 0, timer, progress, paused = motion.matches, visible = true;
  const controls = gallery.querySelector('.founder-slide-controls');
  const available = slide => slide.complete && slide.naturalWidth > 0;

  function show(index) {
    if (!available(slides[index])) return;
    active = index;
    slides.forEach((slide, i) => {
      slide.classList.toggle('is-active', i === index);
      slide.setAttribute('aria-hidden', String(i !== index));
      selectors[i].setAttribute('aria-pressed', String(i === index));
    });
  }
  function startProgress() {
    if (motion.matches) return;
    progress = selectors[active].querySelector('span').animate?.(
      [{transform: 'scaleX(0)'}, {transform: 'scaleX(1)'}], duration
    );
  }
  function schedule() {
    clearInterval(timer);
    progress?.cancel();
    if (paused || document.hidden || !visible || controls.hidden) return;
    startProgress();
    timer = setInterval(() => {
      for (let step = 1; step < slides.length; step++) {
        const next = (active + step) % slides.length;
        if (available(slides[next])) {
          show(next);
          startProgress();
          break;
        }
      }
    }, duration);
  }
  function updateToggle() {
    const label = paused ? 'Play photo slideshow' : 'Pause photo slideshow';
    toggle.setAttribute('aria-label', label);
    toggle.title = label;
    toggle.classList.toggle('is-paused', paused);
    schedule();
  }
  selectors.forEach((button, index) => button.addEventListener('click', () => { show(index); schedule(); }));
  toggle.addEventListener('click', () => { paused = !paused; updateToggle(); });
  document.addEventListener('visibilitychange', schedule);
  motion.addEventListener('change', () => {
    if (motion.matches) { paused = true; updateToggle(); }
  });
  new IntersectionObserver(([entry]) => {
    visible = entry.intersectionRatio >= .15;
    schedule();
  }, {threshold: .15}).observe(gallery);
  const header = document.querySelector('.site-header');
  if (header) new ResizeObserver(() => {
    document.querySelector('.founder-page').style.setProperty('--founder-header-height', `${header.getBoundingClientRect().height}px`);
  }).observe(header);
  function refreshGallery() {
    const firstReady = slides.findIndex(available);
    if (!available(slides[active]) && firstReady !== -1) show(firstReady);
    selectors.forEach((button, index) => { button.disabled = !available(slides[index]); });
    controls.hidden = slides.filter(available).length < 2;
    gallery.classList.toggle('is-unavailable', firstReady === -1 && slides.every(slide => slide.complete));
    updateToggle();
  }
  slides.forEach(slide => {
    slide.addEventListener('load', refreshGallery);
    slide.addEventListener('error', refreshGallery);
  });
  refreshGallery();
})();
