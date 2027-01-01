(() => {
  const greeting = document.querySelector('[data-new-year-greeting]');
  if (!greeting) return;

  const fireworks = greeting.querySelector('[data-new-year-fireworks]');
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let festiveMotionEnabled = true;
  try { festiveMotionEnabled = localStorage.getItem('kraftaa-festive-motion') !== 'off'; } catch { /* Storage may be unavailable. */ }
  if (!festiveMotionEnabled) greeting.classList.add('is-still');

  if (!reduceMotion && festiveMotionEnabled) {
    const mobile = matchMedia('(max-width: 600px)').matches;
    const bursts = mobile ? [
      [50, 12, 0, '#74e4d6'], [50, 88, 850, '#ffc885'],
      [25, 11, 1800, '#fff0c7'], [75, 89, 2800, '#8ff0e1'],
      [50, 12, 4000, '#ffb98a'],
    ] : [
      [17, 24, 0, '#74e4d6'], [83, 23, 580, '#ffc885'],
      [78, 71, 1480, '#8ff0e1'], [21, 75, 2370, '#ffb98a'],
      [72, 18, 3310, '#fff0c7'], [27, 29, 4350, '#74e4d6'],
    ];
    const sparks = document.createDocumentFragment();
    for (const [x, y, delay, color] of bursts) {
      const flash = document.createElement('span');
      flash.className = 'kf-new-year-flash';
      flash.style.setProperty('--x', `${x}%`);
      flash.style.setProperty('--y', `${y}%`);
      flash.style.setProperty('--delay', `${delay}ms`);
      flash.style.setProperty('--spark-color', color);
      sparks.append(flash);
      const count = mobile ? 10 : 14;
      for (let i = 0; i < count; i++) {
        const spark = document.createElement('span');
        const angle = (Math.PI * 2 * i / count) + (delay % 13) / 18;
        const radius = (mobile ? 55 : 105) + (i % 3) * (mobile ? 12 : 23);
        spark.className = 'kf-new-year-spark';
        spark.style.setProperty('--x', `${x}%`);
        spark.style.setProperty('--y', `${y}%`);
        spark.style.setProperty('--dx', `${Math.round(Math.cos(angle) * radius)}px`);
        spark.style.setProperty('--dy', `${Math.round(Math.sin(angle) * radius)}px`);
        spark.style.setProperty('--rotation', `${Math.round(angle * 180 / Math.PI) - 90}deg`);
        spark.style.setProperty('--delay', `${delay + (i % 3) * 25}ms`);
        spark.style.setProperty('--size', i % 4 === 0 ? '7px' : '4px');
        spark.style.setProperty('--spark-color', color);
        sparks.append(spark);
      }
    }
    fireworks.append(sparks);
  }

  let remaining = 7600;
  let started = Date.now();
  let timer;
  let closing = false;
  const dismiss = () => {
    if (closing) return;
    closing = true;
    clearTimeout(timer);
    document.removeEventListener('visibilitychange', onVisibilityChange);
    document.removeEventListener('keydown', onKeyDown);
    greeting.classList.add('is-closing');
    if (reduceMotion) greeting.remove();
    else setTimeout(() => greeting.remove(), 300);
  };
  const onKeyDown = event => { if (event.key === 'Escape') dismiss(); };
  const onVisibilityChange = () => {
    greeting.toggleAttribute('data-paused', document.hidden);
    clearTimeout(timer);
    if (document.hidden) remaining -= Date.now() - started;
    else {
      started = Date.now();
      timer = setTimeout(dismiss, Math.max(0, remaining));
    }
  };
  greeting.querySelectorAll('[data-new-year-close]').forEach(button => button.addEventListener('click', dismiss));
  document.addEventListener('visibilitychange', onVisibilityChange);
  document.addEventListener('keydown', onKeyDown);
  onVisibilityChange();
})();
