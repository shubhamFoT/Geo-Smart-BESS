import {scenario,cases47} from "./campus47.mjs";
import {layout,technologies} from "./strategy471.mjs";

const sites={iitgn:"IIT Gandhinagar",north:"University of Delhi · North Campus",building:"Faculty of Technology · University of Delhi",
  jaipur:"Jaipur · example building",kochi:"Kochi · example building",pune:"Pune · example building",mumbai:"Mumbai · example building"};
import {library as read,climateSummary} from "./climate471.mjs";
const fmt=(n,digits=1)=>n.toLocaleString("en-IN",{maximumFractionDigits:digits});
const money=n=>n<0?"−"+money(-n):Math.abs(n)>=1e7?"₹"+fmt(n/1e7,2)+" crore":Math.abs(n)>=1e5?"₹"+fmt(n/1e5,2)+" lakh":"₹"+fmt(n,0);
const options=(items,v)=>Object.entries(items).map(([id,n])=>`<option value="${id}" ${id==v?"selected":""}>${n.label??n}</option>`).join("");
const total=(list,key)=>list.reduce((a,b)=>a+b[key],0);
const demo=id=>["iitgn","north","building"].includes(id);
let draft;
// Copy only the current public form. Private audit uploads never flow back.
export function auditDraft(id){
 if(draft?.s.id!==id || draft.source==="Saved demonstration · 2025")return null;
 return structuredClone(draft.s);
}
function chart(rows,h){
  const groups=[["served","Demand","#173d68"],["generated","Solar","#b06900"],["imported","Grid purchases","#007566"]];
  const top=Math.ceil(Math.max(1,...rows.flatMap(x=>groups.map(([k])=>x[k]))));
  const px=i=>40+19*i,py=n=>147-120*n/top;
  return `<svg viewBox="0 0 500 174" role="img" aria-label="Hourly demand, solar generation and grid purchases. Use the hour slider for exact values.">
    ${[0,.5,1].map(t=>`<path d="M40 ${py(t*top)}H478" stroke="#d4e0e8"/><text x="36" text-anchor="end" y="${py(t*top)+4}">${Math.round(t*top)}</text>`).join("")}
    ${[0,4,8,12,16,20,23].map(i=>`<text x="${px(i)}" y="166" text-anchor="middle">${i}h</text>`).join("")}
    <path d="M${px(h)} 16V148" stroke="#6c8094" stroke-dasharray="4 3"/>
    ${groups.map(([k,label,color],j)=>`<polyline fill="none" stroke="${color}" stroke-width="2.7" stroke-dasharray="${j===2?'5 3':'none'}" points="${rows.map((v,i)=>px(i)+','+py(v[k])).join(' ')}"/>
    ${rows.map((v,i)=>`<circle fill="${color}" cx="${px(i)}" cy="${py(v[k])}" r="${h===i?4:2}"><title>${i}:00 · ${label} ${fmt(v[k])} kW</title></circle>`).join("")}`).join("")}</svg>
    <div class="legend471">${groups.map(([k,label,color])=>`<span style="color:${color}">${label} · ${fmt(rows[h][k])} kW</span>`).join("")}</div>`;
}
function flowView(rows,h,s){
 const v=rows[h],hostel=s.campus.nodes.some(b=>b.kind==="Hostels");
 const metric=(label,value)=>`<div><span>${label}</span><b>${fmt(value)} kW</b></div>`;
 return `<div class="diagram471">
   ${metric("Rooftop solar",v.generated)}
   <span aria-hidden="true">→</span>
   ${metric("Used at source",v.local)}
   <span aria-hidden="true">+</span>
   ${metric("Shared on site",v.shared)}
 </div>
 <p>${hostel?`Hostels use <b>${fmt(v.hostel)} kW</b> and generate ${fmt(v.hostelPV)} kW. `:""}Academic spaces use <b>${fmt(v.academic)} kW</b>. ${s.id==="north"?"Nine accounts are modelled separately. Solar cannot cross their boundaries.":s.id==="iitgn"?"Solar already feeds the campus grid. The model assumes one shared account.":"This example covers one building only."}</p>
 <div class="chart471">${chart(rows,h)}</div>
 <p>Surplus after local use · ${fmt(Math.max(0,v.generated-v.local))} kW. Sharing is part of this surplus. Battery input / output · ${fmt(v.charge)} / ${fmt(v.discharge)} kW. Grid export · ${fmt(v.exported)} kW. Curtailed · ${fmt(v.curtailed)} kW.</p>`;
}
const metric=(label,value,note)=>`<div class="measure471"><span>${label}</span><strong>${value}</strong>${note}</div>`;
function strategyView(plan,hw){
 const {best:r,inputs:s,panels,storageDelta}=plan;
 if(!r)return "<h2>Review the network assumptions</h2><p>No proposal cleared all electrical and storage checks.</p>";
 const battery=r.storageCost>0.01;
 const roofs=r.roofs.filter(z=>z.extra);
 const utilization=roofs.map(z=>z.name+" "+(z.limit==null?"needs ≥"+fmt(Math.ceil(z.minimum),0)+" m²":fmt(100*z.extra/z.limit)+"% of available capacity"));
 const ratio=r.pv?100*(r.totals.local+r.totals.shared)/r.pv:0;
 const net=r.savings-r.opex;
 const demand={B:"recover idle demand",C:"shift the eligible task",D:"combine idle recovery and scheduling",F:"combine idle recovery and scheduling",I:"combine idle recovery and scheduling"}[r.id];
 const sorted=panels.filter(x=>x.ok).sort((a,b)=>b.npv-a.npv);
 const winner=k=>sorted.slice().sort((a,b)=>b.solar[k]-a.solar[k])[0];
 return `<h2>${r.solar.kwp?"Survey space for "+fmt(r.solar.kwp)+" kWp of additional "+technologies[r.key]:"Keep the existing solar configuration"}${battery?" with storage":""}.</h2>
 <p>${demand?"Also "+demand+". ":""}${battery?"The model favours a battery for these inputs.":"No new battery is recommended."} This is the highest 11-year net present value among the options that passed the electrical checks.</p>
 <div class="cards471">
 ${metric("Solar · annual generation",fmt(r.pv/1000)+" MWh",`Includes existing PV. ${utilization.length?utilization.join(" · ")+". Confirm structure, access and shade.":"No additional roof area needed."}`)}
 ${metric("Storage strategy",battery?fmt(total(s.campus.nodes,"capacity"))+" kWh":"No new storage",battery?hw.batteries[s.pack].label+" · "+cases47[r.id]:storageDelta==null?"No battery capacity proposed.":`${storageDelta<=0?"Even the best storage option reduces lifetime value by "+money(-storageDelta):"Some storage additions pay back, but another design has higher total value"}. Existing storage is unknown.`)}
 ${metric("Financial impact · net present value",money(r.npv),`Invest ${money(r.capex)} for estimated annual bill savings of ${money(r.savings)}. Simple payback ${net>0&&r.capex>0?fmt(r.capex/net)+" years before replacements":"unavailable"}.`)}
 ${metric("Annual grid purchases avoided",fmt(r.avoidedImports/1000)+" MWh",`${fmt(r.avoidedKg/1000)} t CO₂ avoided on average import accounting. ${fmt(ratio)}% of solar directly used, including ${fmt(r.totals.shared/1000)} MWh shared.`)}
 </div>
 <details><summary>What changes the result?</summary>
 <p>Conserved ${fmt(r.totals.saved)} kWh · shifted ${fmt(r.shift)} kWh · exported ${fmt(r.export)} kWh · export credit ${money(r.revenue)} · storage losses ${fmt(r.conversion)} kWh. Shifting and sharing do not count as conservation.</p>
 <p>${s.roofs.some(z=>z.gross!=null)?"Same supplied roof areas, with fixed proposals for unspecified roofs.":"Same proposed kWp."} Comparing solar alone, ${sorted.length===2?`${technologies[winner("generation").key]} leads on generation and ${technologies[sorted[0].key]} on project value.`:"fewer than two designs cleared screening."}</p>
 ${sorted.map(x=>`<p>${technologies[x.key]} · ${fmt(x.solar.kwp)} kWp added · ${fmt(x.solar.generation/1000)} MWh/year · ${money(x.npv)} lifetime value</p>`).join("")}
 <p>Eleven repeated years, 8% real discount and 1% annual maintenance. Illustrative prices, no confirmed export rights. Emissions use 0.727 kg CO₂ per kWh imported. No manufacturer or site validation.</p>
 </details>`;
}

