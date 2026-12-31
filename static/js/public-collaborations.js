const bindPortraitFallback=root=>root.querySelectorAll('.public-collaboration-avatar img').forEach(image=>{
  if(image.dataset.portraitFallbackBound)return;
  image.dataset.portraitFallbackBound='true';
  const useFallback=()=>{
    const original=image.dataset.fallbackSrc;
    if(original){
      delete image.dataset.fallbackSrc;
      image.src=original;
    }else image.remove();
  };
  image.addEventListener('error',useFallback);
  if(image.complete&&!image.naturalWidth)useFallback();
});
bindPortraitFallback(document);

// Fetch Spotify artwork only for visible cards. Keep it transient and link each
// displayed image back to its Spotify page instead of saving API artwork.
const spotifyBoard=document.querySelector('.public-collaborations[data-spotify-artist-url]');
let hydrateSpotifyArtwork=()=>{};
if(spotifyBoard){
  const lookups=new Map();
  const search=(name,kind)=>{
    const key=`${kind}:${name.toLocaleLowerCase()}`;
    if(!lookups.has(key)){
      const endpoint=kind==='show'?spotifyBoard.dataset.spotifyShowUrl:spotifyBoard.dataset.spotifyArtistUrl;
      const url=new URL(endpoint,location.href);
      url.searchParams.set('q',name);
      url.searchParams.set('source','spotify');
      lookups.set(key,fetch(url,{headers:{Accept:'application/json'}}).then(response=>response.ok?response.json():null).then(data=>
        data?.results?.find(row=>row.name?.toLocaleLowerCase()===name.toLocaleLowerCase())||null
      ).catch(()=>null));
    }
    return lookups.get(key);
  };
  const showArtwork=async slot=>{
    const name=slot.dataset.spotifyArtName;
    const kind=slot.dataset.spotifyArtKind;
    const match=await search(name,kind);
    const artwork=kind==='show'?match?.artwork:match?.image?.url;
    if(!artwork?.startsWith('https://i.scdn.co/image/')||!match?.url?.startsWith('https://open.spotify.com/'))return;
    const image=document.createElement('img');
    image.alt='';image.loading='lazy';image.decoding='async';image.src=artwork;
    image.addEventListener('error',()=>image.remove(),{once:true});
    slot.classList.add('public-collaboration-avatar--spotify');
    slot.replaceChildren(image);
    const card=slot.closest('.public-collaboration-card');
    const links=card?.querySelector('[data-spotify-sources]');
    if(links){
      const link=document.createElement('a');
      link.href=match.url;link.target='_blank';link.rel='noopener noreferrer';
      link.textContent=`${name} on Spotify`;
      links.append(link);links.hidden=false;
    }
    if(card?.querySelectorAll('.public-collaboration-avatar img').length===2){
      const label=card.querySelector('.public-collaboration-visual-label');
      if(label)label.textContent='THE PAIRING';
    }
  };
  hydrateSpotifyArtwork=showArtwork;
  const slots=[...spotifyBoard.querySelectorAll('[data-spotify-art-name]')];
  if('IntersectionObserver' in window){
    const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{
      if(!entry.isIntersecting)return;
      observer.unobserve(entry.target);
      showArtwork(entry.target);
    }),{rootMargin:'200px'});
    slots.forEach(slot=>observer.observe(slot));
  }else slots.forEach(showArtwork);
}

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

