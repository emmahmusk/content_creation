(() => {
  const root = document.querySelector('.compact-nav');
  if (!root) return;
  const menus = [...root.querySelectorAll('[data-nav-dropdown]')];
  const closeMenus = except => menus.forEach(menu => { if (menu !== except) menu.open = false; });
  menus.forEach(menu => menu.addEventListener('toggle', () => {
    if (!menu.open) return;
    closeMenus(menu);
    root.querySelector('.theme-control')?.classList.remove('is-open');
    root.querySelector('.theme-trigger')?.setAttribute('aria-expanded', 'false');
  }));
  root.querySelector('.theme-trigger')?.addEventListener('click', () => closeMenus());
  document.addEventListener('click', event => { if (!root.contains(event.target)) closeMenus(); });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    const open = menus.find(menu => menu.open);
    if (open) { closeMenus(); open.querySelector('summary')?.focus(); return; }
    if (document.body.classList.contains('nav-open')) {
      document.body.classList.remove('nav-open');
      const toggle = root.querySelector('.nav-toggle');
      toggle?.setAttribute('aria-expanded', 'false'); toggle?.setAttribute('aria-label', 'Open menu'); toggle?.focus();
    }
  });
  const resetMobile = () => {
    document.body.classList.remove('nav-open');
    root.querySelector('.nav-toggle')?.setAttribute('aria-expanded', 'false');
    root.querySelector('.nav-toggle')?.setAttribute('aria-label', 'Open menu');
  };
  root.querySelectorAll('a').forEach(link => link.addEventListener('click', () => { closeMenus(); resetMobile(); }));
  window.matchMedia('(min-width: 901px)').addEventListener('change', event => { if (event.matches) { resetMobile(); closeMenus(); } });
  window.addEventListener('pageshow', () => closeMenus());
})();
