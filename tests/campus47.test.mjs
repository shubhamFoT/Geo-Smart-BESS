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
