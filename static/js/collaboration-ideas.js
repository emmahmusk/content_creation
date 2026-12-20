(()=>{
  const page=document.querySelector('.collaboration-ideas');
  if(!page)return;
  const endpoint=page.dataset.searchUrl;
  const kind=page.querySelector('#id_kind');
  const firstLabel=page.querySelector('label[for="id_first_name"]');
  const secondLabel=page.querySelector('label[for="id_second_name"]');
  const vision=page.querySelector('[data-pairing-vision]');
  const visionCaption=vision?.querySelector('[data-vision-caption]');
  const names=[...page.querySelectorAll('[data-vision-person]')];
  const pairCopy={
    artists:{roles:['ARTIST','ARTIST'],portraits:['creator-one','creator-two'],names:['First artist','Second artist'],caption:'Two creative voices. One shared stage.',labels:['First artist or creator','Second artist, celebrity or creator']},
    brand:{roles:['BRAND','ARTIST / TALENT'],portraits:['brand-one','creator-one'],names:['Brand partner','Creator or artist'],caption:'A brand goal meets creative talent.',labels:['Brand or organization','Artist, celebrity or creator']},
    brands:{roles:['BRAND','BRAND'],portraits:['brand-one','brand-two'],names:['First brand','Second brand'],caption:'Two brands. One shared opportunity.',labels:['First brand or organization','Second brand or organization']}
  };
  const inputs=['id_first_name','id_second_name'].map(id=>page.querySelector(`#${id}`));
  const updateVision=()=>{
    const selected=pairCopy[kind?.value]||pairCopy.artists;
    if(vision){vision.dataset.pairType=kind?.value||'artists';}
    if(visionCaption)visionCaption.textContent=selected.caption;
    if(firstLabel)firstLabel.textContent=selected.labels[0];
    if(secondLabel)secondLabel.textContent=selected.labels[1];
    names.forEach((person,index)=>{
      const role=person.querySelector('[data-vision-role]');
      const name=person.querySelector('[data-vision-name]');
      if(role)role.textContent=selected.roles[index];
      person.dataset.visionPortrait=selected.portraits[index];
      const value=inputs[index]?.value.trim();
      if(name)name.textContent=value||selected.names[index];
    });
  };
  kind?.addEventListener('change',updateVision);
  inputs.forEach(input=>input?.addEventListener('input',updateVision));
  updateVision();
  page.querySelectorAll('[data-collaboration-search]').forEach((field)=>{
    const input=field.querySelector('input[type="text"]');
    const identity=field.querySelector('input[type="hidden"]');
    const results=field.querySelector('.collaboration-results');
    if(!input||!identity||!results)return;
    let timer,controller;
    const addManualChoice=()=>{
      const typed=input.value.trim();
      if(typed.length<2)return;
      const button=document.createElement('button');
      button.type='button';
      button.className='collaboration-use-typed-name';
      button.textContent=`Use “${typed}” without a Wikidata match`;
      button.addEventListener('click',()=>{identity.value='';results.hidden=true;input.focus();updateVision();});
      results.append(button);
    };
    const show=(message)=>{results.replaceChildren();const p=document.createElement('p');p.textContent=message;results.append(p);addManualChoice();results.hidden=false;};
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
            button.addEventListener('click',()=>{input.value=match.name;identity.value=match.id;results.hidden=true;input.focus();updateVision();});
            results.append(button);
          });
          addManualChoice();results.hidden=false;
        }catch(error){if(error.name!=='AbortError')show('Search is unavailable. You can still type the name.');}
      },300);
    });
    input.addEventListener('keydown',(event)=>{if(event.key==='Escape')results.hidden=true;});
    document.addEventListener('click',(event)=>{if(!field.contains(event.target))results.hidden=true;});
  });
})();
