// Same fixed forcing, two numerical schemes. This does not execute SAM.
import {thermal} from "../frontend/plant/engine.mjs";
import data from "../frontend/plant/data.json" with {type:"json"};
import assert from "node:assert/strict";
const k=data.pack, b=data.sites.iitgn.nodes.find(n=>n.capacity>0);
const watts=b.power*1000*5.12/b.capacity;
const equilibrium=35+(watts/k.v_nom)**2*k.rint_ohm*k.rth_k_per_w;
const result=thermal(30,35,b.power,b,k);
const trapezoid=n=>{
  const z=3600/(2*n*k.c_j_per_k*k.rth_k_per_w);
  return equilibrium+(30-equilibrium)*((1-z)/(1+z))**n;
};
assert(Math.abs(trapezoid(60)-result)<.001);
console.log({exact:result,oneStep:trapezoid(1),sixtySteps:trapezoid(60)});
