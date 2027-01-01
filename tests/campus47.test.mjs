import test from "node:test";
import assert from "node:assert/strict";
import data from "../docs/plant/data.json" with {type:"json"};
import hw from "../docs/plant/hardware47.json" with {type:"json"};
import * as lab from "../docs/plant/campus47.mjs";
const {mono_perc:a,topcon_bifacial:b}=hw.panels;
test("roof cap, unknown structure, equal area, price and rating",()=>{
  const s=lab.scenario(data,"iitgn"), i=s.campus.nodes.findIndex(n=>n.kind==="Hostels");
  const n=s.campus.nodes[i], r=s.roofs[i];
  assert.equal(lab.roof(n,r,a).status,"unknown");
  r.gross=lab.roof(n,r,a).minimum;
  assert.ok(Math.abs(lab.roof(n,r,a).limit-900)<1e-7);
  r.gross--;
  assert.throws(()=>lab.roof(n,r,a));
  assert.equal(lab.equivalent(100,a,b,"kWp"),100);
  assert.equal(lab.equivalent(100,a,b,"roof"),107.5);
  assert.equal(lab.equivalent(100,a,b,"budget")*43000,3900000);
});
test("weekday tasks preserve service, critical circuits and weekends",()=>{
  const {campus:c,tasks}=lab.scenario(data,"building"), w=data.weather.delhi;
  for(const critical of [true,false]){
    tasks[0].critical=critical;
    lab.prepareTasks(c,tasks);
    for(const day of [10,11]){
      const run=shift=>Array.from({length:24},(_,h)=>lab.hourly(c,false,shift,w.pv)(
        c.nodes,new Date(Date.UTC(2025,0,day)),h,(day-1)*24+h,w)[0]);
      const before=run(false),after=run(true);
      assert.ok(Math.abs(after.reduce((v,x,i)=>v+x.demand-before[i].demand,0))<1e-8);
      assert.ok(after.every(x=>x.demand>=x.essential));
      assert.equal(after[12].shift,critical||day===11?0:1);
    }
  }
  tasks[0].kWh=2;
  assert.throws(()=>lab.prepareTasks(c,tasks));
});
test("matched conservation and private override isolation",()=>{
  for(const [id,expected] of [["iitgn",[11.20,223.95,11.20]],["north",[11.25,225.05,225.05]]]){
    const c=data.sites[id], values=lab.sensitivity(c,data.weather[c.city]);
    assert.deepEqual([1,3,4].map(i=>+(values[i].kWh/1000).toFixed(2)),expected);
    assert.equal(values[0].kWh,0);
  }
  const s=lab.scenario(data,"building");
  const p=lab.privateInput(s,[{node:0,meter:Array(8760).fill(4),notes:"secret"}]);
  assert.ok(p.private&&!p.tasks.length&&!s.campus.nodes[0].meter&&!p.campus.nodes[0].notes);
  assert.throws(()=>lab.privateInput(s,[{node:0,meter:[1]}]));
});
test("chemistry reserve and temperature sensitivity",()=>{
  for(const k of Object.values(hw.batteries)){
    const c=lab.scenario(data,"iitgn").campus;
    lab.chemistry(c,k,[[0,.8],[30,.9]]);
    assert.ok(c.nodes.every(b=>b.reserve>=1-k.dod));
    assert.equal(c.efficiency(60),.9);
    assert.ok(Math.abs(c.efficiency(15)-.85)<1e-12);
  }
});
test("monthly credits cannot cross accounts or periods",()=>{
  for(const [mode,expected] of [["none",0],["net",14],["billing",50]]){
    const p=lab.settlement({rate:7},{mode,credit:5,peakAdder:2});
    p.add(0,1,-10);p.add(18,1,2);p.add(0,2,5);p.add(800,1,4);
    assert.deepEqual(p.close(),{tod:4,revenue:expected});
  }
});
import weather from "../docs/plant/solar47-gandhinagar.json" with {type:"json"};
test("matched dispatch, account flows and thermal ledger",()=>{
  const s=lab.scenario(data,"iitgn");
  s.efficiency=[[10,.87],[40,.93]];
  const result=Object.keys(lab.cases47).map(id=>lab.run(s,hw,weather,id,undefined,3));
  for(const r of result){
    assert.ok(Math.abs(r.balance)<1e-5 && Math.abs(r.batteryResidual)<1e-5);
    assert.ok(r.export<1e-6 && !["O","H","J"].includes(r.mode));
    assert.ok(Math.abs(r.demand+r.totals.saved-result[0].demand)<1e-5);
  }
  assert.ok(result[2].shift>0 && result[2].totals.saved===0);
  assert.equal(result[6].storageCost,result[9].storageCost);
});
test("incremental NPV, losses and discounted payback retain negative outcomes",()=>{
  const s=lab.scenario(data,"iitgn");
  const {rows:r}=lab.compare47(s,hw,weather,null,2);
  assert.equal(r.I.incrementalNPV,r.I.npv-r.F.npv);
  assert.ok(r.H.incrementalNPV<0&&r.H.discountedPayback===null);
  assert.ok(Math.abs(r.E.npv-r.E.noCreditNPV)<1e-6);
  assert.equal(r.A.cashflows.length,12);
});
import {readFileSync} from "node:fs";
test("public weekday, weekend and seasonal studies preserve independent meters",()=>{
  for(const site of ["iitgn","north","building"]){
    const d=JSON.parse(readFileSync("docs/plant/demo47-"+site+".json"));
    const {A,E,H}=d.rows;
    assert.equal(Object.keys(d.samples.A).length,120);
    assert.ok(d.samples.A[9*24+12].served>d.samples.A[10*24+12].served);
    assert.equal(A.accounts.length,site==="north"?9:1);
    assert.equal(H.peakReduction,0);
    assert.ok(H.incrementalNPV<=0);
    assert.ok(!d.inputs.private && !d.inputs.campus.nodes.some(b=>b.meter));
    assert.equal(d.exportTrial.credit,2);
    assert.ok(Math.abs(E.grid+E.pv-E.spill-E.loss-E.demand)<1e-4);
    if(site==="building") assert.ok(!H.storageCost&&!H.controls);
  }
});
import {document47,csv47} from "../docs/plant/export47.mjs";
test("report provenance, CSV parity and private rejection",()=>{
  const d=JSON.parse(readFileSync("docs/plant/demo47-iitgn.json"));
  const doc=document47(d,"precomputed",[],hw);
  assert.ok(csv47(doc).includes('"rows.H.incrementalNPV","'+d.rows.H.incrementalNPV+'"'));
  d.inputs.private=true;
  assert.throws(()=>document47(d,"private",[],hw));
  d.inputs=null;
  assert.throws(()=>document47(d,"private",[],hw));
});
test("hourly AC and allocation identities with capped reverse power",()=>{
  const s=lab.scenario(data,"iitgn");
  s.campus.exportLimit=35;
  s.campus.nodes[0].extra=3500;
  let peak=0,spill=0;
  const r=lab.run(s,hw,weather,"E",(i,a,x)=>{
    assert.ok(x.exported<=35+1e-6);
    assert.ok(Math.abs(x.generated-x.local-x.shared-x.stored-x.exported-x.curtailed-x.pvLoss)<1e-6);
    assert.ok(x.pvLoss>=-1e-6&&x.pvLoss<=x.networkLoss+1e-6);
    peak=Math.max(peak,x.imported);
    spill+=x.curtailed;
  },12);
  assert.ok(r.export>0&&spill>0);
  assert.equal(r.peak,peak);
  assert.equal(r.accounts[0].peaks[0],peak);
  assert.equal(r.revenue,0);
});
test("unit profiles total by month and use matching weather fingerprints",()=>{
  for(const key of Object.keys(weather.arrays)){
    const {monthly,pv}=weather.arrays[key];
    assert.equal(pv.length,8760);
    assert.ok(pv.every(x=>x>=0&&x<=1));
    assert.ok(Math.abs(pv.reduce((a,b)=>a+b)-monthly.reduce((a,b)=>a+b))<1e-6);
  }
  assert.throws(()=>lab.report47(lab.scenario(data,"iitgn"),hw,weather,{sha256:"changed"}));
});
