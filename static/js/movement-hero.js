(() => {
  const heading = document.querySelector('[data-movement-heading]');
  if (!heading) return;
  const primary = heading.querySelector('[data-movement-primary]');
  const secondary = heading.querySelector('[data-movement-secondary]');
  const lead = document.querySelector('[data-movement-lead]');
  const toggle = document.querySelector('[data-movement-toggle]');
  if (!primary || !secondary || !lead || !toggle) return;
  const captions = [
    ['Find your people.', 'Make something happen.', 'Pitch a pairing, back fan ideas, find talent, or turn long videos into clips.'],
    ['See a matchup?', 'Put it to the room.', 'Suggest an artist collaboration, debate, show guest or celebrity fight. Fans can vote on the idea.'],
    ['Back your favourite.', 'Make support visible.', 'Pick an artist in the Fan Room and see which public pitches other fans are backing.'],
    ['Know a brand?', 'Bring it to an artist.', 'Fan Scouts can introduce a brand opportunity to the artist they support.'],
    ['Bring the brief.', 'Find the right fit.', 'Brands and creators can agree on deliverables, fees and usage rights before work begins.'],
    ['Find the moment.', 'Make it a clip.', 'AI suggests highlights from long recordings; you choose the short vertical clips to make.']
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
