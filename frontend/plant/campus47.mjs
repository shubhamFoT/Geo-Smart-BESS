// Only public presets cross the report boundary. Keep private overrides in memory.
import {pilot} from "./pilot.mjs";
import {validate,profile} from "./engine.mjs";
import {study, design, price, annuity} from "./design.mjs";

export function scenario(data, id) {
  if (!["iitgn","north","building","jaipur","kochi","pune","mumbai"].includes(id))
    throw Error("Unknown institution or climate");
  const campus = ["iitgn","north"].includes(id) ? structuredClone(data.sites[id]) : pilot(data.sites.fot);
  if (!["iitgn","north","building"].includes(id)) campus.city=id;
  Object.assign(campus,{idle:.02,recovery:.15,controls:100000,exportLimit:0});
  return {
    version:"4.7.0-study.1", id, campus, existingStorage:null,
    climate:campus.city, year:2025, roofs:campus.nodes.map(()=>({
      gross:null, usable:.7, clearance:0, footprint:null, packing:.8,
      structure:"unknown", shade:0
    })),
    panel:"mono_perc", azimuth:180, pack:"lfp_tropic_max", tasks:[{node:0,name:"Eligible teaching plugs",kWh:1,kW:1,earliest:10,deadline:18,blocked:[],critical:false}],
    policy:{mode:"none",credit:0,peakAdder:0},
    finance:{years:11, discount:.08, om:.01, kgPerKWh:.727},
    provenance:{weather:"Open-Meteo archive",demand:"synthetic gross before PV",
      topology:"assumed radial per account",prices:"illustrative INR",assets:"proposals except reported PV"}
  };
}

export function solar(array, panel, kwp, shade=0) {
  const scale = kwp*(1-shade);
  const monthly = array.monthly.map(n=>n*scale);
  const generation = monthly.reduce((a,b)=>a+b,0);
  return {kwp, generation, monthly, thermalKWh:array.thermalKWh*scale,
    specific:kwp ? generation/kwp : 0,
    perLayoutM2:kwp ? generation/kwp/panel.area_m2_per_kwp : 0,
    installedINR:panel.capex_ci_inr_per_kwp*kwp};
}

function range(value, lo=0, hi=1e8) {
  if(!Number.isFinite(value)||value<lo||value>hi) throw Error("Check input range "+lo+" to "+hi);
  return value;
}

// Catalogue area is a layout allowance. Packing represents additional obstructions only.
export function roof(b, r, panel) {
  const occupied=range(r.footprint ?? b.existing*8.6);
  const density=range(r.packing,.01,1)/range(panel.area_m2_per_kwp,.01);
  const usable=range(r.usable,.01,1), clearance=range(r.clearance);
  range(r.shade,0,1);
  const minimum=(occupied+range(b.extra)/density+clearance)/usable;
  const limit=r.gross==null ? null : Math.max(0,(range(r.gross)*usable-clearance-occupied)*density);
  if(b.extra && (r.structure==="blocked" || (limit!=null && b.extra>limit+1e-8)))
    throw Error(b.name+" needs "+Math.ceil(minimum)+" gross m² and structural clearance");
  return {name:b.name,minimum,limit,occupied,extra:b.extra,
    status:!b.extra?"no addition":limit==null||r.structure!=="approved"?"unknown":"within supplied limits"};
}

export function equivalent(kwp, base, alternative, basis) {
  if(basis==="roof") return kwp*base.area_m2_per_kwp/alternative.area_m2_per_kwp;
  if(basis==="budget") return kwp*base.capex_ci_inr_per_kwp/alternative.capex_ci_inr_per_kwp;
  if(basis==="kWp") return kwp;
  throw Error("Unknown comparison");
}

