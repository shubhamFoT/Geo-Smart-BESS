import { study, price } from "../frontend/plant/design.mjs";
import input from "../frontend/plant/data.json" with {type:"json"};
import {writeFileSync} from "node:fs";
import assert from "node:assert/strict";
// Change one driver at a time for both the installed comparator and the design.
const variants = {
  reference:()=>{},
  occupancy90:c=>c.nodes.forEach(b=>b.occupancy*=.9),
  cooling120:c=>c.nodes.forEach(b=>b.hvac*=1.2),
  plugs120:c=>c.nodes.forEach(b=>b.plugs*=1.2),
  yield90:(c,data)=>data.weather[c.city].pv=data.weather[c.city].pv.map(x=>x*.9),
  energyRate120:c=>c.rate*=1.2,
  packCost120:(c,data)=>data.pack.pack_capex_inr_per_kwh*=1.2,
  rte85:c=>c.nodes.forEach(b=>b.etaIn=b.etaOut=Math.sqrt(.85)),
  export500kW:c=>c.exportLimit=500,
  separateAccounts:c=>c.nodes.forEach((b,i)=>b.account=i+1),
  forecast120:()=>{},
  yieldProxy:(c,data)=>{
    // Annual resource sensitivity only. Different calendar and unknown generation boundary.
    const w=data.weather[c.city];
    const scale=626501/(500*w.pv.reduce((a,b)=>a+b));
    w.pv=w.pv.map(x=>x*scale);
  },
};
const rows=[];
for(const [variant,change] of Object.entries(variants)){
  const data=structuredClone(input), c=data.sites.iitgn;
  change(c,data);
  const a=study(data,c,"A"), g=price(study(data,c,"G",undefined,365,variant==="forecast120"?1.2:1),a);
  if(variant==="yieldProxy") assert(Math.abs(a.pv-626501)<.001);
  const {grid,peak,npv,flags,mae,balance,ok,discharge,loss,spill}=g;
  rows.push({variant,installedPVkWh:a.pv,grid,peak,npv,flags,mae,balance,ok,discharge,loss,spill});
}
writeFileSync("frontend/evidence/sensitivity.json",JSON.stringify(rows,null,2)+"\n");
