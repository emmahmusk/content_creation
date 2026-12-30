/* Sharing is optional; a selectable link remains available without clipboard access. */
(() => {
  document.querySelectorAll('[data-community-share]').forEach(root => {
    const button = root.querySelector('[data-community-share-button]');
    const input = root.querySelector('[data-community-share-link]');
    const status = root.querySelector('[data-community-share-status]');
    if (!button || !input || !status) return;
    button.hidden = false;
    button.addEventListener('click', async () => {
      try {
        if (navigator.share) {
          await navigator.share({title: 'Kraftaa', text: root.dataset.message || 'Back your favourites and share what you want to see next.', url: input.value});
          status.textContent = 'Sharing window closed.';
        } else if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(input.value);
          status.textContent = 'Link copied. Bring your people into the room.';
        } else {
          input.hidden = false; input.focus(); input.select();
          status.textContent = 'Copy this link and share it with your people.';
        }
      } catch (error) {
        if (error.name === 'AbortError') return;
        input.hidden = false; input.focus(); input.select();
        status.textContent = 'You can copy the link here to share it.';
      }
    });
  });
})();

// Rotate complete two-line headlines together.
(() => {
  const root = document.querySelector('[data-hero-rotation]');
  const button = document.querySelector('[data-hero-motion]');
  if (!root || !button) return;
  const firstLine = document.querySelector('[data-hero-first]');
  const firstLines = firstLine ? [...firstLine.children] : [];
  const screenreaderLine = document.querySelector('[data-hero-screenreader]');
  const phrases = [...root.children];
  const pidginIndex = phrases.length - 1;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let current = 0;
  let paused = false;
  let timer;
  function schedule() {
    clearTimeout(timer);
    if (paused || reduced.matches || document.hidden) return;
    timer = setTimeout(() => {
      phrases[current].classList.remove('is-current');
      current = (current + 1) % phrases.length;
      phrases[current].classList.add('is-current');
      firstLines.forEach((line, i) => line.classList.toggle('is-current', i === Number(current === pidginIndex)));
      if (screenreaderLine) screenreaderLine.textContent = `${firstLines[Number(current === pidginIndex)]?.textContent || ''} ${phrases[current].textContent}`;
      schedule();
    }, 4600);
  }
  function update() {
    button.hidden = reduced.matches;
    button.setAttribute('aria-pressed', String(paused));
    button.innerHTML = paused ? '<span aria-hidden="true">▷</span> Play headline' : '<span aria-hidden="true">Ⅱ</span> Pause headline';
    if (reduced.matches) {
      phrases.forEach((phrase, i) => phrase.classList.toggle('is-current', i === 0));
      current = 0;
      firstLines.forEach((line, i) => line.classList.toggle('is-current', i === 0));
      if (screenreaderLine) screenreaderLine.textContent = `${firstLines[0]?.textContent || ''} ${phrases[0].textContent}`;
    }
    schedule();
  }
  button.addEventListener('click', () => { paused = !paused; update(); });
  document.addEventListener('visibilitychange', schedule);
  reduced.addEventListener('change', update);
  update();
})();
