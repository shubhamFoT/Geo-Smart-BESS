import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {layout} from "../docs/plant/strategy471.mjs";
const get=name=>JSON.parse(readFileSync("docs/plant/"+name+".json"));
const hw=get("hardware47");
for(const id of ["iitgn","north","building"])test(id+" • matches historical inputs and hourly balances",()=>{
 const p=get("plan471-"+id),d=get("demo47-"+id);
 assert.deepEqual(p.inputs,d.inputs);
 assert.equal(p.weather,d.geo.sha256);
 assert.equal(p.best.npv,Math.max(...p.candidates.filter(x=>x.ok).map(x=>x.npv)));
 assert.equal(p.best.storageCost,0);
 assert.ok(p.storageDelta===null||p.storageDelta<0);
 for(const x of p.candidates.filter(x=>x.key===d.inputs.panel))
   assert.equal(x.npv,d.rows[x.id].npv);
 for(const [mode,rows] of Object.entries(p.flows)){
   assert.equal(rows.length,24);
   rows.forEach((r,i)=>{
     for(const [k,v] of Object.entries(d.samples[mode][216+i]))assert.equal(r[k],v);
     assert.ok(Math.abs(r.generated+r.imported+r.discharge-r.charge-r.served-r.exported-r.networkLoss-r.curtailed)<1e-6);
     assert.ok(r.hostel+r.academic<=r.served+1e-6);
     if(id==="building")assert.equal(r.hostel,0);
   });
 }
 assert.ok(Math.abs(p.best.balance)<1e-4);
 assert.ok(Math.abs(p.best.batteryResidual)<1e-5);
});
test("sizing is bounded by measured gross area and existing footprint",()=>{
 const s=get("plan471-iitgn").inputs;
 s.roofs[0].gross=1;
 assert.throws(()=>layout(s,hw,s.panel));
 s.roofs[0].gross=5000;
 for(const key of Object.keys(hw.panels)){
   const c=layout(s,hw,key);
   const used=c.campus.nodes[0].extra*hw.panels[key].area_m2_per_kwp/.8+190*8.6;
   assert.ok(used<=3500&&3500-used<1.1);
 }
});
