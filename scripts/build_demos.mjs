import { compare, validate } from "../frontend/plant/engine.mjs";
import data from "../frontend/plant/data.json" with {type:"json"};
import { gzipSync } from "node:zlib";
import { writeFileSync } from "node:fs";
for(const site of ["iitgn","north","fot"]) {
  const c = data.sites[site];
  validate(c,data);
  const result = compare(data,c,11);
  for(const {trace,daily} of Object.values(result)) {
    if(trace.length!==24 || daily.length!==365) throw Error("Incomplete campus run");
    for(const {nodes} of trace) for(const n of nodes)
      if(!Number.isFinite(n.demand) || n.demand<0) throw Error("Invalid demand");
  }
  writeFileSync("frontend/plant/"+site+".json.gz",gzipSync(JSON.stringify({c,result}),{level:9}));
}
