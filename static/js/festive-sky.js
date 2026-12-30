(() => {
  const sky = document.querySelector('[data-festive-sky]');
  if (!sky || getComputedStyle(sky).display === 'none') return;
  const toggle = document.querySelector('[data-festive-toggle]');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const compact = matchMedia('(max-width: 720px)');
  const key = 'kraftaa-festive-motion';
  let enabled = true;
  try { enabled = localStorage.getItem(key) !== 'off'; } catch { /* Session only. */ }

  // Reuse a fixed set of particles. Negative delays start each at a different height.
  function render() {
    sky.replaceChildren();
    if (toggle) {
      toggle.hidden = reduced.matches;
      toggle.setAttribute('aria-checked', String(enabled));
    }
    if (reduced.matches || !enabled) return;
    const count = compact.matches ? 15 : 36;
    const particles = document.createDocumentFragment();
    for (let i = 0; i < count; i++) {
      const flake = document.createElement('span');
      const crystal = i % 5 === 0;
      const duration = 11 + Math.random() * 11;
      flake.className = crystal ? 'festive-crystal' : 'festive-flake';
      flake.style.setProperty('--size', (crystal ? 12 + Math.random() * 6 : 2 + Math.random() * 3) + 'px');
      flake.style.setProperty('--x', (i + Math.random()) * 100 / count + '%');
      flake.style.setProperty('--duration', duration + 's');
      flake.style.setProperty('--delay', -Math.random() * duration + 's');
      flake.style.setProperty('--wind', (Math.random() - .5) * 90 + 'px');
      flake.style.setProperty('--strength', .22 + Math.random() * .25);
      particles.append(flake);
    }
    for (const [color, x, delay, wind] of [['teal', '1%', '-3s', '10px'], ['coral', '97%', '14s', '-12px']]) {
      const balloon = document.createElement('span');
      balloon.className = 'festive-balloon festive-balloon--' + color;
      balloon.style.setProperty('--x', x);
      balloon.style.setProperty('--delay', delay);
      balloon.style.setProperty('--wind', wind);
      particles.append(balloon);
    }
    sky.append(particles);
  }

  toggle?.addEventListener('click', () => {
    enabled = !enabled;
    try { localStorage.setItem(key, enabled ? 'on' : 'off'); } catch { /* Session only. */ }
    render();
  });
  document.addEventListener('visibilitychange', () => sky.toggleAttribute('data-paused', document.hidden));
  reduced.addEventListener('change', render);
  compact.addEventListener('change', render);
  render();
})();
