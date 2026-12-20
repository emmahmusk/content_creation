(()=>{
  const heading=document.querySelector('[data-hero-heading]');
  const primary=heading?.querySelector('[data-hero-primary]');
  const secondary=heading?.querySelector('[data-hero-secondary]');
  if(!heading||!primary||!secondary)return;
  const motion=window.matchMedia('(prefers-reduced-motion: reduce)');
  const captions=[
    ['Start with a video.','Leave with clips.'],
    ['Turn long videos into clips.','Ready for Reels, Shorts, & TikTok.'],
    ['Turn your podcast into more.','Give every great conversation another life.'],
    ['Make your streams go further.','Share the moments your audience loved.'],
    ['Turn client videos into clips.','Deliver more content with less editing time.'],
    ['Share what you know.','Turn lessons and interviews into stories worth watching.']
  ];
  const copy=document.querySelector('[data-hero-copy]');
  const primaryAction=document.querySelector('[data-hero-primary-action]');
  const secondaryAction=document.querySelector('[data-hero-secondary-action]');
  const collaborationIndex=captions.length;
  captions.push(['Your goal. Their creative voice.','A collaboration built on clear terms.']);
  const clipCopy=copy?.textContent;
  const clipPrimary=primaryAction?.innerHTML;
  const clipSecondary=secondaryAction?.innerHTML;
  const clipPrimaryHref=primaryAction?.getAttribute('href');
  const clipSecondaryHref=secondaryAction?.getAttribute('href');
  let index=0,timer=null,swapTimer=null;
  const stop=()=>{clearInterval(timer);clearTimeout(swapTimer);timer=null;heading.classList.remove('hero-caption-changing');};
  const start=()=>{
    stop();
    if(motion.matches||document.hidden)return;
    timer=setInterval(()=>{
      heading.classList.add('hero-caption-changing');
      swapTimer=setTimeout(()=>{index=(index+1)%captions.length;primary.textContent=captions[index][0];secondary.textContent=captions[index][1];
        if(index===collaborationIndex){
          if(copy)copy.textContent='Brands bring the goal. Creators bring the story. Kraftaa helps them connect, agree on the work, and put expectations in writing before they begin.';
          if(primaryAction){primaryAction.href='/creators-brands/';primaryAction.innerHTML='Explore creator partnerships <span aria-hidden="true">→</span>';}
          if(secondaryAction){secondaryAction.href='/creators-brands/agreement/';secondaryAction.innerHTML='See the agreement';}
        }else{
          if(copy)copy.textContent=clipCopy;
          if(primaryAction){primaryAction.setAttribute('href',clipPrimaryHref);primaryAction.innerHTML=clipPrimary;}
          if(secondaryAction){secondaryAction.setAttribute('href',clipSecondaryHref);secondaryAction.innerHTML=clipSecondary;}
        }
        heading.classList.remove('hero-caption-changing');},320);
    },8000);
  };
  document.addEventListener('visibilitychange',start);
  motion.addEventListener?.('change',start);
  start();
})();
