document.querySelectorAll('.public-collaboration-avatar img').forEach(image=>{
  const useFallback=()=>image.remove();
  image.addEventListener('error',useFallback,{once:true});
  if(image.complete&&!image.naturalWidth)useFallback();
});

document.querySelectorAll('[data-instant-vote]').forEach(votes=>{
  const forms=Array.from(votes.querySelectorAll('form'));
  if(forms.length!==2)return;
  const buttons=forms.map(form=>form.querySelector('button'));
  const counts=buttons.map(button=>button?.lastElementChild);
  if(buttons.some(button=>!button)||counts.some(count=>!count))return;
  let confirmed={
    vote:buttons[0].getAttribute('aria-pressed')==='true'?1:buttons[1].getAttribute('aria-pressed')==='true'?-1:0,
    up:Number(counts[0].textContent)||0,
    down:Number(counts[1].textContent)||0,
  };
  let desired=confirmed.vote;
  let saving=false;
  const status=document.createElement('span');
  status.className='public-collaboration-vote-status';
  status.setAttribute('role','status');
  status.setAttribute('aria-live','polite');
  votes.append(status);
  const render=()=>{
    const up=Math.max(0,confirmed.up-(confirmed.vote===1?1:0)+(desired===1?1:0));
    const down=Math.max(0,confirmed.down-(confirmed.vote===-1?1:0)+(desired===-1?1:0));
    counts[0].textContent=String(up);
    counts[1].textContent=String(down);
    buttons[0].setAttribute('aria-pressed',String(desired===1));
    buttons[1].setAttribute('aria-pressed',String(desired===-1));
  };
  const save=async()=>{
    if(saving||desired===confirmed.vote)return;
    saving=true;
    const choice=desired===0?confirmed.vote:desired;
    const form=forms[choice===1?0:1];
    const payload=new FormData(form);
    payload.set('desired_vote',String(desired));
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),15000);
    try{
      const response=await fetch(form.action,{
        method:'POST',body:payload,credentials:'same-origin',
        headers:{Accept:'application/json'},signal:controller.signal,
      });
      if(!response.ok||!response.headers.get('content-type')?.includes('application/json'))throw new Error('Vote could not be saved');
      const result=await response.json();
      if(![0,1,-1].includes(result.member_vote)||!Number.isInteger(result.upvotes)||!Number.isInteger(result.downvotes))throw new Error('Invalid vote response');
      confirmed={vote:result.member_vote,up:result.upvotes,down:result.downvotes};
      status.textContent=desired===confirmed.vote?'Vote saved':'';
    }catch(error){
      desired=confirmed.vote;
      status.textContent='Couldn’t save your vote. Please try again.';
      votes.classList.add('has-vote-error');
    }finally{
      clearTimeout(timeout);
      saving=false;
      render();
      if(desired!==confirmed.vote)save();
    }
  };
  forms.forEach((form,index)=>form.addEventListener('submit',event=>{
    event.preventDefault();
    votes.classList.remove('has-vote-error');
    status.textContent='';
    const selected=index===0?1:-1;
    desired=desired===selected?0:selected;
    render();
    save();
  }));
});
