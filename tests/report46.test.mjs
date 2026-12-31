import assert from "node:assert/strict";
import test from "node:test";
import {readFile} from "node:fs/promises";
import {csv,report} from "../frontend/plant/report.mjs";
import {pilot} from "../frontend/plant/pilot.mjs";
import data from "../frontend/plant/data.json" with {type:"json"};

test("annual report redacts meters, binds fingerprints to readings and retains losses",async t=>{
  t.mock.method(globalThis,"fetch",async path=>new Response(await readFile(new URL(path,import.meta.resolve("../frontend/plant/report.mjs")))));
  const c=pilot(data.sites.fot);
  assert.equal(c.nodes.length,3);
  assert(!c.nodes.some(n=>n.kind==="Hostels"));
  c.nodes[0].meter=Array(8760).fill(1234.567);
  const make=()=>report("building","Study",c,{D:{npv:-9876,trace:[1234.567],violations:2}},data.weather.delhi,data.pack);
  const first=await make();
  assert.equal(first.scenario,(await make()).scenario);
  assert(!JSON.stringify(first).includes("1234.567"));
  assert(!csv(first).includes("1234.567"));
  assert(csv(first).includes("-9876"));
  assert.equal(first.annual.D.violations,2);
  c.nodes[0].meter[1]=0;
  assert.notEqual(first.scenario,(await make()).scenario);
});