// Comment and reply likes update in place, including comments loaded into the dialog.
const commentReactionStates=new WeakMap();
document.addEventListener('submit',event=>{
  const form=event.target.closest?.('[data-instant-comment-reaction]');
  if(!form)return;
  event.preventDefault();
  let state=commentReactionStates.get(form);
  if(!state){
    const button=form.querySelector('button[type="submit"]');
    const count=button?.querySelector('span');
    const status=form.querySelector('.public-collaboration-reaction-status');
    if(!button||!count||!status){form.submit();return;}
    state={button,count,status,confirmed:{reacted:button.getAttribute('aria-pressed')==='true',count:Number(count.textContent)||0},desired:false,saving:false};
    state.desired=state.confirmed.reacted;
    commentReactionStates.set(form,state);
  }
  const render=()=>{
    const {button,count,confirmed,desired}=state;
    count.textContent=String(Math.max(0,confirmed.count+Number(desired)-Number(confirmed.reacted)));
    button.setAttribute('aria-pressed',String(desired));
    button.setAttribute('aria-label',desired?'Remove like from comment':'Like comment');
  };
  const save=async()=>{
    if(state.saving||state.desired===state.confirmed.reacted)return;
    state.saving=true;
    const payload=new FormData(form);
    payload.set('desired_reacted',state.desired?'1':'0');
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),15000);
    try{
      const response=await fetch(form.action,{
        method:'POST',body:payload,credentials:'same-origin',
        headers:{Accept:'application/json'},signal:controller.signal,
      });
      if(!response.ok||!response.headers.get('content-type')?.includes('application/json'))throw new Error('Reaction could not be saved');
      const result=await response.json();
      if(typeof result.reacted!=='boolean'||!Number.isInteger(result.reaction_count))throw new Error('Invalid reaction response');
      state.confirmed={reacted:result.reacted,count:result.reaction_count};
      state.status.textContent=state.desired===state.confirmed.reacted?'Reaction saved':'';
    }catch{
      state.desired=state.confirmed.reacted;
      state.status.textContent='Couldn’t save your reaction. Please try again.';
      form.classList.add('has-reaction-error');
    }finally{
      clearTimeout(timeout);
      state.saving=false;
      render();
      if(state.desired!==state.confirmed.reacted)save();
    }
  };
  form.classList.remove('has-reaction-error');
  state.status.textContent='';
  state.desired=!state.desired;
  render();
  save();
});

// Open comments over the board. Direct links retain an in-page fallback.
(()=>{
  if(!window.HTMLDialogElement||!HTMLDialogElement.prototype.showModal)return;
  let currentSection=document.querySelector('#community-comments');
  const dialog=document.createElement('dialog');
  dialog.className='public-collaboration-comments-dialog';
  dialog.setAttribute('aria-labelledby','community-comments-title');
  const closeButton=document.createElement('button');
  closeButton.type='button';
  closeButton.className='public-collaboration-comments-close';
  closeButton.setAttribute('aria-label','Close comments');
  closeButton.textContent='×';
  document.body.append(dialog);
  let opener=null;
  const open=section=>{
    currentSection=section;
    const card=document.getElementById(`pairing-${section.dataset.pairingKey}`);
    const cardPortraits=card?.querySelectorAll('.public-collaboration-portraits .public-collaboration-avatar');
    const panelPortraits=section.querySelectorAll('.public-collaboration-comments-pair .public-collaboration-avatar');
    panelPortraits.forEach((slot,index)=>{
      if(!slot.querySelector('img')&&cardPortraits?.[index]?.querySelector('img')){
        slot.append(cardPortraits[index].querySelector('img').cloneNode(true));
      }
    });
    bindPortraitFallback(section);
    dialog.replaceChildren(closeButton,section);
    if(!dialog.open)dialog.showModal();
    else closeButton.focus();
    panelPortraits.forEach(slot=>{if(!slot.querySelector('img')&&slot.dataset.spotifyArtName)hydrateSpotifyArtwork(slot);});
  };
  const load=async url=>{
    const response=await fetch(url,{credentials:'same-origin',headers:{Accept:'text/html'}});
    if(!response.ok)throw new Error('Comments could not be loaded');
    const page=new DOMParser().parseFromString(await response.text(),'text/html');
    const section=page.querySelector('#community-comments');
    if(!section)throw new Error('Comments were not found');
    return section;
  };
  document.querySelectorAll('.public-collaboration-discuss').forEach(link=>{
    link.addEventListener('click',async event=>{
      event.preventDefault();
      opener=link;
      if(link.getAttribute('href')==='#community-comments'&&currentSection){open(currentSection);return;}
      link.setAttribute('aria-busy','true');
      try{open(await load(link.href));}
      catch{location.assign(link.href);}
      finally{link.removeAttribute('aria-busy');}
    });
  });
  closeButton.addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',async event=>{
    if(event.target===dialog){dialog.close();return;}
    const pageLink=event.target.closest('.public-collaboration-comment-pages a');
    if(!pageLink)return;
    event.preventDefault();
    try{open(await load(pageLink.href));dialog.scrollTop=0;}
    catch{location.assign(pageLink.href);}
  });
  dialog.addEventListener('close',()=>{
    if(location.hash==='#community-comments')history.replaceState(null,'',location.pathname+location.search);
    (opener||document.querySelector('.public-collaboration-discuss'))?.focus({preventScroll:true});
  });
  if(location.hash==='#community-comments'&&currentSection){
    opener=document.querySelector('.public-collaboration-discuss');
    requestAnimationFrame(()=>{window.scrollTo(0,0);open(currentSection);});
  }
})();
