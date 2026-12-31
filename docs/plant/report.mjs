const digest = async obj => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",
  new TextEncoder().encode(JSON.stringify(obj)))),n=>n.toString(16).padStart(2,"0")).join("");

export async function report(site,title,config,results,weather,pack) {
  const [sources,institutions,stress] = await Promise.all(["sources","institutions","sensitivity"].map(async name=>{
    const response=await fetch("../evidence/"+name+".json");
    if(!response.ok) throw Error("Evidence file missing");
    return response.json();
  }));
  const inputs=structuredClone(config);
  const scenario=await digest({site,config,weather,pack,engine:"905e394"});
  for(const b of inputs.nodes) if(b.meter) b.meter="Private gross readings omitted. Supply original file to reproduce.";
  const annual={};
  for(const [key,{trace,daily,...summary}] of Object.entries(results)) annual[key]=summary;
  return {
    scenario,version:"4.6.0-study.1",engineCommit:"905e394",site,title,inputs,pack,
    weather:{city:inputs.city,year:2025,zone:"Asia/Kolkata",provider:"Open-Meteo archive",seriesSHA256:await digest(weather)},
    institutionalContext:site==="iitgn"?institutions.years:site==="north"?"Daulat Ram College 333 kWdc (drc). No aggregate meter.":"No matched annual data",
    network:"Synthetic account partitions. Legacy transfer loss, proxy limits. AC feasibility requires separate study.",
    tariff:"Editable illustrative INR/kWh and INR/kVA-month, PF 0.95. No export credit.",
    units:"Annual energy kWh, peak kW, bills and 11-year NPV INR at 8%, CO2 tonnes at CEA FY23–24 average.",
    boundary:"Simulation only. Saved = idle energy removed. Shift = rescheduled. Shared = received PV. Throughput = charge + discharge.",
    annual,uncertainty:"No measured intervals. Attached sensitivity, if present, refers only to the stock IITGN AC design, independent of edits.",
    stockSensitivity:site==="iitgn"?stress:null,references:sources.filter(s=>s.status!=="blocked")
  };
}
export function csv(record){
  const rows=[["scenario","section","field","json_value"]];
  for(const [field,value] of Object.entries(record)){
    if(field==="annual"){
      for(const [key,caseData] of Object.entries(value))
        for(const [name,v] of Object.entries(caseData)) rows.push([record.scenario,key,name,JSON.stringify(v)]);
    } else rows.push([record.scenario,"metadata",field,JSON.stringify(value)]);
  }
  return rows.map(row=>row.map(cell=>'"'+cell.replaceAll('"','""')+'"').join(",")).join("\r\n");
}
