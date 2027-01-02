import {attach,document47} from "./export47.mjs";
import {layout} from "./strategy471.mjs";
import {scenario,privateInput,cases47,roof} from "./campus47.mjs";
const read=async name=>{
  const r=await fetch(new URL(name+".json",import.meta.url));
  if(!r.ok)throw Error("Local file unavailable");
  return r.json();
};
const sites={iitgn:"IIT Gandhinagar · institutional evidence",north:"DU North · partial evidence",
  building:"FoT building · illustrative pilot",pune:"IISER Pune · climate template",
  mumbai:"IIT Bombay · climate template",jaipur:"Jaipur · climate template",kochi:"Kochi · climate template"};
const steps=["Institution","Climate & load","Assets","Consumption","Solar","Storage & grid","Economics","Plan & evidence"];
const fmt=n=>typeof n==="number"?n.toLocaleString("en-IN",{maximumFractionDigits:2}):n??"—";
const table=(headers,rows)=>`<div class="scroll" tabindex="0"><table><thead><tr>${headers.map(x=>`<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map((x,i)=>i?`<td>${fmt(x)}</td>`:`<th scope="row">${fmt(x)}</th>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const options=(items,key)=>Object.entries(items).map(([k,v])=>`<option value="${k}" ${k==key?"selected":""}>${v.label??v}</option>`).join("");
export async function mount(root,initial){
  root.innerHTML='<section>Opening campus library…</section>';
  const [data,geo,hw,sources,prior]=await Promise.all(["data","geography47","hardware47","../evidence/sources","../evidence/campus47"].map(read));
  const refs=[...sources,...prior].filter(x=>["nirf","solar","allocation","spel","cea","archive","era5","pvlib","fot-building","drc","du-reference","north","local-hardware_catalog"].includes(x.id));
  let step=0,s,result,worker,version=0,message,origin;
  const $=selector=>root.querySelector(selector);
  function invalidate(){
    version++;
    worker?.terminate();worker=null;result=null;
    message="Inputs changed. Run the study to update all results.";
  }
  const [,requested,section]=location.hash.split("/");
  const storageKey=id=>"gs47.public."+id;
  function remember(){
    if(!s.private)try{
      sessionStorage.setItem(storageKey(s.id),JSON.stringify([s.panel,s.azimuth,s.pack]));
    }catch{}
  }
  function route(){
    const header=root.previousElementSibling;
    if(header?.querySelector("#live471")){
      header.querySelector("#live471").href="#campus/"+s.id+"/live";
      header.querySelector("#simpleLink471").href="#campus/"+s.id+"/describe";
    }
    if(root.isConnected && location.hash.split("/")[0]==="#campus" && location.hash!=="#campus/"+s.id+"/"+(step+1))
      history.replaceState(null,"","#campus/"+s.id+"/"+(step+1));
  }
  async function select(id,reset=false){
    invalidate();
    const request=version;
    s=scenario(data,id);
    route();
    if(initial?.id===id&&!reset){
      try{
        s=layout(initial,hw,initial.panel);
        message="Planner inputs copied. Run locally for audit results. Audit changes stay in this workspace.";
      }catch{message="Roof inputs need review. Showing the default draft without results.";}
      initial=null;render();return;
    }
    try{
      if(reset)sessionStorage.removeItem(storageKey(id));
      const [panel,azimuth,pack]=JSON.parse(sessionStorage.getItem(storageKey(id))||"[]");
      if(Object.hasOwn(hw.panels,panel)&&[90,180,270].includes(azimuth)&&Object.hasOwn(hw.batteries,pack)
         && (panel!==s.panel||azimuth!==s.azimuth||pack!==s.pack)){
        Object.assign(s,{panel,azimuth,pack});
        message="Restored public hardware preferences. Run locally to calculate. Other inputs reset.";
        render();return;
      }
    }catch{}
    const demo=["building","north","iitgn"].includes(id);
    message=demo?"Loading precomputed study…":"Identical building template · run locally to compare climates.";
    render();
    if(!demo)return;
    try{
      const loaded=await read("demo47-"+id);
      if(request!==version)return;
      result=loaded;origin="Precomputed · calendar 2025";message="";
    }catch{if(request!==version)return;message="Saved study unavailable. Run locally or reset to retry."}
    render();
  }
  function simulate(){
    invalidate();const request=version;
    worker=new Worker(new URL("./worker47.mjs",import.meta.url),{type:"module"});
    message="Running hourly studies in this browser…";render();
    worker.onmessage=({data})=>{
      if(request!==version)return;
      worker.terminate();worker=null;
      result=data.result;message=data.error??"";origin="New browser simulation"+(s.private?" · private · exports disabled":"");
      render();
    };
    worker.onerror=()=>{if(request===version){invalidate();message="Calculation interrupted. Check input and retry.";render();}};
    worker.postMessage({s,geo:geo[s.climate],hw});
  }
  function render(){
    const c=s.campus,g=geo[s.climate],r=result?.rows;
    const fields=[];
    function input(obj,key,label,list){
      const i=fields.push([obj,key])-1;
      return `<label>${label}${list?`<select data-field="${i}">${options(list,obj[key])}</select>`:
        `<input data-field="${i}" type="number" min="0" step="any" value="${obj[key]??""}">`}</label>`;
    }
    const zone=(b,i)=>{
      const z=s.roofs[i];
      return `<details><summary>${b.name} · account ${b.account}</summary><div class="fields">${[
        input(b,"existing","Existing PV · kWp"),input(b,"extra","Additional · kWp"),
        input(z,"gross","Gross m² · blank unknown"),input(z,"usable","Usable fraction"),
        input(z,"clearance","Access m²"),input(z,"footprint","Existing m² · blank estimate"),
        input(z,"packing","Packing fraction"),input(z,"shade","AC shade loss fraction"),
        input(z,"structure","Structure",{unknown:"Unknown",approved:"Cleared by user",blocked:"Blocked"}),
        input(b,"capacity","Proposed storage · kWh"),input(b,"power","Inverter · kW"),input(b,"reserve","Reserve fraction"),
        input(b,"start","Opens · hour"),input(b,"end","Closes · hour"),input(b,"occupancy","Occupancy fraction"),
        ...["lighting","hvac","fans","plugs","lab","critical"].map(k=>input(b,k,k+" kW per building"))
      ].join("")}</div></details>`;
    };
    const overview=r?`<div class="stats">${[["Demand · MWh",r.A.demand/1000],["Grid · MWh",r.A.grid/1000],["Peak · kW",r.A.peak],["Existing PV · kWp",c.nodes.reduce((v,b)=>v+b.existing,0)]].map(([k,v])=>`<div>${k}<strong>${fmt(v)}</strong></div>`).join("")}</div>`:"";
    const flow=r?table(["Study","Load MWh","Saved MWh","Shift MWh","Grid MWh","Peak kW"],Object.values(r).map(x=>[x.id+" · "+cases47[x.id],x.demand/1000,x.totals.saved/1000,x.shift/1000,x.grid/1000,x.peak])):"";
    const views=[
      ()=>`<p>How much electricity can the campus avoid buying before it invests in another rooftop or battery?</p>${overview}
      <p class="note47">${s.id==="iitgn"?"500 kWp already feeds the campus grid. The 120 kWp hostel array cannot cover the historical example’s 531 kW load at 85 kW output. Reaching 722 kW assumes another 900 kWp.":s.id==="north"?"Independent DU accounts stay separate. Building loads are synthetic. Daulat Ram’s historical PV record does not establish today’s contract.":s.id==="building"?"One proposed FoT building with synthetic zones. No hostels or private residences.":"Only the weather changes across illustrative templates. No institutional meter or asset claims."}</p>
      <p>Start with installed assets. Compare conservation and scheduling before checking expansion, storage and grid costs. All dispatch is simulated.</p>`,
      ()=>`<p>${g.source} · ${g.lat}° N, ${g.lon}° E · ${g.zone} · 2025 IST. Grid weather, no rooftop station. Humidity and precipitation unavailable.</p>
        ${table(["Month","GHI kWh/m²","Low °C","High °C","Wind m/s","Hours ≥40°C"],g.months.map((m,i)=>[i+1,m.ghiKWhM2,m.minC,m.maxC,m.meanWindMS,m.hotHours]))}
        <p>Heat increases cooling demand and can limit charging. Compare monsoon irradiance with winter before sizing.</p>${flow}
        ${s.id==="iitgn"?"<p>Reported AY 2024–25 consumption was 15.965 GWh. The original calendar-year model gives 11.708 GWh. Meter boundaries and dates remain unresolved.</p>":""}`,
      ()=>`<p>Existing storage unknown. Proposed packs and roofs are hypotheses. Area excludes access and the existing footprint. Change placement by reallocating additional kWp between permitted groups.</p>
        ${c.nodes.map(zone).join("")}<div id="roof47"></div>`,
      ()=>`<p>Closed-room savings are synthetic. Identical low assumptions yield 11.20 MWh at IITGN and 11.25 MWh at DU North. Shift one eligible teaching plug service to the permitted hour nearest noon. No service reduction.</p>
        <div class="fields">${input(c,"idle","Idle fraction") }${input(c,"recovery","Recoverable fraction")}
        ${s.tasks.map(t=>[input(t,"kWh","Weekday task kWh"),input(t,"kW","Task limit kW"),input(t,"earliest","Earliest hour"),input(t,"deadline","Finish by"),input(t,"critical","Service",{false:"Flexible",true:"Protected"})].join("")).join("")}</div>
        <details><summary>Timetable exceptions · comma separated</summary>${["holidays","exams","events","vacation"].map(k=>`<label>${k} · ${k==="vacation"?"month numbers":"MM-DD"}<input data-calendar="${k}" value="${c[k].join(",")}"></label>`).join("")}</details>
        <details><summary>Private inputs · memory only</summary><p>JSON array of zones with numeric node index, equipment in kW, start, end, occupancy or meter (8,760 gross hourly kWh). Meter loads are protected. Reset to clear.</p><input aria-label="Private zone JSON" type="file" accept=".json" id="private47"></details>
        ${r?table(["Scenario","Idle","Recovery","Saved kWh","Relative savings"],result.sensitivity.map(x=>[x.label,x.idle,x.recovery,x.kWh,`<span class="scale47" style="width:${Math.min(100,100*x.kWh/Math.max(1,...result.sensitivity.map(v=>v.kWh)))}%"></span>`])):""}${flow}`,
      ()=>`<div class="fields">${input(s,"panel","Proposal",hw.panels)}${input(s,"azimuth","Orientation",{90:"East",180:"South",270:"West"})}</div><p>${g.tilt}° tilt · 96.5% nominal inverter · zero rear gain. TOPCon uses the catalogue’s bifacial module. Area includes layout allowance. No measured roof means feasibility is unknown.</p>
        ${r?table(["Basis","Panel","kWp","Added kWh","kWh/kWp","kWh/layout m²","Heat Δ kWh","Site NPV ₹"],result.panels.map(x=>[x.basis,x.key,x.kwp,x.generation,x.specific,x.perLayoutM2,x.thermalKWh,x.excluded??x.npv]))+table(["Group","Minimum gross m²","Capacity kWp","Survey"],r.E.roofs.filter(x=>x.extra).map(x=>[x.name,x.minimum,x.limit,x.status])):""}`,
      ()=>`<div class="fields">${input(s,"pack","Chemistry",hw.batteries)}${input(c,"exportLimit","Export cap kW/account") }${input(s.policy,"mode","Illustrative settlement",{none:"No credit",billing:"Net billing",net:"Monthly net energy"})}${input(s.policy,"credit","Net billing ₹/kWh")}${input(c,"rate","Import ₹/kWh")}${input(c,"demand","Peak ₹/kVA-month")}${input(s.policy,"peakAdder","18–22 surcharge ₹/kWh")}</div>
        <p>Eligibility unknown. Base energy offsets expire monthly. Shared PV already serves loads behind each account. No energy transfers between meters.</p>
        ${r?table(["Study","PV kWh","Local","Shared","Charge","Discharge","Battery loss","Network loss","Export","Spill","Reverse hours","AC flags"],Object.values(r).map(x=>[x.id,x.pv,x.totals.local,x.totals.shared,x.charge,x.discharge,x.conversion,x.loss,x.export,x.spill,x.reverse,x.flags]))+
        table(["Central storage","Throughput kWh","Peak °C","Fade/yr","Δ NPV ₹"],result.chemistry.map(x=>[x.pack,x.discharge,x.hot,x.wear,x.incrementalNPV]))+`<p>H vs E · ${fmt(r.H.peakReduction)} kW · ${r.H.diagnosis}. J vs G isolates coordination with distributed assets.</p>`:""}`,
      ()=>`<div class="fields">${input(c,"controls","Controls ₹")}${input(c,"networkCost","Network ₹")}</div>
        <p>Common illustrative costs. Repeated year for 11 years at 8% real discount and 1% annual O&amp;M. Import emissions use the CEA FY 2023–24 average 0.727 kg CO₂/kWh. No marginal or export claims.</p>
        ${r?table(["Case","Bill ₹","Peak ₹","Credit ₹","Capital ₹","NPV ₹","No credit ₹","vs","Δ NPV ₹","Avoided t CO₂","Screen"],Object.values(r).map(x=>[x.id+" · "+cases47[x.id],x.bill,x.demandCharge,x.revenue,x.capex,x.npv,x.noCreditNPV,x.against,x.incrementalNPV,x.avoidedKg/1000,x.ok?"Pass":"Review"])):""}`,
      ()=>`<p>1. Confirm accounts and measure idle circuits. 2. Trial schedule changes with staff approval. 3. Survey roof area and structure. 4. Verify tariffs, protection and quotations before investment.</p>
        ${r?`<p class="note47">Highest modelled NPV among passing electrical screens · ${cases47[Object.values(r).filter(x=>x.ok).sort((a,b)=>b.npv-a.npv)[0]?.id]??"none"}. Roof feasibility remains subject to survey. Central storage adds ₹${fmt(r.H.incrementalNPV)} against the same PV proposal.</p>`:""}
        <button data-gs-route="evidence">Research &amp; Evidence</button><div id="exports47"></div>`
    ];
    root.innerHTML=`<section><h2>Campus planning study</h2>
      <label>Institution or climate<select id="site47">${options(sites,s.id)}</select></label>
      <nav aria-label="Campus study">${steps.map((name,i)=>`<button data-step="${i}" ${i===step?'aria-current="step"':""}>${i+1} · ${name}</button>`).join("")}</nav>
      <p role="status" id="status47"></p>
      <h3 tabindex="-1">${steps[step]}</h3>${views[step]()}
      <div class="actions"><button class="primary47" id="run47">${worker?"Cancel study":"Run locally"}</button>
      <button id="reset47">Reset configuration</button>${step<7?`<button data-step="${step+1}">Next · ${steps[step+1]} →</button>`:""}</div></section>`;
    $("#status47").textContent=message||origin;
    if(r&&step===7&&!s.private)attach($("#exports47"),document47(result,origin,refs,hw));
    if(r&&step===1){
      const detail=document.createElement("details");
      detail.innerHTML='<summary>Hourly ledger · 2025 IST</summary><label>Scenario<select id="case47">'+options({A:cases47.A,E:cases47.E,I:cases47.I},"A")+'</select></label><label>Day<select id="day47">'+options({9:"10 Jan · weekday",10:"11 Jan · Saturday",134:"15 May · summer",217:"6 Aug · monsoon",305:"2 Nov · weekend"},9)+'</select></label><div></div>';
      $(".actions").before(detail);
      detail.onchange=()=>{
        const rows=result.samples[$("#case47").value], day=Number($("#day47").value);
        detail.lastElementChild.innerHTML=table(["Hour",...Object.keys(rows[day*24])],Array.from({length:24},(_,h)=>[h,...Object.values(rows[day*24+h])]));
      };
      detail.onchange();
    }
    if(r&&step===4){
      const valid=result.panels.filter(x=>x.ok);
      for(const basis of ["kWp","roof","budget"]){
        const group=valid.filter(x=>x.basis===basis);
        if(group.length<2)continue;
        const best=key=>group.slice().sort((a,b)=>b[key]-a[key])[0].key;
        $(".actions").insertAdjacentHTML("beforebegin",`<p>Equal ${basis} · generation leader ${best("generation")} · NPV leader ${best("npv")}</p>`);
      }
      $(".actions").insertAdjacentHTML("beforebegin","<p>Specific yield responds to cell temperature and mounting. A smaller layout can fit more kWp, while higher installed cost can lower NPV. Monthly profiles and technical assumptions are in the report.</p>");
    }
    $("#site47").onchange=e=>{step=0;select(e.target.value)};
    $("#reset47").onclick=()=>select(s.id,true);
    $("#run47").onclick=()=>{if(worker){invalidate();message="Cancelled. Run locally to retry.";render();}else simulate()};
    root.querySelectorAll("[data-step]").forEach(el=>el.onclick=()=>{
      step=Number(el.dataset.step);route();render();$("h3").focus();
    });
    function edited(){
      invalidate();$("#status47").textContent=message;
      $("#run47").textContent="Run locally";
      root.querySelectorAll(".scroll,.stats,.note47").forEach(el=>el.remove());
      if($("#roof47")){
        try{$("#roof47").textContent=c.nodes.map((b,i)=>b.extra?b.name+" · "+Math.ceil(roof(b,s.roofs[i],hw.panels[s.panel]).minimum)+" m² minimum":"").filter(Boolean).join(" / ")}
        catch(e){$("#roof47").textContent=e.message}
      }
    }
    root.querySelectorAll("[data-field]").forEach(el=>el.oninput=()=>{
      const [obj,key]=fields[el.dataset.field];
      obj[key]=key==="critical"?el.value==="true":el.type==="number"||key==="azimuth"?el.value===""?null:Number(el.value):el.value;
      remember();edited();
    });
    root.querySelectorAll("[data-calendar]").forEach(el=>el.oninput=()=>{
      const key=el.dataset.calendar;
      c[key]=el.value.replace(/[^0-9,-]/g,"").split(",").filter(Boolean).map(x=>key==="vacation"?Number(x):x);
      edited();
    });
    if($("#private47"))$("#private47").onchange=async e=>{
      const file=e.target.files[0];if(!file)return;
      edited();const request=version;
      try{
        if(file.size>4000000)throw Error();
        const rows=JSON.parse(await file.text());
        if(request!==version)return;
        s=privateInput(s,rows);message="Private draft · reset to clear. Export disabled.";
      }catch{if(request!==version)return;message="Invalid zone JSON. Check scope and hourly length."}
      render();
    };
  }
  step=Number(section||1)-1;
  await select(Object.hasOwn(sites,requested)?requested:"iitgn");
  return invalidate;
}
