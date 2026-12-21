(() => {
  const heading = document.querySelector('[data-movement-heading]');
  if (!heading) return;
  const primary = heading.querySelector('[data-movement-primary]');
  const secondary = heading.querySelector('[data-movement-secondary]');
  const lead = document.querySelector('[data-movement-lead]');
  const toggle = document.querySelector('[data-movement-toggle]');
  if (!primary || !secondary || !lead || !toggle) return;
  const captions = [
    ['Find your people.', 'Make something happen.', 'Search for talent, suggest a collaboration, and see which ideas fans are backing.'],
    ['See the pairing?', 'Share it with the room.', 'Suggest a collaboration between artists, creators or brands. Fans can vote each idea up or down.'],
    ['Back your favourite.', 'Make support count.', 'Pick an artist in the Fan Room, see who else is behind them, and make your support visible.'],
    ['Bring the brief.', 'Find the right fit.', 'Brands can share what they need. Creators can agree on the work, fee and timeline before it begins.'],
    ['Capture a moment.', 'Pass it on.', 'Turn your videos into short clips worth sharing and give a great moment another life.']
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
