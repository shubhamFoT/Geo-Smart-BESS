import {readFileSync,writeFileSync} from "node:fs";
import {scenario,report47,run,economics} from "../docs/plant/campus47.mjs";
const read=name=>JSON.parse(readFileSync("docs/plant/"+name+".json"));
const hw=read("hardware47"), geo=read("geography47"), data=read("data");
const climate=[];
for(const id of ["iitgn","north","building","jaipur","kochi","pune","mumbai"]){
  const s=scenario(data,id), w=read("solar47-"+s.climate);
  const start=performance.now();
  if(["iitgn","north","building"].includes(id)){
    const result=report47(s,hw,w,geo[s.climate],true);
    const exportDraft=structuredClone(s);
    exportDraft.campus.exportLimit=500;
    exportDraft.policy={mode:"billing",credit:2,peakAdder:0};
    const a0=run(exportDraft,hw,w,"A");
    const ex=economics(run(exportDraft,hw,w,"E"),a0,s);
    result.exportTrial={limit:500,credit:2,exported:ex.export,revenue:ex.revenue,npv:ex.npv,noCreditNPV:ex.noCreditNPV};
    for(const tree of ["docs","frontend"])
      writeFileSync(tree+"/plant/demo47-"+id+".json",JSON.stringify(result)+"\n");
    const {A,E,H}=result.rows;
    console.log(id,A.demand,E.npv,H.incrementalNPV,H.peakReduction,H.diagnosis,
      Math.round(performance.now()-start),"ms",Math.round(process.memoryUsage().rss/1048576),"MiB RSS");
  }
  if(!["iitgn","north"].includes(id)){
    const a=run(s,hw,w,"A"),e=economics(run(s,hw,w,"E"),a,s);
    climate.push({city:s.climate,demand:a.demand,yield:e.solar.specific,grid:e.grid,npv:e.npv});
  }
}
writeFileSync("reports/v4_7/climate.json",JSON.stringify(climate,null,2)+"\n");
