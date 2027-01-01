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
