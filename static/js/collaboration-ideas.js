(()=>{
  const page=document.querySelector('.collaboration-ideas');
  if(!page)return;
  const endpoint=page.dataset.searchUrl;
  const kind=page.querySelector('#id_kind');
  const firstLabel=page.querySelector('label[for="id_first_name"]');
  const updateLabel=()=>{if(firstLabel)firstLabel.textContent=kind?.value==='brand'?'Brand or organization':'First artist or creator';};
  kind?.addEventListener('change',updateLabel);
  updateLabel();
  page.querySelectorAll('[data-collaboration-search]').forEach((field)=>{
    const input=field.querySelector('input[type="text"]');
    const identity=field.querySelector('input[type="hidden"]');
    const results=field.querySelector('.collaboration-results');
    if(!input||!identity||!results)return;
    let timer,controller;
    const show=(message)=>{results.replaceChildren();const p=document.createElement('p');p.textContent=message;results.append(p);results.hidden=false;};
    input.setAttribute('autocomplete','off');
    input.setAttribute('aria-autocomplete','list');
    input.setAttribute('aria-controls',results.id);
    input.addEventListener('input',()=>{
      identity.value='';clearTimeout(timer);controller?.abort();
      const q=input.value.trim();
      if(q.length<2){results.hidden=true;return;}
      show('Searching public records…');
      timer=setTimeout(async()=>{
        controller=new AbortController();
        try{
          const response=await fetch(`${endpoint}?q=${encodeURIComponent(q)}`,{signal:controller.signal,headers:{Accept:'application/json'}});
          const data=await response.json();
          if(input.value.trim()!==q)return;
          if(!response.ok){show(data.error||'Search is unavailable. You can still type the name.');return;}
          results.replaceChildren();
          if(!data.results?.length){show('No match found. You can still use the name you typed.');return;}
          data.results.forEach((match)=>{
            const button=document.createElement('button');button.type='button';
            const name=document.createElement('strong');name.textContent=match.name;
            const description=document.createElement('small');description.textContent=`${match.description||'Wikidata record'} · ${match.id}`;
            button.append(name,description);
            button.addEventListener('click',()=>{input.value=match.name;identity.value=match.id;results.hidden=true;input.focus();});
            results.append(button);
          });
          const manual=document.createElement('button');manual.type='button';manual.textContent='Use the name I typed';manual.addEventListener('click',()=>{identity.value='';results.hidden=true;input.focus();});results.append(manual);results.hidden=false;
        }catch(error){if(error.name!=='AbortError')show('Search is unavailable. You can still type the name.');}
      },300);
    });
    input.addEventListener('keydown',(event)=>{if(event.key==='Escape')results.hidden=true;});
    document.addEventListener('click',(event)=>{if(!field.contains(event.target))results.hidden=true;});
  });
})();
