(()=>{
  const switcher=document.querySelector('[data-hub-switcher]');
  if(!switcher)return;
  const tabs=[...switcher.querySelectorAll('[data-hub-tab]')];
  const panels=[...switcher.querySelectorAll('[data-hub-panel]')];
  const select=(name,focus=false)=>{
    tabs.forEach(tab=>{const active=tab.dataset.hubTab===name;tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;if(active&&focus)tab.focus();});
    panels.forEach(panel=>{panel.hidden=panel.dataset.hubPanel!==name;});
  };
  tabs.forEach((tab,index)=>{
    tab.addEventListener('click',()=>select(tab.dataset.hubTab));
    tab.addEventListener('keydown',event=>{
      const offset=event.key==='ArrowRight'?1:event.key==='ArrowLeft'?-1:0;
      if(offset){event.preventDefault();select(tabs[(index+offset+tabs.length)%tabs.length].dataset.hubTab,true);}
      if(event.key==='Home'||event.key==='End'){event.preventDefault();select(tabs[event.key==='Home'?0:tabs.length-1].dataset.hubTab,true);}
    });
  });
  const path=window.location.pathname;
  if(path.startsWith('/creators-brands/brands/')||path==='/creators-brands/brands/'||path==='/creators-brands/partners/')select('brands');
  else if(path==='/creators-brands/creators/'||path==='/creator-partnerships/'||path==='/creators-brands/agreement/'||path==='/clipper-marketplace/')select('creators');
})();
