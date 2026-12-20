(() => {
  const heading = document.querySelector('[data-movement-heading]');
  if (!heading) return;
  const primary = heading.querySelector('[data-movement-primary]');
  const secondary = heading.querySelector('[data-movement-secondary]');
  const lead = document.querySelector('[data-movement-lead]');
  const toggle = document.querySelector('[data-movement-toggle]');
  if (!primary || !secondary || !lead || !toggle) return;
  const captions = [
    ['Earn brand work.', 'Trust through delivery.', 'Clear goals. Agreed terms. Strong delivery gives every collaboration proof worth sharing.'],
    ['Back your favourite.', 'Make support count.', 'Fans bring the energy. Creators bring the work. Brands bring the goal. Kraftaa helps turn shared interest into a clear next step.'],
    ['Clear goals.', 'Proof in the work.', 'Agree on the goal, scope and fee before work begins. Deliver what you promised, and let the work earn its social proof.']
  ];
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  let index = 0, interval = null, transition = null, paused = false;
  function stop() {
    clearInterval(interval);
    clearTimeout(transition);
    heading.classList.remove('movement-changing');
  }
  function start() {
    stop();
    if (paused || reduced.matches || document.hidden) return;
    interval = setInterval(() => {
      heading.classList.add('movement-changing');
      transition = setTimeout(() => {
        index = (index + 1) % captions.length;
        const [first, second, description] = captions[index];
        primary.textContent = first;
        secondary.textContent = second;
        heading.setAttribute('aria-label', `${first} ${second}`);
        lead.textContent = description;
        heading.classList.remove('movement-changing');
      }, 260);
    }, 8000);
  }
  toggle.hidden = reduced.matches;
  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.textContent = paused ? 'Resume headlines' : 'Pause headlines';
    start();
  });
  document.addEventListener('visibilitychange', start);
  reduced.addEventListener?.('change', () => { toggle.hidden = reduced.matches; start(); });
  start();
})();
