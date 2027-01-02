import {strategy} from "../docs/plant/strategy471.mjs";
import {readFileSync,writeFileSync} from "node:fs";
const get=name=>JSON.parse(readFileSync("docs/plant/"+name+".json"));
for(const id of ["iitgn","north","building"]){
 const d=get("demo47-"+id);
 const plan=strategy(d.inputs,get("hardware47"),get("solar47-"+d.inputs.climate),d);
 console.log(id,plan.best.id,plan.best.key,plan.best.npv,plan.storageDelta);
 for(const tree of ["docs","frontend"])writeFileSync(tree+"/plant/plan471-"+id+".json",JSON.stringify(plan)+"\n");
}