// One-hour, interruptible only between days. The final open hour already includes
// this service. Book it once, on teaching weekdays with sufficient plug energy.
export function prepareTasks(c, tasks) {
  for (const n of c.nodes) n.moves=[];
  for(const task of tasks) {
    const n=c.nodes[task.node];
    if(!n||!task.name||!Array.isArray(task.blocked)||typeof task.critical!=="boolean")
      throw Error("Identify service, restrictions and criticality");
    const {earliest,deadline,kWh,kW,blocked}=task, from=n.end-1;
    if(![earliest,deadline,...blocked].every(Number.isInteger)||earliest<0||deadline>24||
       earliest>from||from>=deadline||blocked.includes(from)||range(kWh)>range(kW))
      throw Error("Service must fit one hour including its original slot");
    if(task.critical||!kWh) continue;
    if(n.meter||n.kind!=="Academic") throw Error("Require a synthetic teaching plug circuit");
    const hours=Array.from({length:deadline-earliest},(_,i)=>earliest+i)
      .filter(h=>!blocked.includes(h)).sort((a,b)=>Math.abs(a-12)-Math.abs(b-12));
    n.moves.push({from,to:hours[0],kWh});
    if(n.moves.reduce((v,x)=>v+x.kWh,0)>n.count*n.plugs*n.occupancy)
      throw Error("Insufficient noncritical plug energy");
  }
}

export function hourly(c,save,shift,array) {
  return (bs,date,h,i,w)=>bs.map(b=>{
    const md=date.toISOString().slice(5,10);
    const pv=w.pv[i]*b.existing+array[i]*b.extra*(1-(b.shade??0));
    const x=profile(b,c,date,h,w.temp[i],pv,i,save);
    if(shift && b.count && date.getUTCDay()%6 && !c.vacation.includes(date.getUTCMonth()+1)
        && ![...c.holidays,...c.exams,...c.events].includes(md)) {
      for(const m of b.moves) {
        if(m.from===m.to) continue;
        if(h===m.from) x.demand-=m.kWh;
        if(h===m.to) {x.demand+=m.kWh;x.shift+=m.kWh;}
      }
    }
    return x;
  });
}

export function sensitivity(c,w) {
  // Sum the recoverable circuit once. The profile's idle term is linear
  // in both parameters and excludes gross meters.
  let total=0;
  const full={...c,idle:1,recovery:1};
  for(let d=0;d<365;d++){
    const date=new Date(Date.UTC(2025,0,d+1));
    for(let h=0;h<24;h++)
      for(const n of c.nodes) total+=profile(n,full,date,h,w.temp[d*24+h],0,d*24+h,true).saved;
  }
  return [["zero",0,0],["conservative",.02,.15],["central",.05,.3],
    ["optimistic",.10,.60],["configured",c.idle,c.recovery]].map(([label,idle,recovery])=>
      ({label,idle,recovery,kWh:total*idle*recovery}));
}

// Strict numeric allowlist. Do not copy arbitrary metadata or serialize this scenario.
export function privateInput(s,rows) {
  if(!Array.isArray(rows)||!rows.length) throw Error("Expected an array of zones");
  const c=structuredClone(s.campus);
  for(const {node,equipment={},occupancy,start,end,meter} of rows) {
    const b=c.nodes[node];
    if(!Number.isInteger(node)||!b) throw Error("Invalid zone");
    for(const key of ["lighting","hvac","fans","lab","plugs","critical"])
      if(key in equipment) b[key]=range(equipment[key]);
    for(const [k,v] of Object.entries({occupancy,start,end})) if(v!=null)b[k]=range(v);
    if(meter!=null)b.meter=meter;
  }
  validate(c,{weather:{[c.city]:true}});
  return {...s,campus:c,private:true,tasks:s.tasks.filter(t=>!c.nodes[t.node].meter)};
}

