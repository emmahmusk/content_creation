(() => {
  const page = document.querySelector('.favorite-picks-page');
  if (!page) return;
  const query = page.querySelector('[data-query]');
  if (!query) return;
  const category = page.querySelector('[data-category]');
  const source = page.querySelector('[data-source]');
  const results = page.querySelector('[data-results]');
  const form = page.querySelector('[data-add-form]');
  let timer, controller;

  const search = async () => {
    const term = query.value.trim();
    results.replaceChildren();
    if (term.length < 2) return;
    controller?.abort();
    controller = new AbortController();
    results.textContent = 'Searching…';
    const params = new URLSearchParams({q: term, category: category.value, source: source.value});
    try {
      const response = await fetch(`${page.dataset.searchUrl}?${params}`, {signal: controller.signal, headers: {Accept: 'application/json'}});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Search is unavailable right now.');
      results.replaceChildren();
      if (!data.results?.length) { results.textContent = 'No matches yet. Try another name or source.'; return; }
      data.results.slice(0, 8).forEach(item => {
        if (!item.favorite_token) return;
        const button = document.createElement('button');
        button.type = 'button';
        const name = document.createElement('strong');
        name.textContent = item.name;
        const detail = document.createElement('small');
        detail.textContent = item.profession || source.options[source.selectedIndex].text;
        button.append(name, detail);
        button.addEventListener('click', () => { form.elements.token.value = item.favorite_token; form.submit(); });
        results.append(button);
      });
    } catch (error) {
      if (error.name !== 'AbortError') results.textContent = error.message;
    }
  };
  const queue = () => { clearTimeout(timer); timer = setTimeout(search, 260); };
  query.addEventListener('input', queue);
  source.addEventListener('change', search);
  category.addEventListener('change', () => {
    if (category.value === 'brand' && ['spotify', 'apple'].includes(source.value)) source.value = 'wikidata';
    [...source.options].forEach(option => { option.disabled = category.value === 'brand' && ['spotify', 'apple'].includes(option.value); });
    search();
  });
})();
