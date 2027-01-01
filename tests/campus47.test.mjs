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