// Optional user-supplied [°C, AC round-trip efficiency] points. Clamp at endpoints.
export function chemistry(c,k,points) {
  if(!k) throw Error("Unknown chemistry");
  c.pcmOffset=k.pcm_offset_c;
  for(const b of c.nodes) {
    b.reserve=Math.max(b.reserve,1-k.dod);
    b.etaIn=b.etaOut=Math.sqrt(k.rte);
  }
  if(!points) return;
  if(!points.length) throw Error("Empty efficiency curve");
  points.forEach(([t,v],i)=>{
    range(t,-80,120);range(v,.25,1);
    if(i && t<=points[i-1][0]) throw Error("Sort temperatures");
  });
  c.efficiency=t=>{
    const i=points.findIndex(([threshold])=>threshold>=t);
    if(i<=0)return points.at(i)[1];
    const [a,x]=points[i-1],[b,y]=points[i];
    return x+(y-x)*(t-a)/(b-a);
  };
}

const sum=(xs,f)=>xs.reduce((v,x,i)=>v+f(x,i),0);
const month=Array.from({length:8760},(_,i)=>new Date(Date.UTC(2025,0,1,i)).getUTCMonth());
export function ledger(xs,ac) {
  const value=k=>sum(xs,x=>x[k]);
  const generated=value("pv"), curtailed=value("spill"), served=value("demand");
  const charge=value("charge"), discharge=value("discharge");
  const imported=Math.max(0,ac.grid), exported=Math.max(0,-ac.grid);
  const residual=generated+imported+discharge-served-charge-exported-curtailed-ac.loss;
  if(!(Math.abs(residual)<1e-6)) throw Error("Hourly AC mismatch");
  // Accounting convention only. Assign PV to end uses first, then packs, then losses.
  const local=sum(xs,x=>Math.min(x.demand,x.pv-x.spill));
  const pool=generated-curtailed-exported-local;
  const shared=Math.min(served-local,Math.max(0,pool));
  const stored=Math.min(charge,Math.max(0,pool-shared));
  return {generated,local,shared,stored,charge,discharge,imported,exported,curtailed,
    pvLoss:pool-shared-stored,networkLoss:ac.loss,served,shifted:value("shift"),saved:value("saved")};
}

export function settlement(c,policy) {
  const {mode,credit,peakAdder}=policy;
  if(!["none","billing","net"].includes(mode)) throw Error("Unknown export treatment");
  range(credit);range(peakAdder);
  const periods=new Map();
  return {
    add(i,account,grid) {
      const key=account+"/"+month[i];
      if(!periods.has(key)) periods.set(key,{account,month:month[i]+1,buy:0,sell:0,tod:0});
      const p=periods.get(key);
      p.buy+=Math.max(0,grid);
      p.sell+=Math.max(0,-grid);
      if(i%24>=18 && i%24<22)p.tod+=Math.max(0,grid)*peakAdder;
    },
    close() {
      const bills=[...periods.values()];
      return {tod:sum(bills,p=>p.tod),revenue:sum(bills,p=>
        mode==="none"?0:mode==="billing"?p.sell*credit:Math.min(p.buy,p.sell)*c.rate)};
    }
  };
}

