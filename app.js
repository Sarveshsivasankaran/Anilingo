'use strict';
const $ = (id) => document.getElementById(id);
const make=(tag, className, text)=>Object.assign(document.createElement(tag),{className:className||'',textContent:text||''});
const button=(cls,label,action)=>{const b=make('button',cls,label);b.type='button';b.addEventListener('click',action);return b;};
const feed=$('feed'), dialog=$('word'), savedSheet=$('saved');
let active=-1, muted=true, rate=1, session='', profileId='', reels=[], videos=[], soundButtons=[], playButtons=[], speedButtons=[], raf=0;
let profileData={words:[],clip:''}, currentWord='', resumeClip=-1, visibilityClip=-1;
const glossary=new Map();
const STORAGE='anilingo.demo.name';
const saved=()=>{try{return localStorage.getItem(STORAGE)||'';}catch{return '';}};
const persist=(name)=>{try{name?localStorage.setItem(STORAGE,name):localStorage.removeItem(STORAGE);}catch{}};
const profileKey=()=> 'anilingo.v2.'+profileId;
function loadProfile(){
 try{
  const p=JSON.parse(localStorage.getItem(profileKey())||'{}');
  return {words:Array.isArray(p.words)?[...new Set(p.words.filter(k=>glossary.has(k)))]:[],clip:typeof p.clip==='string'?p.clip:''};
 }catch{return {words:[],clip:''};}
}
function saveProfile(){try{localStorage.setItem(profileKey(),JSON.stringify(profileData));}catch{}}
function syncSaved(){ $('saved-count').textContent=profileData.words.length||''; }
function pauseForSheet(){resumeClip=videos[active]?.paused===false?active:-1;videos[active]?.pause();}
function resumeAfterSheet(){const i=resumeClip;resumeClip=-1;if(i===active)playClip(i);}
function openWord(key){
  const {t}=glossary.get(key);currentWord=key;
  $('term').textContent=t[0];$('reading').textContent=t[1];$('meaning').textContent=t[2];$('note').textContent=t[3];
  setWordButton(); pauseForSheet();dialog.showModal();
}
function setWordButton(){const on=profileData.words.includes(currentWord);$('word-save').textContent=on?'Remove from saved':'Save word';$('word-save').setAttribute('aria-pressed',on);}
function toggleWord(key){
  if(profileData.words.includes(key))profileData.words=profileData.words.filter(k=>k!==key);
  else profileData.words.push(key);
  saveProfile();syncSaved();
}
$('word-save').onclick=()=>{toggleWord(currentWord);setWordButton();};
function renderSaved(){
 const list=$('saved-list');list.replaceChildren();
 $('saved-empty').hidden=profileData.words.length>0;
 for(const key of [...profileData.words].reverse()){
  const {t,i,at}=glossary.get(key), li=make('li','saved-card'), body=make('div');
  const title=make('strong','saved-term',t[0]);title.lang='ja';
  body.append(title,make('div','saved-reading',t[1]),make('div','saved-meaning',t[2]));
  const actions=make('div','saved-actions');
  const go=button('','Open reel',()=>{resumeClip=-1;savedSheet.close();reels[i].scrollIntoView({block:'start',behavior:'instant'});select(i,at);});
  const remove=button('','Remove',()=>{toggleWord(key);renderSaved();$('saved-title').focus();});
  remove.setAttribute('aria-label','Remove '+t[0]);actions.append(go,remove);li.append(body,actions);list.append(li);
 }
}
$('saved-title').tabIndex=-1;
$('saved-open').onclick=()=>{pauseForSheet();renderSaved();savedSheet.showModal();};
function playClip(i){const v=videos[i];if(i<0||!v||!v.hasAttribute('src')||document.hidden||$('home').hidden||dialog.open||savedSheet.open)return;
 v.play().catch(()=>{if(i===active)playButtons[i].setAttribute('aria-label','Play clip');});
}
for(const sheet of [dialog,savedSheet]){
 sheet.addEventListener('close',resumeAfterSheet);
 sheet.addEventListener('click',e=>{if(e.target===sheet){const r=sheet.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)sheet.close();}});
}
function controls(i){const v=videos[i], b=playButtons[i];b.textContent=v.paused?'▶︎':'Ⅱ';b.setAttribute('aria-label',v.paused?'Play clip':'Pause clip');}
function setMute(setting){muted=setting;videos.forEach((v,i)=>{v.muted=setting;soundButtons[i].textContent=setting?'🔇':'🔊';soundButtons[i].setAttribute('aria-label',setting?'Enable Japanese audio':'Mute Japanese audio');});}
function select(i,at){
 if(i<0)return;
 if(i===active){if(at!==undefined){videos[i].currentTime=at;playClip(i);}return;}
 if(videos[active])videos[active].pause();
 active=i; videos[i].currentTime=at??0;profileData.clip=LESSONS[i].id;saveProfile();
 $('counter').textContent=String(i+1).padStart(2,'0')+' / '+String(videos.length).padStart(2,'0');
 $('prev').disabled=i===0;$('next').disabled=i===videos.length-1;
 reels.forEach((reel,idx)=>reel.setAttribute('aria-current',idx===i?'true':'false'));
 playClip(i);
}
function render(){
 LESSONS.forEach((l,i)=>{
   const reel=make('article','reel');reel.setAttribute('aria-label',l.title);
   const frame=make('div','frame');
   frame.style.setProperty('--poster','url(assets/'+l.id+'.webp)');
   const v=make('video');v.poster='assets/'+l.id+'.webp';v.loop=true;v.playsInline=true;v.preload=i===0?'auto':'metadata';v.muted=true;v.setAttribute('aria-label',l.title+' reel');
   const p=make('progress','progress');p.max=1;p.value=0;p.setAttribute('aria-label','Clip playback progress');
   const top=make('div','frame-top'), bottom=make('div','frame-bottom');
   top.append(make('span','pill',l.collection||'How Mimi Grew Up'),make('span','pill',l.original?'Original audio':'Practice dub'));
   const sound=button('icon','🔇',()=>{setMute(!muted);if(!muted){v.currentTime=0;playClip(i);}});sound.setAttribute('aria-label','Enable Japanese audio');
   const play=button('icon','▶︎',()=>v.paused?playClip(i):v.pause());play.setAttribute('aria-label','Play clip');
   const replay=button('icon','↺',()=>{v.currentTime=0;playClip(i);});replay.setAttribute('aria-label','Replay clip');
   const pace=button('icon speed','1×',()=>{rate=rate===1?0.75:1;videos.forEach(v=>v.playbackRate=rate);speedButtons.forEach(b=>{b.textContent=rate+'×';b.setAttribute('aria-pressed',rate!==1);});});pace.setAttribute('aria-label','Slow playback');pace.setAttribute('aria-pressed','false');
   bottom.append(replay,pace,play,sound);frame.append(v,p,top,bottom);
   const caption=make('div','caption'),title=make('h2','',l.title);
   const cueStack=make('div','cue-stack');
   const cueData=l.cues||[l];
   const cuePanels=cueData.map((cue,k)=>{
     const panel=make('div','cue-panel');
     const tok=make('div','tokens');tok.lang='ja';
     for(const [j,t] of cue.words.entries()){
       if(typeof t==='string'){(tok.lastElementChild||tok).append(make('span','jp-punct',t));continue;}
       const key=l.id+':'+(l.cues?k+':':'')+j;
       glossary.set(key,{i,t,at:cue.at||0});
       const b=button('token',t[0],()=>openWord(key));
       b.setAttribute('aria-label',t[0]+' — tap for meaning');const part=make('span','token-piece');part.append(b);tok.append(part);
     }
     panel.append(tok,make('p','romaji',cue.romaji),make('p','translation',cue.english));
     cueStack.append(panel);return panel;
   });
   let shown=-1;
   function updateCue(){
     let k=0;
     for(let j=1;j<cueData.length;j++)if(v.currentTime>=cueData[j].at)k=j;else break;
     if(k===shown)return;
     shown=k;cuePanels.forEach((panel,j)=>panel.classList.toggle('cue-visible',j===k));
   }
   updateCue();
   const src=make('a','source','Film & license ↗');src.href='credits.html';src.target='_blank';src.rel='noreferrer noopener';
   const error=make('div','hint','');error.setAttribute('role','status');error.hidden=true;
   caption.append(title,cueStack,src,error);
   v.addEventListener('timeupdate',()=>{p.value=v.duration?v.currentTime/v.duration:0;updateCue();});
   v.addEventListener('seeking',updateCue);
   v.addEventListener('play',()=>{if(active!==i||$('home').hidden||dialog.open||savedSheet.open||document.hidden){v.pause();return;}controls(i);});
   v.addEventListener('pause',()=>controls(i));
   v.addEventListener('error',()=>{error.hidden=false;error.textContent='The clip couldn’t load. The dialogue still works.';});
   reel.append(frame,caption);feed.append(reel);reels.push(reel);videos.push(v);soundButtons.push(sound);playButtons.push(play);speedButtons.push(pace);
 });
}
function nearest(){raf=0;if($('home').hidden)return;const top=feed.getBoundingClientRect().top;
 let best=0;for(let i=1;i<reels.length;i++)if(Math.abs(reels[i].getBoundingClientRect().top-top)<Math.abs(reels[best].getBoundingClientRect().top-top))best=i;select(best);}
