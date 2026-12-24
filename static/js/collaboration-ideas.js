(()=>{
  const page=document.querySelector('.collaboration-ideas');
  if(!page)return;
  const duplicateNotice=page.querySelector('[data-duplicate-notice]');
  const duplicateTitle=duplicateNotice?.querySelector('[data-duplicate-title]');
  const duplicateLink=duplicateNotice?.querySelector('[data-duplicate-link]');
  const endpoint=page.dataset.searchUrl;
  const podcastEndpoint=page.dataset.podcastUrl;
  const twitchEndpoint=page.dataset.twitchUrl;
  const youtubeEndpoint=page.dataset.youtubeUrl;
  const debatePlaceEndpoint=page.dataset.debatePlaceUrl;
  const kind=page.querySelector('#id_kind');
  const kindChoices=[...page.querySelectorAll('[data-kind-choice]')];
  if(kind&&kindChoices.length)page.classList.add('has-kind-choices');
  const firstLabel=page.querySelector('label[for="id_first_name"]');
  const secondLabel=page.querySelector('label[for="id_second_name"]');
  const ideaLabel=page.querySelector('[data-idea-label]');
  const ideaInput=page.querySelector('#id_idea');
  const reasonGroups=[...page.querySelectorAll('[data-reason-group]')];
  const fightShortcut=page.querySelector('[data-fight-shortcut]');
  const kindNotes=[...page.querySelectorAll('[data-kind-note]')];
  const submitLabel=page.querySelector('[data-submit-label]');
  const pairLink=page.querySelector('.collaboration-pair-link');
  const showId=page.querySelector('#id_show_directory_id');
  const twitchChannelId=page.querySelector('#id_twitch_channel_id');
  const youtubeChannelId=page.querySelector('#id_youtube_channel_id');
  const showSource=page.querySelector('#id_show_source');
  const sourceOption=page.querySelector('[data-show-source-option]');
  const artistSource=page.querySelector('#id_first_source');
  const artistSourceOption=page.querySelector('[data-artist-source-option]');
  const secondSource=page.querySelector('#id_second_source');
  const secondSourceOption=page.querySelector('[data-second-source-option]');
  const youtubePersonIds=[page.querySelector('#id_first_youtube_channel_id'),page.querySelector('#id_second_youtube_channel_id')];
  const portraitTokens=[page.querySelector('#id_first_portrait_token'),page.querySelector('#id_second_portrait_token')];
  const isBrandSide=index=>index===0?['brand','brands'].includes(kind?.value):kind?.value==='brands';
  const personSource=index=>index===0?artistSource:secondSource;
  const isTwitchSource=()=>showSource?.value==='twitch';
  const isYoutubeSource=()=>showSource?.value==='youtube';
  const isSpotifySource=()=>showSource?.value==='spotify';
  const secondHelp=page.querySelector('[data-second-help]');
  const firstHelp=page.querySelector('[data-first-help]');
  const professionTokens=['id_first_profession_token','id_second_profession_token'].map(id=>page.querySelector(`#${id}`));
  const debateVenue=page.querySelector('[data-debate-venue]');
  const debatePlatform=page.querySelector('#id_debate_platform');
  const debatePlatformId=page.querySelector('#id_debate_platform_directory_id');
  const debatePlatformWikiId=page.querySelector('#id_debate_platform_wikidata_id');
  const debateTopicSection=page.querySelector('[data-debate-topic]');
  const debateTopic=page.querySelector('#id_debate_topic');
  const topicChoices=[...page.querySelectorAll('[data-topic-choice]')];
  const topicContext=page.querySelector('[data-topic-context]');
  const vision=page.querySelector('[data-pairing-vision]');
  const visionCaption=vision?.querySelector('[data-vision-caption]');
  const visionSource=vision?.querySelector('[data-vision-source]');
  const canvas=page.querySelector('[data-idea-canvas]');
  const canvasIcon=canvas?.querySelector('[data-canvas-icon]');
  const canvasIconBase=canvasIcon?.getAttribute('href')?.split('#')[0];
  const canvasTitle=canvas?.querySelector('[data-canvas-title]');
  const canvasLine=canvas?.querySelector('[data-canvas-line]');
  const canvasCopy={
    artists:['Artist × artist','Start with two names. Imagine the moment.'],
    brand:['Brand × talent','A bold brief meets the right voice.'],
    brands:['Brand × brand','Two worlds can build one story.'],
    fight:['Celebrity fight','Picture the matchup in the ring.'],
    podcast:['Podcast, show or stream','A guest. A conversation worth sharing.'],
    debate:['Debate','Two viewpoints. One electric exchange.']
  };
  const names=[...page.querySelectorAll('[data-vision-person]')];
  const pairCopy={
    artists:{roles:['ARTIST','ARTIST'],portraits:['creator-one','creator-two'],names:['First artist','Second artist'],caption:'Two creative voices. One shared stage.',labels:['First artist or creator','Second artist, celebrity or creator']},
    brand:{roles:['BRAND','ARTIST / TALENT'],portraits:['brand-one','creator-one'],names:['Brand partner','Creator or artist'],caption:'A brand goal meets creative talent.',labels:['Brand or organization','Artist, celebrity or creator']},
    brands:{roles:['BRAND','BRAND'],portraits:['brand-one','brand-two'],names:['First brand','Second brand'],caption:'Two brands. One shared opportunity.',labels:['First brand or organization','Second brand or organization']},
    fight:{roles:['PROPOSED CONTENDER','PROPOSED CONTENDER'],portraits:['creator-one','creator-two'],names:['First celebrity','Second celebrity'],caption:'Two names. One ring. Your call.',labels:['First celebrity or creator','Second celebrity or creator']},
    podcast:{roles:['FEATURED GUEST','THE SHOW'],portraits:['creator-one','creator-two'],names:['Your favourite','Show or stream'],caption:'A conversation worth hearing.',labels:['Your favorite celebrity or creator','Podcast, show or stream']},
    debate:{roles:['FIRST VOICE','SECOND VOICE'],portraits:['creator-one','creator-two'],names:['Your favourite','Another voice'],caption:'Two perspectives. One conversation.',labels:['Your favorite celebrity or creator','Debate partner']}
  };
  const inputs=['id_first_name','id_second_name'].map(id=>page.querySelector(`#${id}`));
  let duplicateTimer,duplicateController,dismissedPairing='';
  const currentPairing=()=>{
    const first=inputs[0]?.value.trim()||'';
    const second=inputs[1]?.value.trim()||'';
    const stage=kind?.value==='debate'?debatePlatform?.value.trim()||'':'';
    const topic=kind?.value==='debate'?debateTopic?.value.trim()||'':'';
    if(first.length<2||second.length<2||first.toLocaleLowerCase()===second.toLocaleLowerCase()||(kind?.value==='debate'&&(!stage||topic.length<8)))return null;
    return {first,second,stage,topic,kind:kind?.value||'artists'};
  };
  const pairingSignature=pair=>[pair.kind,pair.first.toLocaleLowerCase(),pair.second.toLocaleLowerCase(),pair.stage.toLocaleLowerCase(),pair.topic.toLocaleLowerCase()].join('|');
  const checkExistingPairing=()=>{
    clearTimeout(duplicateTimer);duplicateController?.abort();
    const pair=currentPairing();
    if(!pair){if(duplicateNotice)duplicateNotice.hidden=true;return;}
    const signature=pairingSignature(pair);
    if(duplicateNotice&&!duplicateNotice.hidden&&!duplicateNotice.dataset.pairingSignature)duplicateNotice.dataset.pairingSignature=signature;
    if(duplicateNotice?.dataset.pairingSignature!==signature&&duplicateNotice)duplicateNotice.hidden=true;
    if(signature===dismissedPairing||!page.dataset.existingUrl)return;
    duplicateTimer=setTimeout(async()=>{
      const controller=new AbortController();duplicateController=controller;
      try{
        const params=new URLSearchParams(pair);
        const response=await fetch(`${page.dataset.existingUrl}?${params}`,{signal:controller.signal,headers:{Accept:'application/json'}});
        if(!response.ok)return;
        const result=await response.json();
        if(controller.signal.aborted||signature===dismissedPairing||pairingSignature(currentPairing()||{kind:'',first:'',second:'',stage:'',topic:''})!==signature)return;
        if(result.exists&&result.url&&duplicateNotice&&duplicateTitle&&duplicateLink){
          duplicateTitle.textContent=`${pair.first} × ${pair.second}`;
          duplicateLink.href=result.url;
          duplicateNotice.dataset.pairingSignature=signature;
          duplicateNotice.hidden=false;
        }else if(duplicateNotice){duplicateNotice.hidden=true;}
      }catch(error){if(error.name!=='AbortError')return;}
    },450);
  };
  duplicateNotice?.querySelector('[data-duplicate-dismiss]')?.addEventListener('click',()=>{const pair=currentPairing();dismissedPairing=pair?pairingSignature(pair):'';duplicateNotice.hidden=true;});
  const selectedPeople=[null,null];
  let visionInitialized=false;
  const professionLabel=value=>value?value.charAt(0).toLocaleUpperCase()+value.slice(1):'';
  const showPortrait=(person,index,value)=>{
    const art=person.querySelector('[data-portrait-slot]');
    if(!art)return;
    const match=selectedPeople[index];
    art.replaceChildren();
    if(!value){person.dataset.visionPhoto='default';return;}
    let image=null;
    const fallback=()=>{
      if(image && !art.contains(image))return;
      person.dataset.visionPhoto='initials';
      art.replaceChildren();
      const initial=document.createElement('span');
      initial.className='collaboration-portrait-initial';
      initial.textContent=value.slice(0,1).toUpperCase();
      art.append(initial);
    };
    const imageUrl=match?.name===value?match?.image?.url:null;
    if(!imageUrl){if(index===1&&kind?.value==='podcast'){person.dataset.visionPhoto='default';return;}fallback();return;}
    person.dataset.visionPhoto='image';
    image=document.createElement('img');
    image.alt='';
    image.loading='eager';
    image.decoding='async';
    image.addEventListener('error',fallback,{once:true});
    art.append(image);
    image.src=imageUrl;
  };
  const updateVision=()=>{
    const isTwitch=kind?.value==='podcast'&&isTwitchSource();
    const isYoutube=kind?.value==='podcast'&&isYoutubeSource();
    const selected=isTwitch?{...pairCopy.podcast,roles:['FEATURED GUEST','THE STREAM'],names:['Your favourite','Twitch stream'],caption:'A conversation worth watching.',labels:['Your favorite celebrity or creator','Twitch channel or streamer']}:isYoutube?{...pairCopy.podcast,roles:['FEATURED GUEST','THE SHOW'],names:['Your favourite','YouTube show'],caption:'A conversation worth watching.',labels:['Your favorite celebrity or creator','YouTube show or channel']}:pairCopy[kind?.value]||pairCopy.artists;
    const isFight=kind?.value==='fight';
    if(vision){vision.dataset.pairType=kind?.value||'artists';}
    if(visionCaption)visionCaption.textContent=selected.caption;
    if(visionSource)visionSource.textContent=kind?.value==='podcast'?(isTwitch?'GUEST × TWITCH STREAM PREVIEW':isYoutube?'GUEST × YOUTUBE SHOW PREVIEW':'GUEST × SHOW PREVIEW'):'REPRESENTATIVE PORTRAITS';
    if(canvas){const choice=kind?.value||'artists';canvas.dataset.kind=choice;if(canvasIcon)canvasIcon.setAttribute('href',`${canvasIconBase}#${choice}`);if(canvasTitle)canvasTitle.textContent=isTwitch?'Twitch stream':canvasCopy[choice]?.[0]||canvasCopy.artists[0];if(canvasLine)canvasLine.textContent=isTwitch?'Pitch a guest on their stream.':canvasCopy[choice]?.[1]||canvasCopy.artists[1];}
    if(sourceOption)sourceOption.hidden=kind?.value!=='podcast';
    if(artistSourceOption)artistSourceOption.hidden=false;
    if(secondSourceOption)secondSourceOption.hidden=kind?.value==='podcast';
    const firstSourceLabel=page.querySelector('[data-first-source-label]');
    const secondSourceLabel=page.querySelector('[data-second-source-label]');
    if(firstSourceLabel)firstSourceLabel.textContent=isBrandSide(0)?'Find the brand on':'Find the artist on';
    if(secondSourceLabel)secondSourceLabel.textContent=isBrandSide(1)?'Find the brand on':'Find the artist on';
    [artistSource,secondSource].forEach((select,index)=>{
      if(!select)return;
      select.querySelectorAll('option[value="spotify"],option[value="apple"]').forEach(option=>{option.hidden=isBrandSide(index);option.disabled=isBrandSide(index);});
      if(isBrandSide(index)&&['spotify','apple'].includes(select.value))select.value='';
    });
    kindChoices.forEach(choice=>choice.setAttribute('aria-pressed',String(choice.dataset.kindChoice===kind?.value)));
    if(firstLabel)firstLabel.textContent=selected.labels[0];
    if(secondLabel)secondLabel.textContent=selected.labels[1];
    reasonGroups.forEach(group=>{
      const active=group.dataset.reasonGroup===kind?.value;
      group.hidden=!active;
      group.querySelectorAll('input').forEach(input=>input.disabled=!active);
      if(active){
        if(ideaLabel)ideaLabel.textContent=group.dataset.reasonPrompt;
        if(ideaInput)ideaInput.placeholder=group.dataset.reasonPlaceholder;
      }
    });
    if(isTwitch&&ideaLabel)ideaLabel.textContent='Why should this guest be on this stream?';
    if(fightShortcut)fightShortcut.setAttribute('aria-pressed',String(isFight));
    kindNotes.forEach(note=>{note.hidden=note.dataset.kindNote!==kind?.value;});
    if(debateVenue)debateVenue.hidden=kind?.value!=='debate';
    if(debateTopicSection)debateTopicSection.hidden=kind?.value!=='debate';
    if(submitLabel)submitLabel.textContent=isFight?'Suggest this fight':'Send my idea';
    if(pairLink)pairLink.textContent=isFight?'VS':'+';
    if(secondHelp)secondHelp.textContent=isTwitch?'Search Twitch channels, or type any streamer name.':isYoutube?'Search YouTube channels, or type any show name.':kind?.value==='podcast'?(isSpotifySource()?'Search Spotify shows, or type any show name.':showSource?.value==='apple'?'Search Apple Podcasts, then Spotify if no show is found. You can also type a name.':'Search Wikidata, then Spotify if no show is found. You can also type a name.'):secondSource?.value==='youtube'?'Search YouTube channels, or type a name.':isBrandSide(1)?'Search Wikidata for a brand, or type its name.':secondSource?.value==='spotify'?'Search Spotify artists, or type a name.':secondSource?.value==='apple'?'Search Apple Music artists, or type a name.':'Search Wikidata, then Spotify if no match is found. You can also type a name.';
    const professions=inputs.map((input,index)=>{
      const selected=selectedPeople[index];
      const qid=page.querySelector(`#id_${index?'second':'first'}_wikidata_id`)?.value;
      return selected?.name===input?.value.trim()&&selected?.id===qid?selected.profession||'':'';
    });
    if(firstHelp)firstHelp.textContent=professions[0]?`Public record: ${professionLabel(professions[0])}.`:artistSource?.value==='youtube'?'Search YouTube channels, or use the name you typed.':isBrandSide(0)?'Search Wikidata for a brand, or type its name.':artistSource?.value==='spotify'?'Search Spotify artists, or use the name you typed.':artistSource?.value==='apple'?'Search Apple Music artists, or use the name you typed.':'Search Wikidata, then Spotify if no match is found. You can also type a name.';
    if(page.dataset.youtubeEnabled!=='true'){
      if(firstHelp&&artistSource?.value==='youtube')firstHelp.textContent='YouTube search needs an API key. You can still type a name.';
      if(secondHelp&&(isYoutube||secondSource?.value==='youtube'))secondHelp.textContent='YouTube search needs an API key. You can still type a name.';
    }
    if(secondHelp&&professions[1])secondHelp.textContent=`Public record: ${professionLabel(professions[1])}.`;
    const firstGroup=professions[0]?selectedPeople[0]?.profession_group:'general';
    const secondGroup=professions[1]?selectedPeople[1]?.profession_group:'general';
    const topicGroup=kind?.value==='debate'&&firstGroup===secondGroup&&firstGroup!=='general'?firstGroup:'general';
    topicChoices.forEach(choice=>{choice.hidden=choice.dataset.topicGroup!==topicGroup;});
    if(topicContext)topicContext.textContent=topicGroup==='politics'?'Themes for two voices in public life. Bring your own question, too.':topicGroup==='music'?'Themes shaped by two music voices. Bring your own question, too.':topicGroup==='sports'?'Themes shaped by two sports voices. Bring your own question, too.':topicGroup==='business'?'Themes shaped by two business voices. Bring your own question, too.':'Pick a theme or bring a question of your own.';
    if(visionInitialized&&debateTopic&&topicChoices.some(choice=>choice.dataset.topicChoice===debateTopic.value.trim())&&!topicChoices.some(choice=>!choice.hidden&&choice.dataset.topicChoice===debateTopic.value.trim())){debateTopic.value='';updateTopicChoices();}
    names.forEach((person,index)=>{
      const role=person.querySelector('[data-vision-role]');
      const name=person.querySelector('[data-vision-name]');
      if(role)role.textContent=selected.roles[index];
      person.dataset.visionPortrait=selected.portraits[index];
      const value=inputs[index]?.value.trim();
      if(name)name.textContent=value||selected.names[index];
      const match=selectedPeople[index]?.name===value?selectedPeople[index]:null;
      person.dataset.artworkSource=match?.source||'';
      const sourceLink=person.querySelector('[data-vision-source-link]');
      if(sourceLink){const sourceUrl=['Spotify','Apple Music','YouTube'].includes(match?.source)?match.url:match?.image?.source_url;sourceLink.hidden=!sourceUrl;if(sourceUrl){sourceLink.href=sourceUrl;sourceLink.textContent=match.source==='Spotify'?'Spotify ↗':match.source==='Apple Music'?'Apple Music ↗':match.source==='YouTube'?'YouTube ↗':'Image: Wikimedia Commons ↗';}}
      const profession=person.querySelector('[data-vision-profession]');
      if(profession){profession.textContent=professionLabel(professions[index]);profession.hidden=!professions[index];}
      showPortrait(person,index,value);
    });
    checkExistingPairing();
    visionInitialized=true;
  };
  let previousKind=kind?.value;
  kind?.addEventListener('change',()=>{
    if(previousKind==='podcast'||kind.value==='podcast')inputs[1].value='';
    previousKind=kind.value;
    showId.value='';
    if(twitchChannelId)twitchChannelId.value='';
    if(youtubeChannelId)youtubeChannelId.value='';
    if(youtubePersonIds[1])youtubePersonIds[1].value='';
    if(portraitTokens[1])portraitTokens[1].value='';
    page.querySelector('#id_second_wikidata_id').value='';
    page.querySelector('#second-results').hidden=true;
    if(professionTokens[1])professionTokens[1].value='';
    selectedPeople[1]=null;
    // An artist stays the featured guest when moving between artist and show ideas.
    // A brand role cannot retain a music-only directory selection.
    if(isBrandSide(0)&&['spotify','apple'].includes(artistSource?.value)){
      artistSource.value='';
      page.querySelector('#id_first_wikidata_id').value='';
      if(youtubePersonIds[0])youtubePersonIds[0].value='';
      if(portraitTokens[0])portraitTokens[0].value='';
      if(professionTokens[0])professionTokens[0].value='';
      selectedPeople[0]=null;
    }
    page.querySelector('#first-results').hidden=true;
    updateVision();
  });
  [artistSource,secondSource,showSource].forEach((select)=>select?.addEventListener('change',()=>{const index=select===artistSource?0:1;page.querySelector(`#id_${index?'second':'first'}_wikidata_id`).value='';if(professionTokens[index])professionTokens[index].value='';if(portraitTokens[index])portraitTokens[index].value='';if(youtubePersonIds[index])youtubePersonIds[index].value='';if(index===1){showId.value='';if(twitchChannelId)twitchChannelId.value='';if(youtubeChannelId)youtubeChannelId.value='';}selectedPeople[index]=null;page.querySelector(`#${index?'second':'first'}-results`).hidden=true;updateVision();if(inputs[index]?.value.trim().length>=2)inputs[index].dispatchEvent(new Event('input',{bubbles:true}));}));
  kindChoices.forEach(choice=>choice.addEventListener('click',()=>{if(!kind||!choice.dataset.kindChoice)return;kind.value=choice.dataset.kindChoice;kind.dispatchEvent(new Event('change',{bubbles:true}));}));
  const updateTopicChoices=()=>topicChoices.forEach(choice=>choice.setAttribute('aria-pressed',String(choice.dataset.topicChoice===debateTopic?.value.trim())));
  topicChoices.forEach(choice=>choice.addEventListener('click',()=>{if(!debateTopic)return;debateTopic.value=choice.dataset.topicChoice;updateTopicChoices();checkExistingPairing();}));
  debateTopic?.addEventListener('input',()=>{updateTopicChoices();checkExistingPairing();});
  updateTopicChoices();
  reasonGroups.forEach(group=>group.addEventListener('change',event=>{
    if(event.target?.type!=='checkbox')return;
    if(group.querySelectorAll('input:checked').length>2)event.target.checked=false;
  }));
  fightShortcut?.addEventListener('click',()=>{if(kind){kind.value='fight';updateVision();kind.focus();}});
  inputs.forEach((input,index)=>input?.addEventListener('input',()=>{selectedPeople[index]=null;if(professionTokens[index])professionTokens[index].value='';if(portraitTokens[index])portraitTokens[index].value='';updateVision();}));
  updateVision();
  page.querySelectorAll('[data-collaboration-search]').forEach((field,index)=>{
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
      button.textContent=index===1&&kind?.value==='podcast'?`Use “${typed}” as the ${isTwitchSource()?'stream':'show'} name`:`Use “${typed}” as entered`;
      button.addEventListener('click',()=>{identity.value='';if(professionTokens[index])professionTokens[index].value='';if(portraitTokens[index])portraitTokens[index].value='';if(youtubePersonIds[index])youtubePersonIds[index].value='';if(index===1){showId.value='';if(twitchChannelId)twitchChannelId.value='';if(youtubeChannelId)youtubeChannelId.value='';}selectedPeople[index]=null;results.hidden=true;input.focus();updateVision();});
      results.append(button);
    };
    const show=(message)=>{results.replaceChildren();const p=document.createElement('p');p.textContent=message;results.append(p);addManualChoice();results.hidden=false;};
    input.setAttribute('autocomplete','off');
    input.setAttribute('aria-autocomplete','list');
    input.setAttribute('aria-controls',results.id);
    input.addEventListener('input',()=>{
      identity.value='';if(professionTokens[index])professionTokens[index].value='';if(portraitTokens[index])portraitTokens[index].value='';if(youtubePersonIds[index])youtubePersonIds[index].value='';if(index===1){showId.value='';if(twitchChannelId)twitchChannelId.value='';if(youtubeChannelId)youtubeChannelId.value='';}clearTimeout(timer);controller?.abort();
      const q=input.value.trim();
      if(q.length<2){results.hidden=true;return;}
      const isPodcast=index===1&&kind?.value==='podcast';
      const isTwitch=isPodcast&&isTwitchSource();
      const source=isPodcast?showSource?.value||'wikidata':personSource(index)?.value||'wikidata';
      const isYoutube=source==='youtube';
      const isSpotify=isPodcast&&isSpotifySource();
      if(isYoutube&&q.length<3){show('Enter at least 3 characters to search YouTube channels.');return;}
      if(isYoutube&&page.dataset.youtubeEnabled!=='true'){
        show('YouTube channel search needs a Google API key. You can still enter the name yourself.');
        const link=document.createElement('a');
        link.className='collaboration-profile-invite';
        link.href=`https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`;
        link.target='_blank';link.rel='noopener noreferrer';link.textContent='Search on YouTube ↗';
        results.append(link);
        return;
      }
      show(isTwitch?'Searching Twitch channels…':isYoutube?'Searching YouTube channels…':isSpotify?'Searching Spotify shows…':isPodcast?'Searching Wikidata shows…':source==='spotify'?'Searching Spotify artists…':source==='apple'?'Searching Apple Music artists…':'Searching public records…');
      timer=setTimeout(async()=>{
        controller=new AbortController();
        try{
          const response=await fetch(`${isTwitch?twitchEndpoint:isYoutube?youtubeEndpoint:isPodcast?podcastEndpoint:endpoint}?q=${encodeURIComponent(q)}${isTwitch||isYoutube?'':`&source=${encodeURIComponent(source)}`}${!isPodcast&&isBrandSide(index)?'&category=brand':''}`,{signal:controller.signal,headers:{Accept:'application/json'}});
          const data=await response.json();
          if(input.value.trim()!==q)return;
          if(!response.ok){show(data.error||'Search is unavailable. You can still type the name.');return;}
          results.replaceChildren();
          if(!data.results?.length){
            show(isTwitch?'No Twitch channel found. You can use the name you typed.':isYoutube?'No YouTube channel found. You can use the name you typed.':isSpotify?'No Spotify show found. You can use the name you typed.':isPodcast?'No listed show found. You can use the name you typed.':source==='spotify'?'No Spotify artist found. You can use the name you typed.':source==='apple'?'No Apple Music artist found. You can use the name you typed.':'No public-record match here yet. You can still use the name you typed.');
            if(!isPodcast){const link=document.createElement('a');link.className='collaboration-profile-invite';link.href=page.dataset.profileUrl;link.textContent='Is this you? Create your Kraftaa profile ↗';results.append(link);}
            return;
          }
          const exact=data.results.find(match=>match.name.toLocaleLowerCase()===q.toLocaleLowerCase());
          if(exact&&!isPodcast){selectedPeople[index]=exact;if(portraitTokens[index])portraitTokens[index].value=exact.portrait_token||'';updateVision();}
          data.results.forEach((match)=>{
            const button=document.createElement('button');button.type='button';
            button.dataset.source=match.source||'';
            const name=document.createElement('strong');name.textContent=match.name;
            const description=document.createElement('small');description.textContent=match.source==='Spotify'?`${match.description||'Artist'} · Spotify`:match.source==='Apple Music'?`${match.description||'Artist'} · Apple Music`:match.source==='YouTube'?`${match.description||'Channel'} · YouTube channel`:match.source==='Wikidata'?`${match.profession||match.description||'Public record'} · Wikidata`:isTwitch?`${match.creator||'Twitch channel'} · Twitch`:isPodcast?`${match.creator||'Podcast'} · Apple Podcasts`:`${match.profession||match.description||'Wikidata record'} · ${match.id}`;
            const imageUrl=isPodcast?match.artwork:match.image?.url;
            if(imageUrl){const portrait=document.createElement('img');portrait.src=imageUrl;portrait.alt='';portrait.className='collaboration-result-portrait';button.append(portrait);}
            button.append(name,description);
            button.addEventListener('click',()=>{
              input.value=match.name;
              if(isPodcast){
                if(isTwitch){if(twitchChannelId)twitchChannelId.value=match.id;showId.value='';if(youtubeChannelId)youtubeChannelId.value='';}
                else if(isYoutube){if(youtubeChannelId)youtubeChannelId.value=match.id;showId.value='';if(twitchChannelId)twitchChannelId.value='';}
                else if(match.source==='Wikidata'){identity.value=match.id;showId.value='';if(twitchChannelId)twitchChannelId.value='';if(youtubeChannelId)youtubeChannelId.value='';}
                else{showId.value=match.source==='Spotify'?'':match.id;if(twitchChannelId)twitchChannelId.value='';if(youtubeChannelId)youtubeChannelId.value='';}
                if(match.source!=='Wikidata')identity.value='';
                if(match.source==='Spotify'&&showSource)showSource.value='spotify';
                if(professionTokens[index])professionTokens[index].value='';
                if(portraitTokens[index])portraitTokens[index].value=match.portrait_token||'';
                selectedPeople[index]={name:match.name,source:match.source,url:match.url,image:match.image||{url:match.artwork}};
              }else{
                identity.value=match.source==='Wikidata'?match.id:'';
                if(portraitTokens[index])portraitTokens[index].value=match.portrait_token||'';
                if(youtubePersonIds[index])youtubePersonIds[index].value=match.source==='YouTube'?match.id:'';
                if(match.source==='Spotify'&&personSource(index))personSource(index).value='spotify';
                if(professionTokens[index])professionTokens[index].value=match.source==='Wikidata'?match.profession_token||'':'';
                selectedPeople[index]=match;
              }
              results.hidden=true;input.focus();updateVision();
            });
            results.append(button);
            if(['Spotify','Apple Music','YouTube'].includes(match.source)&&match.url){const sourceLink=document.createElement('a');sourceLink.className=match.source==='Spotify'?'collaboration-spotify-link':'collaboration-apple-link';sourceLink.href=match.url;sourceLink.target='_blank';sourceLink.rel='noopener noreferrer';sourceLink.textContent=`View on ${match.source} ↗`;results.append(sourceLink);}
          });
          addManualChoice();results.hidden=false;
        }catch(error){if(error.name!=='AbortError')show('Search is unavailable. You can still type the name.');}
      },isYoutube?600:300);
    });
    input.addEventListener('keydown',(event)=>{if(event.key==='Escape')results.hidden=true;});
    document.addEventListener('click',(event)=>{if(!field.contains(event.target))results.hidden=true;});
  });
  if(debateVenue&&debatePlatform&&debatePlatformId&&debatePlatformWikiId){
    const results=debateVenue.querySelector('.collaboration-results');
    const stageSource=debateVenue.querySelector('[data-debate-stage-source]');
    const platforms=['YouTube Live','X Spaces','Instagram Live','TikTok Live','Twitch','Facebook Live'];
    let timer,controller;
    const addChoice=(name,description,{appleId='',wikidataId='',artwork='',sourceUrl='',source=''}={})=>{
      const button=document.createElement('button');button.type='button';
      const title=document.createElement('strong');title.textContent=name;
      const detail=document.createElement('small');detail.textContent=description;
      if(artwork){const image=document.createElement('img');image.src=artwork;image.alt='';image.className='collaboration-result-portrait';button.append(image);}
      button.append(title,detail);
      button.addEventListener('click',()=>{debatePlatform.value=name;debatePlatformId.value=appleId;debatePlatformWikiId.value=wikidataId;results.hidden=true;debatePlatform.focus();checkExistingPairing();});
      results.append(button);
      if(sourceUrl){const link=document.createElement('a');link.className='collaboration-spotify-link';link.href=sourceUrl;link.target='_blank';link.rel='noopener noreferrer';link.textContent=`View on ${source} ↗`;results.append(link);}
    };
    const addHeading=(label)=>{const heading=document.createElement('p');heading.className='collaboration-debate-results-heading';heading.textContent=label;results.append(heading);};
    const showChoices=(query,places=[],shows=[],loading=false)=>{
      results.replaceChildren();
      const source=stageSource?.value||'wikidata';
      if(source==='live'){
        const matches=platforms.filter(name=>!query||name.toLowerCase().includes(query.toLowerCase()));
        if(matches.length){addHeading('Live platforms');matches.forEach(name=>addChoice(name,'Stream the debate live'));}
      }else if(source==='wikidata'&&places.length){addHeading('Events and venues · Wikidata');places.forEach(place=>addChoice(place.name,place.description||'Wikidata record',{wikidataId:place.id}));}
      else {const label=source==='apple'?'Apple Podcasts':source==='spotify'?'Spotify':'YouTube';const matches=shows.filter(show=>show.source===label);if(matches.length){addHeading(`${label} shows and channels`);matches.forEach(show=>addChoice(show.name,show.creator||label,{appleId:source==='apple'?show.id:'',artwork:show.artwork||show.image?.url||'',sourceUrl:show.url||'',source:label}));}}
      if(loading){const status=document.createElement('p');status.textContent=`Searching ${source==='wikidata'?'Wikidata events and venues':source==='live'?'live platforms':source==='apple'?'Apple Podcasts':source==='spotify'?'Spotify':'YouTube'}…`;results.append(status);}
      if(query.length>=2)addChoice(query,'Use the name you typed');
      results.hidden=false;
    };
    debatePlatform.setAttribute('aria-autocomplete','list');
    debatePlatform.setAttribute('aria-controls',results.id);
    debatePlatform.addEventListener('focus',()=>showChoices(debatePlatform.value.trim()));
    stageSource?.addEventListener('change',()=>{debatePlatformId.value='';debatePlatformWikiId.value='';debatePlatform.dispatchEvent(new Event('input',{bubbles:true}));});
    debatePlatform.addEventListener('input',()=>{
      checkExistingPairing();
      debatePlatformId.value='';debatePlatformWikiId.value='';clearTimeout(timer);controller?.abort();
      const query=debatePlatform.value.trim();showChoices(query,[],[],query.length>=2);
      if(query.length<2)return;
      timer=setTimeout(async()=>{
        const activeController=new AbortController();controller=activeController;
        const lookup=async (url,source='')=>{
          try{const response=await fetch(`${url}?q=${encodeURIComponent(query)}${source?`&source=${source}`:''}`,{signal:activeController.signal,headers:{Accept:'application/json'}});const data=await response.json();return response.ok?data.results||[]:[];}
          catch(error){return [];}
        };
        const source=stageSource?.value||'wikidata';
        const [places,appleShows,spotifyShows,youtubeShows]=await Promise.all([source==='wikidata'?lookup(debatePlaceEndpoint):Promise.resolve([]),source==='apple'?lookup(podcastEndpoint,'apple'):Promise.resolve([]),source==='spotify'?lookup(podcastEndpoint,'spotify'):Promise.resolve([]),source==='youtube'?lookup(youtubeEndpoint):Promise.resolve([])]);
        const shows=[...appleShows.map(item=>({...item,source:'Apple Podcasts'})),...spotifyShows.map(item=>({...item,source:'Spotify'})),...youtubeShows.map(item=>({...item,source:'YouTube'}))];
        if(debatePlatform.value.trim()===query&&!activeController.signal.aborted)showChoices(query,places,shows);
      },300);
    });
    debatePlatform.addEventListener('keydown',event=>{if(event.key==='Escape')results.hidden=true;});
    document.addEventListener('click',event=>{if(!debateVenue.contains(event.target))results.hidden=true;});
  }
})();
