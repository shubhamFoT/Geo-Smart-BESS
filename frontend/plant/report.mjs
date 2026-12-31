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

// Build the print view from text nodes so edited group names cannot become markup.
export function printView(record,labels) {
  const view=document.createElement("div");
  view.id="printStudy";
  function add(tag,text,parent=view){
    const el=document.createElement(tag);
    el.textContent=text;
    parent.append(el);
    return el;
  }
  function grid(head,rows){
    const table=add("table","");
    for(const row of [head,...rows]){
      const tr=add("tr","",table);
      for(const v of row) add(row===head?"th":"td",typeof v==="number"?v.toLocaleString("en-IN",{maximumFractionDigits:2}):v,tr);
    }
  }
  add("small","GEO-SMART BESS   /   CAMPUS STUDY   /   "+record.version);
  add("h1",record.title);
  add("p","Scenario "+record.scenario+" • Engine "+record.engineCommit);
  const {inputs,weather,annual}=record;
  add("p",weather.city+" • Open-Meteo archive • 2025 IST • weather SHA-256 "+weather.seriesSHA256);
  add("p",inputs.nodes.some(n=>n.meter)?"Includes user-supplied gross load. Private readings omitted.":"Synthetic schedules. No measured campus savings.");
  add("p",record.network+" "+record.tariff+" "+record.units);
  add("p","Assumed ₹"+inputs.rate+"/kWh and ₹"+inputs.demand+"/kVA-month. Transfer limit "+inputs.transfer+" kW. Transformer "+inputs.transformer+" kVA.");
  add("h2","Annual comparison");
  const entries=Object.entries(annual);
  grid(["Case","Use","PV","Grid in","Out","Peak","Flags","Bill","NPV"],
    entries.map(([id,r])=>[id,r.demand,r.pv,r.grid,r.export,r.peak,r.violations,r.bill,r.npv]));
  add("p",record.boundary);
  grid(["Controller","Shared","Saved","Shift","Throughput","Spill","t CO₂"],
    entries.map(([id,r])=>[id+" "+labels[id],r.shared,r.saved,r.shift,r.throughput,r.spill,r.co2]));
  add("h2","Input groups").style.breakBefore="page";
  grid(["Group","Account","Count","Occupancy","PV kWp","Add kWp","Pack kWh","Power kW"],
    inputs.nodes.map(n=>[n.name,n.account,n.count,n.occupancy,n.existing,n.extra,n.capacity,n.power]));
  if(Array.isArray(record.institutionalContext)){
    add("h2","Reported academic years • NIRF 2026");
    grid(["AY","Electricity kWh","Renewable kWh","kWp","Area ft²"],record.institutionalContext.map(y=>[y.year,y.kWh,y.renewable,y.kWp,y.ft2]));
    add("p","Unresolved coverage and dates prevent direct calibration.");
  } else add("p",record.institutionalContext);
  add("p",record.uncertainty);
  if(record.stockSensitivity)grid(["Stock G vs A","Import kWh","Peak kW","NPV ₹","Flags"],
    record.stockSensitivity.map(r=>[r.variant,r.grid,r.peak,r.npv,r.flags]));
  add("h2","References and data provenance").style.breakBefore="page";
  add("p","See study JSON for full configuration, fingerprints and limitations.");
  for(const s of record.references.filter(s=>!s.sha256)){
    const p=add("p",s.publisher+" ("+(s.publication||"n.d.")+"). "+s.title+". "+s.section+". ");
    add("a",s.doi||s.url,p).href=s.url;
  }
  return view;
}