function move(i){if(i<0||i>=reels.length)return;reels[i].scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});}
feed.addEventListener('scroll',()=>{if(!raf)raf=requestAnimationFrame(nearest);},{passive:true});
feed.addEventListener('keydown',e=>{if(['ArrowDown','ArrowUp','PageDown','PageUp'].includes(e.key)){e.preventDefault();move(active+(['ArrowDown','PageDown'].includes(e.key)?1:-1));}});
$('prev').onclick=()=>move(active-1);$('next').onclick=()=>move(active+1);
function enter(name,remember){
 session=name;profileId=remember?'name:'+name.normalize('NFKC').toLowerCase():'guest';
 if(remember)persist(name);
 profileData=loadProfile();syncSaved();
 $('login').hidden=true;$('home').hidden=false;
 $('profile').title='Switch profile ('+session+')';$('profile').textContent=Array.from(name)[0].toUpperCase();
 $('home').setAttribute('aria-label','Anilingo reels for '+session);
 const i=Math.max(0,LESSONS.findIndex(l=>l.id===profileData.clip));
 feed.scrollTop=feed.scrollTop+reels[i].getBoundingClientRect().top-feed.getBoundingClientRect().top;
 select(i);$('home').scrollTop=0;
}
$('login-form').addEventListener('submit',e=>{e.preventDefault();const input=$('nickname');const name=input.value.trim();if(name)enter(name,true);else{input.setCustomValidity('Enter a nickname or continue as guest.');input.reportValidity();}});
$('nickname').addEventListener('input',e=>e.target.setCustomValidity(''));
$('guest').onclick=()=>enter('Guest',false);
$('profile').onclick=()=>{videos.forEach(v=>v.pause());active=-1;persist('');setMute(true);$('home').hidden=true;$('login').hidden=false;$('nickname').focus();};
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){visibilityClip=videos[active]?.paused===false?active:-1;videos[active]?.pause();}
 else {const i=visibilityClip;visibilityClip=-1;if(i===active)playClip(i);}
});
function startMedia(){
 videos.forEach((v,i)=>v.src='assets/'+LESSONS[i].id+'.mp4');
 playClip(active);
}
render();
if('serviceWorker' in navigator && (location.protocol==='https:'||location.hostname==='localhost'||location.hostname==='127.0.0.1')){
 const sw=navigator.serviceWorker;
 const firstCache=new Promise(resolve=>{
   if(sw.controller){resolve();return;}
   const timer=setTimeout(resolve,2500);
   sw.addEventListener('controllerchange',()=>{clearTimeout(timer);resolve();},{once:true});
 });
 const registration=sw.register('sw.js').catch(()=>{});
 Promise.race([firstCache,registration.then(r=>r?firstCache:undefined)]).then(startMedia);
}else startMedia();
if(saved())enter(saved(),true);

