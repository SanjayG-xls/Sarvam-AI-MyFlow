// No local balance persistence or refill. Mount after server auth. Destroy on logout.
// Pass an existing authenticated API reader that returns the current JSON snapshot.
// Call meter.refresh() after a reservation, completion, denial, or cancellation.
export function mountCreditMeter({read, render, onExpired=()=>{}}) {
  const events=new AbortController();
  let generation=0, closed=false, timer, until=0, snapshot=null, controller;
  function display() {
    clearTimeout(timer);
    if(closed||!snapshot)return;
    const seconds=Math.ceil((until-performance.now())/1000);
    if(seconds<=0){void refresh();return}
    const h=Math.floor(seconds/3600),m=Math.floor(seconds/60)%60,s=seconds%60;
    render({state:'ready',remaining:snapshot.remaining,limit:snapshot.limit,
      seconds,nextRefillAt:snapshot.next_refill_at,
      countdown:[h,m,s].map(n=>String(n).padStart(2,'0')).join(':')});
    if(!document.hidden)timer=setTimeout(display,1000);
  }
  async function refresh(){
    if(closed)return;
    clearTimeout(timer);
    const ticket=++generation;
    controller?.abort();
    controller=new AbortController();
    if(!snapshot||until<=performance.now())render({state:'checking'});
    try{
      const data=await read(controller.signal);
      if(closed||ticket!==generation)return;
      const ms=Date.parse(data.next_refill_at)-Date.parse(data.server_now);
      if(!Number.isFinite(ms)||ms<=0||ms>28800001||data.limit!==25||
         !Number.isInteger(data.remaining)||data.remaining<0||data.remaining>data.limit)
        throw Error('Invalid credit snapshot');
      snapshot=data;
      until=performance.now()+ms;
      display();
    }catch(error){
      if(closed||ticket!==generation)return;
      snapshot=null;
      if(error?.status===401){destroy();onExpired();return}
      render({state:'unavailable'}); // supply a manual Retry control
    }
  }
  function destroy(){
    closed=true;generation++;controller?.abort();events.abort();clearTimeout(timer);snapshot=null;
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden)clearTimeout(timer);else void refresh();
  },{signal:events.signal});
  window.addEventListener('pageshow',e=>{if(e.persisted)void refresh()},{signal:events.signal});
  void refresh();
  return {refresh,destroy};
}
