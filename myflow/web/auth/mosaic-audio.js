// Shared across the homepage, sign-in page and builder. Preference and playback are independent.
function saved(key) {
  try {return (localStorage.getItem(key) ?? (localStorage.getItem('myflow-sound-v1') === 'off' ? 'false' : null))!=='false'}
  catch {return true}
}
export function makeSounds({key='myflow.audio',enabled=saved(key),welcome=true,onState=()=>{}}={}) {
  const supported=Boolean(window.AudioContext||window.webkitAudioContext);
  let disposed=false, cueNumber=0;
  let ctx=null, ready=false, active=enabled, paperTime=-Infinity, lastTick=-Infinity, seq=0;
  const requests=new Map(), voices=new Set(), events=new AbortController();
  const report=()=>onState({enabled:active,ready,supported});
  const stop=(v,fade=.018)=>{
    if(!ctx)return;
    const t=ctx.currentTime;
    v.gain.gain.cancelScheduledValues(t);
    v.gain.gain.setTargetAtTime(0,t,fade/4);v.node.stop(t+fade);
  };
  function hush(){seq++;voices.forEach(v=>stop(v));paperTime=-Infinity}
  function prepare(){
    if(disposed||!active||document.hidden)return;
    try{
      if(!ctx){
        const C=window.AudioContext||window.webkitAudioContext;
        if(!C)return;
        ctx=new C();
        ctx.onstatechange=()=>{if(disposed)return;ready=ctx?.state==='running';report()};
        for(const name of ['paper','click','pop']){
          const file=new URL('./sfx/'+name+'.wav',import.meta.url);
          requests.set(name,fetch(file).then(r=>{if(!r.ok)throw Error('unavailable effect');return r.arrayBuffer()}).then(a=>ctx.decodeAudioData(a)).catch(()=>null));
        }
      }
      if(ctx.state!=='running')ctx.resume().catch(()=>{});
      ready=ctx.state==='running';report();
    }catch{ready=false;report()}
  }
  async function cue(kind='press',direction=1){
    if(disposed||!active||document.hidden)return;
    const at=performance.now();
    const turn=kind==='page'||kind==='tab';
    if(!turn&&at-paperTime<260)return;
    if(kind==='tick'&&at-lastTick<85)return;
    if(kind==='tick')lastTick=at;
    if(turn){hush();paperTime=at}
    const sounds={
      page:['paper',.78,direction<0 ? .965 : 1.04],
      tab:['paper',.5,1.39],press:['click',.46,1.04],open:['click',.52,.84],
      close:['click',.4,1.22],tick:['click',.27,1.42],reset:['pop',.28,.82],
      welcome:['pop',.22,1.03],select:['pop',.34,1.18],result:['pop',.44,1.01]
    };
    if(!Object.hasOwn(sounds,kind))return;
    const id=++cueNumber;
    const [name,volume,rate]=sounds[kind];
    const ticket=seq;
    prepare();
    if(!ctx)return;
    const buffer=await requests.get(name);
    if(ctx.state!=='running'&&kind!=='welcome')await new Promise(r=>setTimeout(r,35));
    if((kind==='welcome'&&id!==cueNumber)||disposed||!active||ticket!==seq||document.hidden||!buffer||ctx.state!=='running'||performance.now()-at>280)return;
    if(voices.size>=3)stop(voices.values().next().value);
    const node=ctx.createBufferSource(),gain=ctx.createGain();
    const voice={node,gain};
    node.buffer=buffer;
    node.playbackRate.value=rate;
    gain.gain.value=volume;
    node.connect(gain);gain.connect(ctx.destination);
    voices.add(voice);
    node.onended=()=>{voices.delete(voice);node.disconnect();gain.disconnect()};
    node.start();
  }
  for(const event of ['pointerdown','keydown','touchend','click']) document.addEventListener(event,e=>{
    if(!e.isTrusted||e.target.closest?.('[data-sound-switch]'))return;
    if(!ready)prepare()
  },{passive:true,capture:true,signal:events.signal});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)hush()},{signal:events.signal});
  function change(value,save=true){
    active=Boolean(value);
    if(save)try{localStorage.setItem(key,String(active))}catch{}
    if(!active)hush();
    else {prepare();if(save)void cue('select').catch(()=>{})}
    report()
  }
  window.addEventListener('storage',e=>{if(e.key===key)change(e.newValue!=='false',false)},{signal:events.signal});
  prepare();report();
  if(welcome&&performance.getEntriesByType("navigation")[0]?.type === "navigate" &&active&&ready)void cue('welcome').catch(()=>{});
  return {cue,hush,prepare,get enabled(){return active},get ready(){return ready},
    enable(value){change(value)},
    destroy(){disposed=true;events.abort();hush();ctx?.close().catch(()=>{});requests.clear()}
  }
}
export function mountSoundSwitch(button,options={}){
  const label=button.querySelector('[data-sound-label],span');
  const api=makeSounds({...options,onState(state){
    const {enabled,ready,supported}=state;
    const text=supported ? (enabled?'Sound on':'Sound off') : 'Sound unavailable';
    button.disabled=!supported;
    button.setAttribute('aria-pressed',String(enabled&&supported));
    button.setAttribute('aria-label',text);
    button.dataset.waiting=String(enabled&&!ready&&supported);
    button.title=!supported ? text : !enabled ? 'Turn on sound effects' :
      ready ? 'Mute sound effects' : 'Sound is on. Playback may need a first tap or keypress. Click to mute.';
    if(label)label.textContent=text;
    options.onState?.(state);
  }});
  const toggle=()=>api.enable(!api.enabled);
  button.addEventListener('click',toggle);
  const cleanup=api.destroy;
  api.destroy=()=>{button.removeEventListener('click',toggle);cleanup()};
  return api;
}
