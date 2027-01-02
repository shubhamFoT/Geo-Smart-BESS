// Only readiness is retried. Never replay a calculation automatically.
function createCloud471(base, transport, publish) {
  const labels = {
    idle:"Not checked", checking:"Checking connection", starting:"Starting cloud server",
    connected:"Connected", interrupted:"Connection interrupted",
    unavailable:"Temporarily unavailable", reconnecting:"Reconnecting"
  };
  let state="idle", flight, lastReady=-Infinity, revision="", epoch=0;
  const operations=new Set();
  let blockedUntil=0, reason="", failure="";
  function cooldown(){
    const seconds=Math.ceil((blockedUntil-Date.now())/1000);
    return seconds>0 ? Error(reason+" Retry in "+seconds+" seconds.") : null;
  }
  async function send(url,opts){
    const wait=cooldown();
    if(wait)throw wait;
    let r;
    try{
      r=await transport(url,opts);
    }catch(e){
      opts.signal.throwIfAborted();
      throw Error("Cloud unreachable. Check your network or browser access and retry.");
    }
    opts.signal.throwIfAborted();
    const challenge=r.headers.get("cf-mitigated")==="challenge" ||
      /text\/html|application\/xhtml/i.test(r.headers.get("Content-Type")||"");
    // Preserve application-level simulation queue errors.
    // These must not activate the shared infrastructure cooldown.
    if(!challenge && r.status===429 &&
       /application\/json/i.test(r.headers.get("Content-Type")||"")){
      let detail;
      try{
        detail=(await r.clone().json())?.detail;
      }catch{}
      opts.signal.throwIfAborted();
      if(typeof detail==="string" &&
         /^(?:Simulation )?queue full(?:[.!]|$)/i.test(detail.trim())){
        return r;
      }
    }
    const after=r.headers.get("Retry-After")?.trim();
    if(challenge || r.status===429 || (!r.ok && after)){
      const message=challenge?"Cloud access blocked by a browser challenge or HTML page.":
        r.status===429?"Cloud rate limit reached (HTTP 429).":"Cloud busy (HTTP "+r.status+").";
      const now=Date.now();
      const until=after && (/^\d+$/.test(after)?now+Number(after)*1000:Date.parse(after));
      const deadline=Number.isFinite(until)?until:now+10000;
      if(deadline>blockedUntil){blockedUntil=deadline;reason=message}
      throw cooldown()||Error(message+" Please retry.");
    }
    return r;
  }
  function emit(next=state,error) {
    if(error)failure=error.message;
    else if(next!==state)failure="";
    state=next;
    publish({state,detail:failure,label:labels[state],revision,busy:operations.size,
      elapsed:flight?Math.floor((performance.now()-flight.start)/1000):0});
  }
  function delay(ms,signal){
    return new Promise((resolve,reject)=>{
      const stop=()=>{clearTimeout(timer);reject(signal.reason)};
      const timer=setTimeout(()=>{signal.removeEventListener("abort",stop);resolve()},ms);
      signal.addEventListener("abort",stop,{once:true});
    });
  }
  async function probe(group){
    const signal=group.controller.signal;
    const timeout=setTimeout(()=>group.controller.abort(Error("Server startup timed out. Please retry.")),150000);
    const tick=setInterval(()=>{
      if(flight===group)emit(performance.now()-group.start>=2500?"starting":state);
    },1000);
    const read=async path=>{
      const r=await send(base+path,{cache:"no-store",signal});
      if([502,503,504].includes(r.status))return null;
      if(!r.ok)throw Error("Cloud returned HTTP "+r.status+". Please retry.");
      try{return await r.json()}
      catch{signal.throwIfAborted();throw Error("Unexpected cloud response. Please retry.")}
    };
    try{
      for(let attempt=0;attempt<9;attempt++){
        const health=await read("/health");
        const meta=health?.status==="ok" && await read("/version");
        if(meta?.api_version && meta.model_version &&
           (!health.model_version || health.model_version===meta.model_version)){
          signal.throwIfAborted();
          revision="API "+meta.api_version+" · "+meta.model_version;
          lastReady=performance.now();
          epoch++;
          emit("connected");
          return;
        }
        signal.throwIfAborted();
        if(attempt===8)throw Error("Simulation server unavailable. Retry when ready.");
        emit("starting");
        await delay(Math.min(20000,2000*2**attempt),signal);
      }
    }catch(e){
      if(flight===group)emit(group.cancelled?"idle":"unavailable",e);
      throw e;
    }finally{
      clearTimeout(timeout);clearInterval(tick);
      if(flight===group)flight=null;
    }
  }
  function ready(signal,force=false){
    if(signal?.aborted)return Promise.reject(signal.reason);
    const wait=cooldown();
    if(wait){emit("unavailable",wait);return Promise.reject(wait)}
    if(!flight&&!force&&state==="connected"&&performance.now()-lastReady<30000)return Promise.resolve();
    if(!flight){
      const g=flight={controller:new AbortController(),start:performance.now(),users:0};
      emit(["interrupted","unavailable"].includes(state)?"reconnecting":"checking");
      g.promise=probe(g);
    }
    const g=flight;
    g.users++;
    return new Promise((resolve,reject)=>{
      const stop=()=>{
        reject(signal.reason);
        if(--g.users===0&&g===flight)cancelCheck();
      };
      signal?.addEventListener("abort",stop,{once:true});
      g.promise.then(resolve,reject).finally(()=>signal?.removeEventListener("abort",stop));
    });
  }
  function cancelCheck(){
    const g=flight;
    if(!g)return;
    g.cancelled=true;
    flight=null;
    g.controller.abort(Error("Connection check cancelled. Retry to resume."));
    emit("idle");
  }
  async function request(url,opts={}){
    const polling=/\/jobs\//.test(url);
    if(!polling)await ready(opts.signal);
    opts.signal?.throwIfAborted();
    const generation=epoch, operation=new AbortController();
    // Keep caller cancellation effective during response.json() after headers arrive.
    const signal=opts.signal?AbortSignal.any([opts.signal,operation.signal]):operation.signal;
    if(!polling){operations.add(operation);emit()}
    try{
      const response=await send(url,{...opts,signal});
      if([502,503,504].includes(response.status)&&!response.headers.has("Retry-After")&&generation===epoch)
        emit("unavailable");
      return response;
    }catch(error){
      if(!signal.aborted&&generation===epoch)emit(cooldown()?"unavailable":"interrupted",error);
      throw error;
    }finally{
      if(operations.delete(operation))emit();
    }
  }
  function cancel(){
    cancelCheck();
    for(const active of operations)active.abort(Error("Live request cancelled. Run again to retry."));
  }
  emit();
  return {ready,request,cancel,get state(){return state}};
}
if(typeof module!=="undefined")module.exports=createCloud471;