export const cases47={
  A:"Installed · conventional", B:"Installed · conserve", C:"Installed · shift",
  D:"Installed · both", E:"Proposed PV", F:"Proposed PV + both",
  G:"PV + independent packs", H:"PV + central pack", I:"Central + both",
  J:"PV + coordinated distributed packs"
};
export function run(s,hw,weather,id,observe,days=365) {
  if(!Object.hasOwn(cases47,id)) throw Error("Unsupported study");
  const expand=!"ABCD".includes(id), storage="GHIJ".includes(id);
  const save="BDFI".includes(id), shift="CDFI".includes(id);
  const panel=hw.panels[s.panel], pack=hw.batteries[s.pack];
  const array=weather.arrays[s.panel+"-"+s.azimuth], pv=weather.arrays["mono_perc-180"].pv;
  const data={pack,weather:{[s.climate]:{temp:weather.temp,pv}}};
  const input=structuredClone(s.campus);
  if(!expand) input.networkCost=0;
  if(!save&&!shift&&(!"HIJ".includes(id)||!input.nodes.some(n=>n.capacity))) input.controls=0;
  input.nodes.forEach((b,i)=>{
    b.shade=s.roofs[i].shade;
    if(!expand)b.extra=0;
    if(!storage)b.capacity=b.power=0;
  });
  const roofs=input.nodes.map((b,i)=>roof(b,s.roofs[i],panel));
  if(shift)prepareTasks(input,s.tasks);
  const c=design(input,{central:"HI".includes(id)});
  chemistry(c,pack,s.efficiency);
  c.hourly=hourly(c,save,shift,array.pv);
  const replacements=Array(12).fill(0);
  c.onReplacement=(y,v)=>replacements[y]+=v;
  const bill=settlement(c,s.policy);
  const totals={}, peakState=[], groups=Object.groupBy(c.nodes,b=>b.account);
  const mode=!storage?"P":id==="G"?"L":"G";
  let conversion=0;
  const r=study(data,c,mode,(i,account,xs,p,ac)=>{
    const flow=ledger(xs,ac), bs=groups[account];
    if(flow.exported>c.exportLimit+1e-6)throw Error("Export cap exceeded");
    bill.add(i,account,ac.grid);
    const state=peakState[i]??={usable:0,power:0,output:0,charging:0,thermal:false,loading:0};
    state.loading=Math.max(state.loading,ac.loading);
    xs.forEach((x,j)=>{
      const b=bs[j];
      if(!b.capacity)return;
      const eta=Math.sqrt(c.efficiency?.(x.previousTemp)??pack.rte);
      conversion+=x.charge*(1-eta)+x.discharge*(1/eta-1);
      state.usable+=x.stored-b.capacity*b.reserve;
      state.output+=x.discharge;
      state.charging+=x.charge;
      state.power+=Math.min(b.power,b.capacity*pack.max_c_rate)*b.available;
      state.thermal||=x.previousTemp>=pack.t_derate_start_c;
    });
    for(const [key,v] of Object.entries(flow))totals[key]=(totals[key]??0)+v;
    observe?.(i,account,flow);
  },days);
  const batteryResidual=r.charge-r.discharge-r.inventory-conversion;
  if(!(Math.abs(batteryResidual)<1e-5))throw Error("Storage mismatch");
  const {tod,revenue}=bill.close(), demandCharge=r.bill-r.grid*c.rate;
  r.bill+=tod-revenue;
  const added=sum(c.nodes,b=>b.extra);
  const pvCost=added*panel.capex_ci_inr_per_kwp;
  r.capex+=pvCost-39000*added;
  const storageCost=r.capex-pvCost-c.controls-c.networkCost;
  return {...r,id,roofs,totals,conversion,batteryResidual,replacements,peakState:peakState[r.hour],
    demandCharge,tod,revenue,pvCost,storageCost,controls:c.controls,network:c.networkCost,
    solar:solar(array,panel,added,added?sum(c.nodes,b=>b.extra*b.shade)/added:0)};
}

export function diagnose(r,reference){
  if(r.peak<reference.peak-1e-5)return "Peak reduced";
  const p=r.peakState;
  return [p.charging>1e-6&&"charging at peak",p.power===0&&"no available inverter",
    p.power>0&&p.usable<1e-4&&"at reserve after dispatch",p.thermal&&"thermal derating",
    p.power>0&&p.output>=p.power-1e-5&&"inverter or C-rate saturated",
    p.loading>=.999&&"network loading",r.flags&&"annual AC exceptions"].filter(Boolean).join(", ")
    ||"Check causal forecast timing and isolated account headroom";
}

