(() => {
  const page=document.querySelector('[data-regulatory-guide]');
  if(!page)return;
  const catalog=JSON.parse(document.getElementById('regulatory-catalog').textContent);
  const form=page.querySelector('[data-regulatory-form]');
  const country=form.elements.country;
  const countryFlag=page.querySelector('[data-country-flag]');
  const countryFlagImage=countryFlag.querySelector('img');
  const countryFlagFallback=countryFlag.querySelector('span');
  const sector=form.elements.sector;
  const businessType=form.elements.business_type;
  const niche=form.elements.niche;
  const results=page.querySelector('[data-regulatory-results]');
  const title=page.querySelector('[data-results-title]');
  const overview=page.querySelector('[data-results-overview]');
  const count=page.querySelector('[data-results-count]');
  const resultsKicker=page.querySelector('[data-results-kicker]');
  const cards=page.querySelector('[data-results-cards]');
  const note=page.querySelector('[data-results-note]');
  const leads=page.querySelector('[data-discovery-leads]');
  const askSection=page.querySelector('[data-regulatory-ask]');
  const countryScope=page.querySelector('[data-country-scope]');
  const context=page.querySelector('[data-regulatory-context]');
  const sourceStandard=page.querySelector('[data-source-standard]');
  const nigeriaSourceLinks=page.querySelector('[data-nigeria-source-links]');
  const heroNote=page.querySelector('[data-regulatory-hero-note]');
  const nigeriaContext=context.textContent;
  const nigeriaSourceStandard=sourceStandard.textContent;
  const nigeriaHeroNote=heroNote.textContent;
  let currentRequest=0;
  let activeSelection=null;
  const askForm=page.querySelector('[data-regulatory-ask-form]');
  const askStatus=page.querySelector('[data-ask-status]');
  const answerBox=page.querySelector('[data-regulatory-answer]');

  const element=(tag,className,text)=>{
    const node=document.createElement(tag);
    if(className)node.className=className;
    if(text!==undefined)node.textContent=text;
    return node;
  };
  const countryName=()=>country.selectedOptions[0]?.textContent||'Nigeria';
  const showFlagFallback=()=>{countryFlagImage.hidden=true;countryFlagFallback.hidden=false};
  countryFlagImage.addEventListener('error',showFlagFallback);
  if(countryFlagImage.complete&&!countryFlagImage.naturalWidth)showFlagFallback();
  const updateCountryFlag=()=>{
    const code=country.value.toLowerCase();
    countryFlagFallback.textContent=country.value;
    showFlagFallback();
    const nextImage=new Image();
    nextImage.onload=()=>{
      if(country.value.toLowerCase()!==code)return;
      countryFlagImage.src=nextImage.src;
      countryFlagImage.hidden=false;
      countryFlagFallback.hidden=true;
    };
    nextImage.src=`https://flagcdn.com/w80/${code}.png`;
  };
  const updateBusinessTypes=()=>{
    const selected=catalog.find(item=>item.id===sector.value);
    businessType.replaceChildren(new Option(selected?'Choose your business type':'Choose a sector first',''));
    selected?.types.forEach(item=>businessType.add(new Option(item.label.replaceAll('Nigeria',countryName()),item.id)));
    businessType.disabled=!selected;
    niche.replaceChildren(new Option('Choose a business type first',''));
    niche.disabled=true;
  };
  sector.addEventListener('change',updateBusinessTypes);
  businessType.addEventListener('change',()=>{
    const selected=catalog.flatMap(item=>item.types).find(item=>item.id===businessType.value);
    niche.replaceChildren(new Option(selected?'Choose your product or activity':'Choose a business type first',''));
    selected?.niches.forEach(item=>niche.add(new Option(item.label.replaceAll('Nigeria',countryName()),item.id)));
    niche.disabled=!selected;
  });
  country.addEventListener('change',()=>{
    updateCountryFlag();
    currentRequest++;
    activeSelection=null;
    results.hidden=true;
    const nigeria=country.value==='NG';
    countryScope.textContent=nigeria?'Nigeria · Federal rules':`${countryName()} · Discovery preview`;
    resultsKicker.textContent=nigeria?'YOUR REGULATORY MAP':'YOUR COUNTRY PREVIEW';
    context.textContent=nigeria?nigeriaContext:`Choose what your business does to check whether we have useful discovery leads for ${countryName()}. Confirm any requirements with the country's current official publications.`;
    sourceStandard.textContent=nigeria?nigeriaSourceStandard:'Official government and regulator publications are the primary sources. Wikidata may help locate them, but it does not establish legal duties. Confirm every requirement with the relevant authority.';
    heroNote.textContent=nigeria?nigeriaHeroNote:'For countries beyond Nigeria, this early preview shows reviewed official entry points where available, or possible records to investigate. It does not yet provide verified regulatory routes or fees.';
    nigeriaSourceLinks.hidden=!nigeria;
    updateBusinessTypes();
  });

  const cardElement=card=>{
    const detail=element('details','regulatory-card');
    detail.dataset.ruleId=card.id;
    const summary=element('summary');
    const content=element('div','regulatory-card-copy');
    const heading=element('div','regulatory-card-head');
    heading.append(element('span',null,card.regulator));
    const action=element('span','regulatory-card-action','Route details');
    action.setAttribute('aria-hidden','true');
    content.append(heading,element('h3',null,card.title),element('p',null,card.summary),action);
    summary.append(content,element('span','regulatory-card-chevron','+'));
    const body=element('div','regulatory-card-body');
    body.append(element('h4',null,'When to check this'),element('p',null,card.when));
    body.append(element('h4',null,'The application route'));
    const steps=element('ol');
    card.steps.forEach(step=>steps.append(element('li',null,step)));
    body.append(steps);
    body.append(element('h4',null,'Fees and costs'),element('p','regulatory-card-fee',card.fee),element('h4',null,'Acts, rules & official guidance'));
    const sources=element('div','regulatory-card-sources');
    card.sources.forEach(source=>{
      const link=element('a',null,`${source.publisher} ↗`);
      link.href=source.url;
      link.target='_blank';
      link.rel='noopener noreferrer';
      link.title=source.title;
      sources.append(link);
    });
    body.append(sources);
    detail.append(summary,body);
    return detail;
  };

  const discoveryPanel=(heading,message,items=[],question='')=>{
    leads.replaceChildren(element('h3',null,heading),element('p',null,message));
    if(items.length){
      const list=element('div','regulatory-discovery-links');
      items.forEach(lead=>{
        const link=element('a',null,`${lead.label} ↗`);
        link.href=lead.url;
        link.target='_blank';
        link.rel='noopener noreferrer';
        link.title=lead.description||lead.label;
        list.append(link);
      });
      leads.append(list);
      if(question)leads.append(element('p','regulatory-discovery-question',`Question to check with an official source: ${question}`));
    }else{
      const retry=element('button','regulatory-discovery-retry','Choose another activity ↑');
      retry.type='button';
      retry.addEventListener('click',()=>{form.scrollIntoView({behavior:'smooth',block:'start'});sector.focus({preventScroll:true})});
      leads.append(retry);
    }
    leads.hidden=false;
  };

  form.addEventListener('submit',async event=>{
    event.preventDefault();
    if(!form.reportValidity())return;
    const requestId=++currentRequest;
    const advertises=form.elements.advertises.checked;
    const processesData=form.elements.processes_data.checked;
    const countryCode=country.value;
    const type=businessType.value;
    const selectedNiche=niche.value;
    activeSelection=null;
    answerBox.hidden=true;
    askStatus.textContent='';
    const params=new URLSearchParams({country:countryCode,business_type:type,niche:selectedNiche,advertises:String(advertises),processes_data:String(processesData)});
    results.hidden=false;
    title.textContent=countryCode==='NG'?'Building your map':'Checking country sources';
    count.textContent='';
    overview.textContent=countryCode==='NG'?'Opening the source-backed route for your business…':`Looking for useful starting points in ${countryName()}…`;
    note.textContent='';
    cards.replaceChildren();
    askSection.hidden=true;
    leads.hidden=true;
    leads.replaceChildren();
    results.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth',block:'start'});
    try{
      const response=await fetch(`${page.dataset.mapUrl}?${params}`,{headers:{Accept:'application/json'}});
      const data=await response.json();
      if(!response.ok)throw new Error(data.error||'The guide could not load. Please try again.');
      if(requestId!==currentRequest)return;
      activeSelection={country:countryCode,business_type:type,niche:selectedNiche,advertises:String(advertises),processes_data:String(processesData)};
      title.textContent=data.business_type;
      const discovery=data.mode==='discovery';
      count.textContent=discovery?'':`${data.cards.length} source-backed routes`;
      overview.textContent=discovery?`We do not yet have verified regulatory routes for ${countryName()}. If we find relevant country records, they will appear below as starting points to check with official authorities.`:data.assessment;
      cards.replaceChildren(...(discovery?[]:data.cards.map(cardElement)));
      askSection.hidden=discovery;
      note.textContent=discovery?'':`Sources checked ${new Date(`${data.checked_on}T12:00:00`).toLocaleDateString(undefined,{day:'numeric',month:'long',year:'numeric'})}. Requirements, fees and local permits can change. Confirm the current position with each regulator before acting.`;
      if(discovery)discoveryPanel('Checking for country records','We are looking for possible authorities related to your selection. Any records found must be verified against current official publications.');
      const payload=new FormData();
      payload.set('country',countryCode);
      payload.set('business_type',type);
      payload.set('niche',selectedNiche);
      payload.set('advertises',String(advertises));
      payload.set('processes_data',String(processesData));
      payload.set('csrfmiddlewaretoken',form.querySelector('[name=csrfmiddlewaretoken]').value);
      try{
        const insight=await fetch(page.dataset.insightUrl,{method:'POST',body:payload,credentials:'same-origin',headers:{Accept:'application/json'}});
        if(!insight.ok){
          if(discovery)discoveryPanel('Country sources are unavailable right now',`We could not check possible records for ${countryName()} this time. Please try another activity or check the country's official business registry directly.`);
          return;
        }
        const ai=await insight.json();
        if(requestId!==currentRequest)return;
        if(discovery){
          if(ai.leads?.length){
            const official=ai.leads.every(lead=>lead.source==='official');
            discoveryPanel(official?'Official places to start':'Possible authority leads',official?'These public sources are a starting point for your selected country. Check the current rules for your exact activity and location on each official site.':'These Wikidata records may point you toward a relevant authority. Confirm its remit and any requirements on its official website before acting.',ai.leads,ai.overview||'');
          }
          else discoveryPanel('No country-specific leads found',`We could not find useful records for this ${countryName()} selection yet. Try another activity or consult the country's official business registry and sector authority.`);
        }else if(ai.enhanced&&ai.overview)overview.textContent=`${data.assessment} AI orientation · ${ai.overview}`;
      }catch(error){
        if(discovery&&requestId===currentRequest)discoveryPanel('Country sources are unavailable right now',`We could not check possible records for ${countryName()} this time. Please try another activity or check the country's official business registry directly.`);
      }
    }catch(error){
      if(requestId!==currentRequest)return;
      title.textContent='The guide could not load';
      overview.textContent=error.message;
      if(countryCode!=='NG')discoveryPanel('Please try again',`We could not load the ${countryName()} preview. Check your connection and choose the activity again.`);
    }
  });
  askForm.addEventListener('submit',async event=>{
    event.preventDefault();
    if(!activeSelection||!askForm.reportValidity())return;
    const selected=activeSelection;
    const submit=askForm.querySelector('button[type=submit]');
    submit.disabled=true;
    answerBox.hidden=true;
    askStatus.textContent='Checking the selected sources…';
    const payload=new FormData();
    Object.entries(selected).forEach(([key,value])=>payload.set(key,value));
    payload.set('question',askForm.elements.question.value.trim());
    payload.set('csrfmiddlewaretoken',form.querySelector('[name=csrfmiddlewaretoken]').value);
    try{
      const response=await fetch(page.dataset.askUrl,{method:'POST',body:payload,credentials:'same-origin',headers:{Accept:'application/json'}});
      const data=await response.json();
      if(!response.ok)throw new Error(data.error||'The answer could not load.');
      if(selected!==activeSelection)return;
      page.querySelector('[data-answer-text]').textContent=data.answer;
      const sourceList=page.querySelector('[data-answer-sources]');
      sourceList.replaceChildren(...data.sources.map(source=>{
        const item=element('div','regulatory-answer-source');
        const link=element('a',null,`${source.publisher}${source.location?` · ${source.location}`:''} ↗`);
        link.href=source.url;link.target='_blank';link.rel='noopener noreferrer';link.title=source.title;
        item.append(link);
        if(source.excerpt)item.append(element('p',null,source.excerpt));
        return item;
      }));
      answerBox.hidden=false;
      askStatus.textContent='AI orientation · Confirm details with the linked regulators.';
    }catch(error){askStatus.textContent=error.message;}
    finally{submit.disabled=false;}
  });
})();