function mountCloud471(root,base) {
  const button=root.querySelector(".gs-api"),notice=root.querySelector("#cloud471");
  const message=notice.querySelector("[role=status]"),clock=notice.querySelector("time");
  const cancel=notice.querySelector("[data-cancel]"),retry=notice.querySelector("[data-cloud-retry]");
  let prior="",hide;
  const cloud=createCloud471(base,window.fetch.bind(window),(info)=>{
    const {state,label,revision,busy,elapsed}=info;
    const checking=["checking","starting","reconnecting"].includes(state);
    const failed=["unavailable","interrupted"].includes(state);
    const changed=state!==prior;
    button.dataset.state=state;
    button.title=(revision||"Cloud simulation server")+" · readiness checked separately by each live tool";
    button.textContent=label;
    button.setAttribute("aria-label","Cloud engine · "+label+(checking?" · show progress":" · check connection"));
    if(changed||busy){
      clearTimeout(hide);
      notice.hidden=state==="idle";
    }
    if(changed||failed){
      message.textContent=state==="starting"?
        "Connecting to our cloud simulation engine. This platform uses Render’s free hosting tier, so the first connection may take a minute or longer. You can continue exploring demonstrations while the server starts.":
        state==="connected"?"Cloud engine connected. Live simulations are now available.":
        failed?(info.detail||label+".")+" Saved demonstrations and local tools remain available.":checking?label+"…":"";
    }
    if(state==="connected"&&!busy){
      hide=setTimeout(()=>{notice.hidden=true},5500);
    }
    clock.textContent=checking?elapsed+" s":"";
    notice.querySelector("progress").hidden=!checking;
    notice.querySelector("small").textContent=state==="connected"?revision+" · Individual services may still return errors.":"";
    cancel.hidden=!checking&&!busy;
    cancel.textContent=checking?"Cancel connection":"Cancel live requests";
    retry.hidden=!failed;
    prior=state;
  });
  retry.onclick=()=>cloud.ready(null,true).catch(()=>{});
  button.onclick=()=>{
    if(!cancel.hidden){notice.hidden=false;return}
    retry.onclick();
  };
  cancel.onclick=()=>cloud.cancel();
  return cloud;
}
