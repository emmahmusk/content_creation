(() => {
  const artwork = document.querySelector('.founder-illustration');
  if (!artwork || !('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  // Wait for the lazy-loaded print before tracing its path, even on a slow connection.
  const image = artwork.querySelector('img');
  const observer = new IntersectionObserver(([entry]) => {
    if (entry.intersectionRatio < 0.4) return;
    artwork.classList.add('is-lit');
    observer.disconnect();
  }, {threshold: 0.4});

  if (image.complete && image.naturalWidth) observer.observe(artwork);
  else image.addEventListener('load', () => observer.observe(artwork), {once: true});
})();
