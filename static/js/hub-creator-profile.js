(() => {
  const section = document.querySelector('.creator-profile-social');
  if (!section) return;

  const list = section.querySelector('[data-social-list]');
  const addButton = section.querySelector('[data-add-social]');
  const totalInput = section.querySelector('[name="social-TOTAL_FORMS"]');
  const template = section.querySelector('#creator-social-empty-row');
  const maxProfiles = Number(section.dataset.maxProfiles) || 7;

  const activeCount = () => [...list.querySelectorAll('[data-social-row]')]
    .filter(row => !row.querySelector('input[name$="-DELETE"]')?.checked).length;

  const refresh = () => {
    list.querySelectorAll('[data-social-row]').forEach(row => {
      const removed = row.querySelector('input[name$="-DELETE"]')?.checked;
      row.classList.toggle('is-removed', Boolean(removed));
      const label = row.querySelector('.creator-profile-social-remove span');
      if (label) label.textContent = removed ? 'Undo' : 'Remove';
    });
    addButton.hidden = activeCount() >= maxProfiles;
  };

  list.addEventListener('change', event => {
    if (event.target.matches('input[name$="-DELETE"]')) refresh();
  });

  addButton.addEventListener('click', () => {
    if (activeCount() >= maxProfiles) return;
    const index = Number(totalInput.value);
    const fragment = template.content.cloneNode(true);
    const row = fragment.querySelector('[data-social-row]');
    row.querySelectorAll('[name], [id], label[for]').forEach(element => {
      for (const attribute of ['name', 'id', 'for']) {
        const value = element.getAttribute(attribute);
        if (value) element.setAttribute(attribute, value.replaceAll('__prefix__', String(index)));
      }
    });
    list.append(fragment);
    totalInput.value = String(index + 1);
    row.querySelector('select')?.focus();
    refresh();
  });

  refresh();
})();
