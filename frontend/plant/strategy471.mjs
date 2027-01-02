import {run,economics,compare47,roof,hourly,prepareTasks} from "./campus47.mjs";

export const technologies={mono_perc:"Mono PERC",topcon_bifacial:"TOPCon"};
export const day=9; // Friday 10 January 2025, zero-based

// Each group has its own footprint and account. A blank roof preserves the
// named proposal. Measured groups use all available space, rounded down.
export function layout(s,hw,key){
  const copy=structuredClone(s);
  copy.panel=key;
  copy.campus.nodes.forEach((node,i)=>{
    const r=copy.roofs[i];
    if(r.gross!=null){
      const existing=roof({...node,extra:0},r,hw.panels[key]);
      if(existing.occupied+r.clearance>r.gross*r.usable+1e-8)
        throw Error(node.name+" • the existing array and access space exceed the usable roof.");
      node.extra=r.structure==="blocked"?0:Math.floor(existing.limit*10)/10;
    }
    roof(node,r,hw.panels[key]);
  });
  return copy;
}

function trace(s,w,id,samples) {
  const c=structuredClone(s.campus), save=id==="I";
  if(save)prepareTasks(c,s.tasks);
  c.nodes.forEach((n,i)=>{
    n.shade=s.roofs[i].shade;
    if(id==="A")n.extra=0;
  });
  const sample=hourly(c,save,save,w.arrays[s.panel+"-"+s.azimuth].pv);
  const date=new Date(Date.UTC(2025,0,day+1));
  return Array.from({length:24},(_,h)=>{
    const t=day*24+h;
    const xs=sample(c.nodes,date,h,t,{temp:w.temp,pv:w.arrays["mono_perc-180"].pv});
    const row={...samples[t],academic:0,hostel:0,hostelPV:0};
    xs.forEach((x,i)=>{
      const b=c.nodes[i];
      if(b.kind==="Academic")row.academic+=x.demand;
      if(b.kind==="Hostels"){row.hostel+=x.demand;row.hostelPV+=x.pv;}
    });
    for(const [key,field] of [["demand","served"],["pv","generated"]]){
      if(!(Math.abs(xs.reduce((v,x)=>v+x[key],0)-row[field])<1e-5))throw Error("Hourly profile mismatch");
    }
    return row;
  });
}

// Historic default rows are loaded unchanged. Only new alternatives need solving.
export function strategy(s,hw,w,saved){
  if(saved && (JSON.stringify(s)!==JSON.stringify(saved.inputs)||w.sha256!==saved.geo.sha256))
    throw Error("Saved study does not match this draft");
  const samples=saved?.samples??{A:{},E:{},I:{}};
  const base=layout(s,hw,s.panel);
  const rows=saved?.rows??compare47(base,hw,w,(id,i,a,f)=>{
    if(!samples[id]||Math.floor(i/24)!==day)return;
    const row=samples[id][i]??={};
    for(const [k,v] of Object.entries(f)) row[k]=(row[k]??0)+v;
  }).rows;
  const flows=Object.fromEntries(["A","E","I"].map(id=>[id,trace(base,w,id,samples[id])]));
  const candidates=Object.values(rows).map(r=>({...r,key:s.panel}));
  for(const key of Object.keys(technologies)){
    if(key===s.panel)continue;
    const proposal=layout(s,hw,key);
    for(const id of ["E","F","G","H","I","J"]){
      const r=economics(run(proposal,hw,w,id),rows.A,s);
      candidates.push({...r,key});
    }
  }
  const valid=candidates.filter(x=>x.ok);
  const best=valid.slice().sort((a,b)=>b.npv-a.npv)[0];
  const storage=valid.filter(x=>"GHIJ".includes(x.id)&&x.storageCost>0.01);
  const marginal=storage.map(x=>{
    const ref=valid.find(v=>v.key===x.key&&v.id===(x.id==="I"?"F":"E"));
    return ref?x.npv-ref.npv:null;
  }).filter(v=>v!=null);
  return {version:"4.7.1",id:s.id,inputs:s,weather:w.sha256,flows,best,
    panels:candidates.filter(x=>x.id==="E"),baseline:rows.A,
    storageDelta:marginal.length?Math.max(...marginal):null,
    candidates:candidates.map(({id,key,ok,npv,bill,grid,capex})=>({id,key,ok,npv,bill,grid,capex}))};
}
