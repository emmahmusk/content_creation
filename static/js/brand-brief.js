(() => {
  document.querySelectorAll('.hub-audience-picker').forEach(picker => {
    const summary = picker.querySelector('summary');
    const label = summary.textContent;
    const update = () => {
      const count = picker.querySelectorAll('input:checked').length;
      summary.textContent = count ? `${label} · ${count} selected` : label;
    };
    picker.addEventListener('change', update);
    update();
  });
  const amount = document.getElementById('id_budget_amount');
  amount?.addEventListener('input', () => {
    const digits = amount.value.replace(/\D/g, '').slice(0, 12);
    amount.value = digits ? Number(digits).toLocaleString('en-US') : '';
  });

  const picker = document.querySelector('.hub-talent-search');
  if (!picker) return;
  const input = picker.querySelector('input');
  const results = picker.querySelector('.hub-talent-results');
  const id = document.getElementById('id_requested_talent_id');
  let timer, controller;
  input.addEventListener('input', () => {
    id.value = '';
    clearTimeout(timer);
    controller?.abort();
    results.replaceChildren();
    results.hidden = true;
    const query = input.value.trim();
    if (query.length < 2) return;
    timer = setTimeout(async () => {
      controller = new AbortController();
      try {
        const url = new URL(picker.dataset.searchUrl, location.origin);
        url.searchParams.set('q', query);
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) throw new Error('Search unavailable');
        const data = await response.json();
        if (input.value.trim() !== query) return;
        for (const person of data.results || []) {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'hub-talent-result';
          button.setAttribute('role', 'option');
          const portrait = document.createElement('span');
          portrait.className = 'hub-talent-portrait';
          if (person.image_url) {
            const image = document.createElement('img');
            image.src = person.image_url;
            image.alt = '';
            image.loading = 'lazy';
            portrait.append(image);
          } else portrait.textContent = person.name.slice(0, 1);
          const copy = document.createElement('span');
          const name = document.createElement('strong');
          name.textContent = person.name;
          const description = document.createElement('small');
          description.textContent = person.description || 'Wikidata profile';
          copy.append(name, description);
          button.append(portrait, copy);
          button.addEventListener('click', () => {
            input.value = person.name;
            id.value = person.id;
            results.hidden = true;
            input.focus();
          });
          results.append(button);
        }
        results.hidden = !results.childElementCount;
      } catch (error) {
        if (error.name !== 'AbortError') results.hidden = true;
      }
    }, 260);
  });
  document.addEventListener('click', event => {
    if (!picker.contains(event.target)) results.hidden = true;
  });
})();