export function mount(root){
 let worker,closed=false,revision=0,hw,data,geo,s,plan,source;
 const $=sel=>root.querySelector(sel);
 const [,routeId,view]=location.hash.split("/");
 const id=Object.hasOwn(sites,routeId)?routeId:"iitgn";
 function stop(){revision++;worker?.terminate();worker=null}
 function open(stage){
   const local=source?.startsWith("Browser-local")&&stage!=="describe";
   const to="#campus/"+s.id+"/"+(local?"local-":"")+stage;
   if(location.hash===to)render(stage);else location.hash=to;
 }
 function setDraft(){
   draft={s,plan,source};
 }
 function form(){
   const c=s.campus;
   const bindings=[];
   function field(obj,key,label,attrs=""){
     const i=bindings.push([obj,key])-1;
     return `<label>${label}<input type="number" min="0" step="any" data-bind="${i}" value="${obj[key]??""}" ${attrs}></label>`;
   }
   const groups=c.nodes.map((b,i)=>({b,i})).filter(({b})=>b.count&&["Academic","Hostels"].includes(b.kind));
   const first=groups[0].b;
   const area=({b,i})=>field(s.roofs[i],"gross",b.name+" roof · m²",'placeholder="Unknown"');
   const solar=({b})=>field(b,"existing",b.name+" PV · kWp","required");
   const schedule=field(first,"start",groups.length>2?"First academic opening · hour":"Academic opens · h","required max=23")+field(first,"end","Closes · h","required max=24");
   const details=groups.length>2;
   $("#body471").innerHTML=`<h2>Describe your campus</h2><form id="draft471">
    <div class="form471"><label>Institution or city<select id="site471">${options(sites,s.id)}</select></label></div>
    ${climateSummary(s.climate,geo,hw,true)}
    <div class="form471">${details?"":groups.map(area).join("")+groups.map(solar).join("")}${schedule}</div>
    ${details?`<details><summary>Enter rooftop area and existing solar by meter</summary><div class="form471">${groups.map(x=>area(x)+solar(x)).join("")}</div></details>`:""}
    <p class="note471">${s.id==="iitgn"?"The documented 500 kWp includes 190 kWp of carports. Blank roofs retain hypothetical additions of 900 kWp at hostels and 300 kWp on academic buildings.":s.id==="north"?"Separate accounts. Blank roofs retain four illustrative 240 kWp academic additions.":"Illustrative single building with a 50 kWp proposal and no residences."} Enter an area to size that roof, or 0 for no available space on an empty roof. We assume 70% usable area and 80% packing.</p>
    <details><summary>Advanced settings</summary>
     <div class="form471">
     ${field(c,"rate","Grid price · ₹/kWh","required") }${field(c,"demand","Monthly peak · ₹/kVA","required")}
     ${field(c,"exportLimit","Export limit · kW per meter","required")}
     <label>Export accounting<select id="creditMode">${options({none:"No credit",billing:"Illustrative net billing",net:"Illustrative monthly net"},s.policy.mode)}</select></label>
     ${field(s.policy,"credit","Net billing credit · ₹/kWh","required")}
     ${field(c,"controls","Controls · ₹","required")}
     ${field(first,"occupancy","Academic occupancy · fraction","required max=1")}
     ${field(c,"idle","Closed-room idle fraction","required max=1")}
     ${field(c,"recovery","Recoverable fraction","required max=1")}
     <label>Battery type<select id="pack471">${options(hw.batteries,s.pack)}</select></label>
     <label>Solar orientation<select id="az471">${options({90:"East",180:"South",270:"West"},s.azimuth)}</select></label>
     ${field(first,"capacity","First academic pack · kWh","required") }${field(first,"power","Its inverter · kW","required")}
     </div>
     <p>Other packs · ${fmt(total(c.nodes,"capacity")-first.capacity)} kWh proposed. Hours apply to the first academic group. The flexible task must fit before closing. <a href="#campus/${id}/3">Review every group, equipment and calendar</a>.</p>
    </details>
    <div class="actions471"><button id="analyse471" class="primary471">Analyse Campus</button><button id="reset471" type="button">Reset</button></div>
   </form>`;
   const form=$("#draft471");
   form.addEventListener("invalid",e=>{const details=e.target.closest("details");if(details)details.open=true},true);
   form.oninput=e=>{
     const el=e.target;
     if(el.hasAttribute("data-bind")){
       const [obj,key]=bindings[el.dataset.bind];
       obj[key]=el.value===""?null:Number(el.value);
     }
     if(el.id==="pack471")s.pack=el.value;
     if(el.id==="az471")s.azimuth=Number(el.value);
     if(el.id==="creditMode")s.policy.mode=el.value;
     plan=null;source="Edited inputs · analyse to update";setDraft();
     $("#status471").textContent=source;
   };
   $("#site471").onchange=e=>{draft=null;location.hash="#campus/"+e.target.value+"/describe"};
   $("#reset471").onclick=()=>{stop();draft=null;load(id,"describe")};
   form.onsubmit=e=>{
     e.preventDefault();
     if(plan)return open("flow");
     try{
       if(first.end<=first.start)throw Error("Closing must follow opening.");
       s.tasks[0].critical=first.occupancy===0||first.count*first.plugs*first.occupancy<s.tasks[0].kWh;
       s.tasks[0].deadline=first.end;
       s.tasks[0].earliest=Math.min(first.end-1,Math.max(first.start,10));
       layout(s,hw,s.panel);
       stop();const current=revision;
       worker=new Worker(new URL("./worker471.mjs",import.meta.url),{type:"module"});
       form.querySelectorAll("input,select,button").forEach(el=>el.disabled=true);
       $("#status471").textContent="Comparing a year of hourly operation in this browser…";
       $("#cancel471").hidden=false;
       function finish(error){
         stop();render("describe");$("#status471").textContent=error;
       }
       $("#cancel471").onclick=()=>finish("Local analysis cancelled. Your inputs are unchanged.");
       worker.onerror=()=>{if(current===revision)finish("Analysis failed. Check your inputs and retry.")};
       worker.onmessage=({data})=>{
         if(current!==revision)return;
         if(data.error)return finish(data.error);
         stop();plan=data.result;source="Browser-local simulation · 2025";setDraft();open("flow");
       };
       worker.postMessage({s,hw,digest:geo[s.climate].sha256});
     }catch(e){$("#status471").textContent=e.message}
   };
 }
 function render(stage){
   if(closed)return;
   if(!plan)stage="describe";
   root.innerHTML=`<div class="sheet471">
    <ol class="stages471">${["Campus","Energy use","Strategy"].map((text,i)=>`<li ${["describe","flow","strategy"][i]===stage?'aria-current="step"':""}>${i+1} · ${text}</li>`).join("")}</ol>
    <p id="status471" role="status"></p><button hidden id="cancel471">Cancel calculation</button>
    <div id="body471"></div>
    <small>Planning estimate · synthetic demand, assumed wiring and illustrative tariffs. No device control.</small>
   </div>
   <div class="archive471"><a id="advanced471" href="#campus/${s.id}/1">Advanced Engineering &amp; Evidence →</a></div>`;
   $("#status471").textContent=source;
   if(stage==="describe"){form();return}
   const body=$("#body471");
   const label=sites[s.id];
   if(stage==="flow"){
     body.innerHTML=`<h2>${label}</h2>
       <div class="form471"><label>Friday, 10 January 2025 · IST
       <select id="case471"><option value="A">Existing solar</option><option value="E">Proposed solar · Mono PERC</option>
       <option value="I">Proposed solar + controls${total(s.campus.nodes,"capacity")?" + battery":""}</option></select></label>
       <label>Hour <output id="time471" for="hour471"></output><input id="hour471" type="range" min="0" max="23" value="12"></label></div>
       <div id="flow471"></div>
       <div class="actions471"><button class="primary471" id="results471">View recommendations</button><button id="edit471">Edit inputs</button></div>`;
     const draw=()=>{
       const h=Number($("#hour471").value);
       $("#time471").textContent=String(h).padStart(2,"0")+":00";
       $("#flow471").innerHTML=flowView(plan.flows[$("#case471").value],h,s);
     };
     $("#hour471").oninput=$("#case471").onchange=draw;draw();
     $("#results471").onclick=()=>open("strategy");
   }else{
     body.innerHTML=`<p>${label}</p>${strategyView(plan,hw)}<div class="actions471"><button id="edit471">Edit inputs</button><button id="return471">Explore energy flow</button></div>`;
     $("#return471").onclick=()=>open("flow");
   }
   $("#edit471").onclick=()=>open("describe");
 }
 async function load(key,stage){
   root.innerHTML='<p role="status">Opening campus study…</p>';
   try{
     [data,geo,hw]=await Promise.all(["data","geography47","hardware47"].map(read));
     if(closed)return;
     if(draft?.s.id===key && !(stage==="flow"||stage==="strategy") ){({s,plan,source}=draft)}
     else{
       s=scenario(data,key);
       plan=demo(key)?await read("plan471-"+key):null;
       if(closed)return;
       if(plan&&(plan.weather!==geo[s.climate].sha256||JSON.stringify(plan.inputs)!==JSON.stringify(s)))throw Error("Inconsistent study");
       source=plan?"Saved demonstration · 2025":"Illustrative climate profile · run locally";
       setDraft();
     }
     if(stage.startsWith("local-")){
       if(!source.startsWith("Browser-local")){
         plan=null;source="Local inputs were cleared on refresh. Review the defaults before analysing.";
         stage="describe";
       }else stage=stage.slice(6);
     }
     render(stage);
   }catch{
     if(closed)return;
     root.innerHTML='<p role="alert">The campus library could not open.</p><button>Retry</button>';
     $("button").onclick=()=>load(key,stage);
   }
 }
 load(id,view??"describe");
 return ()=>{closed=true;stop()};
}
