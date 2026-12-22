(() => {
  const page=document.querySelector('[data-regulatory-guide]');
  if(!page)return;
  const catalog=JSON.parse(document.getElementById('regulatory-catalog').textContent);
  const form=page.querySelector('[data-regulatory-form]');
  const sector=form.elements.sector;
  const businessType=form.elements.business_type;
  const niche=form.elements.niche;
  const results=page.querySelector('[data-regulatory-results]');
  const title=page.querySelector('[data-results-title]');
  const overview=page.querySelector('[data-results-overview]');
  const count=page.querySelector('[data-results-count]');
  const cards=page.querySelector('[data-results-cards]');
  const note=page.querySelector('[data-results-note]');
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
  const updateBusinessTypes=()=>{
    const selected=catalog.find(item=>item.id===sector.value);
    businessType.replaceChildren(new Option(selected?'Choose your business type':'Choose a sector first',''));
    selected?.types.forEach(item=>businessType.add(new Option(item.label,item.id)));
    businessType.disabled=!selected;
    niche.replaceChildren(new Option('Choose a business type first',''));
    niche.disabled=true;
  };
  sector.addEventListener('change',updateBusinessTypes);
  businessType.addEventListener('change',()=>{
    const selected=catalog.flatMap(item=>item.types).find(item=>item.id===businessType.value);
    niche.replaceChildren(new Option(selected?'Choose your product or activity':'Choose a business type first',''));
    selected?.niches.forEach(item=>niche.add(new Option(item.label,item.id)));
    niche.disabled=!selected;
  });

  const cardElement=card=>{
    const detail=element('details','regulatory-card');
    detail.dataset.ruleId=card.id;
    const summary=element('summary');
    const content=element('div');
    const heading=element('div','regulatory-card-head');
    heading.append(element('i'),element('span',null,card.regulator));
    content.append(heading,element('h3',null,card.title),element('p',null,card.summary));
    summary.append(content,element('span','regulatory-card-chevron','+'));
    const body=element('div','regulatory-card-body');
    body.append(element('h4',null,'When to check this'),element('p',null,card.when));
    body.append(element('h4',null,'The application route'));
    const steps=element('ol');
    card.steps.forEach(step=>steps.append(element('li',null,step)));
    body.append(steps,element('h4',null,'Fees and costs'),element('p','regulatory-card-fee',card.fee),element('h4',null,'Acts, rules & official guidance'));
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

  form.addEventListener('submit',async event=>{
    event.preventDefault();
    if(!form.reportValidity())return;
    const requestId=++currentRequest;
    const advertises=form.elements.advertises.checked;
    const processesData=form.elements.processes_data.checked;
    const type=businessType.value;
    const selectedNiche=niche.value;
    activeSelection=null;
    answerBox.hidden=true;
    askStatus.textContent='';
    const params=new URLSearchParams({business_type:type,niche:selectedNiche,advertises:String(advertises),processes_data:String(processesData)});
    results.hidden=false;
    title.textContent='Building your map';
    count.textContent='';
    overview.textContent='Opening the source-backed route for your business…';
    note.textContent='';
    cards.replaceChildren();
    results.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth',block:'start'});
    try{
      const response=await fetch(`${page.dataset.mapUrl}?${params}`,{headers:{Accept:'application/json'}});
      const data=await response.json();
      if(!response.ok)throw new Error(data.error||'The guide could not load. Please try again.');
      if(requestId!==currentRequest)return;
      activeSelection={business_type:type,niche:selectedNiche,advertises:String(advertises),processes_data:String(processesData)};
      title.textContent=data.business_type;
      count.textContent=`${data.cards.length} source-backed routes`;
      overview.textContent=data.assessment;
      cards.replaceChildren(...data.cards.map(cardElement));
      note.textContent=`Sources checked ${new Date(`${data.checked_on}T12:00:00`).toLocaleDateString(undefined,{day:'numeric',month:'long',year:'numeric'})}. Requirements, fees and local permits can change. Confirm the current position with each regulator before acting.`;
      const payload=new FormData();
      payload.set('business_type',type);
      payload.set('niche',selectedNiche);
      payload.set('advertises',String(advertises));
      payload.set('processes_data',String(processesData));
      payload.set('csrfmiddlewaretoken',form.querySelector('[name=csrfmiddlewaretoken]').value);
      try{
        const insight=await fetch(page.dataset.insightUrl,{method:'POST',body:payload,credentials:'same-origin',headers:{Accept:'application/json'}});
        if(!insight.ok)return;
        const ai=await insight.json();
        if(requestId!==currentRequest)return;
        if(ai.enhanced&&ai.overview)overview.textContent=`${data.assessment} AI orientation · ${ai.overview}`;
      }catch(error){/* The sourced cards remain available when AI is unavailable. */}
    }catch(error){
      if(requestId!==currentRequest)return;
      title.textContent='The guide could not load';
      overview.textContent=error.message;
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