// Repeated first-year operations, matching the design lab's real-rupee convention.
export function economics(r,a,s) {
  const {discount,om,years,kgPerKWh}=s.finance;
  if(discount!==.08||om!==.01||years!==11) throw Error("Use the matched design horizon");
  price(r,a);
  r.opex=om*r.capex;
  r.cashflows=[-r.capex,...r.replacements.slice(1).map(cost=>r.savings-r.opex-cost)];
  r.discounted=r.cashflows.map((v,i)=>v/(1+discount)**i);
  if(!(Math.abs(sum(r.discounted,x=>x)-r.npv)<1e-4)) throw Error("DCF mismatch");
  r.noCreditNPV=r.npv-(r.revenue-a.revenue)*annuity;
  r.avoidedImports=a.grid-r.grid;
  r.kgCO2=r.grid*kgPerKWh;
  r.avoidedKg=r.avoidedImports*kgPerKWh;
  r.breakEvenControls=r.controls+r.npv/(1+om*annuity);
  let cumulative=0;
  const balances=r.discounted.map(x=>cumulative+=x);
  const year=balances.findIndex((_,i)=>i>0&&balances.slice(i).every(v=>v>=0));
  r.discountedPayback=r.capex>0&&year>0?year:null;
  return r;
}

export function compare47(s,hw,w,observe,days=365) {
  const rows={};
  for(const id of Object.keys(cases47)){
    const r=run(s,hw,w,id,observe && ((i,a,f)=>observe(id,i,a,f)),days);
    rows[id]=economics(r,rows.A??r,s);
    const against=({G:"E",H:"E",I:"F",J:"E",F:"D"})[id]??"A";
    const ref=rows[against];
    r.against=against;
    r.incrementalNPV=r.npv-ref.npv;
    r.peakReduction=ref.peak-r.peak;
    if("GHIJ".includes(id))r.diagnosis=diagnose(r,ref);
  }
  return {rows,controllerNPV:rows.J.npv-rows.G.npv,
    sensitivity:sensitivity(s.campus,w), version:s.version};
}

export function panels(s,hw,w,baseline,bases=["kWp","roof","budget"]) {
  const rows=[],cache=new Map(), base=hw.panels[s.panel];
  for(const basis of bases) for(const [key,panel] of Object.entries(hw.panels)){
    const copy=structuredClone(s);
    copy.panel=key;
    for(const n of copy.campus.nodes)n.extra=equivalent(n.extra,base,panel,basis);
    const id=key+":"+copy.campus.nodes.map(b=>b.extra);
    try {
      if(!cache.has(id))cache.set(id,economics(run(copy,hw,w,"E"),baseline,s));
      const r=cache.get(id);
      rows.push({basis,key,...r.solar,self:r.totals.local+r.totals.shared,
        exported:r.export,spill:r.spill,avoided:r.avoidedImports,npv:r.npv,
        lifecycleCost:r.capex+r.opex*annuity,ok:r.ok});
    } catch(e){
      if(!e.message.includes("gross m²"))throw e;
      rows.push({basis,key,excluded:e.message});
    }
  }
  return rows;
}

export function report47(s,hw,w,geo,all=false) {
  if(w.sha256!==geo.sha256)throw Error("Weather fingerprint mismatch");
  const samples={}, dates=[9,10,134,217,305];
  const result=compare47(s,hw,w,(id,i,a,f)=>{
    if(!dates.includes(Math.floor(i/24))||!"AEI".includes(id))return;
    const row=(samples[id]??={})[i]??={};
    for(const [key,v] of Object.entries(f))row[key]=(row[key]??0)+v;
  });
  result.panels=panels(s,hw,w,result.rows.A);
  if(all) {
    result.chemistry=Object.keys(hw.batteries).map(pack=>{
      const r=pack===s.pack?result.rows.H:economics(run({...s,pack},hw,w,"H"),result.rows.A,s);
      return {pack,discharge:r.discharge,hot:r.hot,wear:r.wear,replacementPV:r.replacementPV,
        incrementalNPV:r.npv-result.rows.E.npv,ok:r.ok};
    });
  }
  return {...result,samples,geo,inputs:s.private?null:s};
}
