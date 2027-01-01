(() => {
  const base = new URL("../evidence/",document.currentScript?.src || location.href);
  const read = async file => {
    const r = await fetch(new URL(file+".json",base));
    if(!r.ok) throw Error(file);
    return r.json();
  };
  const fmt = n => n == null ? "—" : n.toLocaleString("en-IN",{maximumFractionDigits:2});
  // Markup comes exclusively from reviewed static files. Search terms never enter HTML.
  const source = s => `<article><small>${s.id} · ${s.status} · ${s.version || "edition unspecified"}</small>
    <h3><a target="_blank" rel="noopener" href="${s.url}">${s.title} ↗</a></h3>
    ${s.publisher} · ${s.publication || "date unknown"} · retrieved ${s.accessed}
    ${s.doi ? ` · <a href="https://doi.org/${s.doi}">DOI ${s.doi}</a>` : ""}
    <p>${s.claim} · ${s.section || "no section available"} · ${s.coverage} ${s.units || ""}</p>
    <p>${s.limitations} · ${s.reuse}</p>${s.sha256 ? "<code>SHA-256 "+s.sha256+"</code>":""}</article>`;
  const table = (headers,rows) => `<div class="scroll" tabindex="0"><table><thead><tr>${headers.map(h=>"<th>"+h+"</th>").join("")}</tr></thead>
    <tbody>${rows.map(row=>"<tr>"+row.map(n=>"<td>"+fmt(n)+"</td>").join("")+"</tr>").join("")}</tbody></table></div>`;
  async function mount(root) {
    const el=document.createElement("div");
    el.className="ev46";
    root.replaceChildren(el);
    el.innerHTML='<p role="status">Loading the local evidence snapshot…</p>';
    try {
      const [sources,inst,stress,rates]=await Promise.all(["sources","institutions","sensitivity","tariffs"].map(read));
      sources.push(...await read("campus47"));
      const cite = (...ids)=>ids.map(id=>source(sources.find(s=>s.id===id))).join("");
      const labels=["Institutional Data","Scientific Methods","Data Sources","Validation & Reproducibility","Limitations & Open Research"];
      el.innerHTML=`<small>STATIC SNAPSHOT · ${inst.version} · 31 DEC 2026</small>
        <div class="rail" role="tablist" aria-label="Evidence sections">${labels.map((t,i)=>`<button id="ev-tab-${i}" role="tab" aria-controls="ev-body">${t}</button>`).join("")}</div>
        <div class="sheet" role="tabpanel" id="ev-body" tabindex="0"></div>`;
      const tabs=[...el.querySelectorAll('[role=tab]')], body=el.querySelector("#ev-body");
      const views=[
        ()=>`<h2>IIT Gandhinagar</h2><p>Solar already supplies the campus grid. Existing research includes a 2 MW grid twin and a 20 kW hardware prototype. Our contribution is a matched, reproducible planning comparison.</p><details><summary>Prior work</summary>${cite("spel","solar","allocation")}</details><small>Official data · 4/4 annual fields · hourly meters unavailable</small>
          <p>Academic years from NIRF. Existing solar already feeds the campus grid. Approximate allocation is 190 kWp academic, 120 hostel and 190 carport.</p>
          ${table(["AY","Use kWh","RE kWh","kWp","Area ft²","Use Δ %","Area Δ %","Intensity Δ %","RE/use %","kWh/m²","kWh/kWp","CF %*"],inst.years.map(y=>Object.values(y)))}
          <p>*Calculated assuming 8,760 hours, constant nameplate and PV-only renewable output. Blank growth means no preceding year.</p>
          <h3>Calendar 2025 · synthetic installed case A</h3>
          ${table(["Scope","Demand kWh","PV kWh"],Object.entries(inst.baseline).map(([k,v])=>[k==="north"?"DU North":"IITGN",v.demand,v.pv]))}
          <p>Simulated IITGN demand is 4.256 GWh below AY 2024–25 use. Simulated PV exceeds reported renewable generation by 186 MWh. Unknown cutoffs, gross vs imported energy and equipment coverage prevent calibration.</p>
          <h3>University of Delhi · partial</h3><p>Daulat Ram reports 333 kWdc installed. Nine analytical accounts stay separate. No reconciled North Campus annual meter. Historical solar records for IIT Bombay and IISER Pune appear below. Directory templates do not automatically use those figures.</p>
          <a href="./plant/?demo=building">Inspect the proposed FoT building →</a> · three assumed zones, no DU hostels or private PG loads.
          ${cite("nirf","allocation","solar","north","hostel","drc","fot-building","iitb-roofs","iiser-roofs")}`,
        ()=>`<h2>From irradiance to the bill</h2><p>PV DC = nameplate × effective irradiance / 1000 × [1 + γ(Tcell − 25)]. SAPM estimates cell temperature from wind, sunlight and ambient temperature.</p>
          <p>Stored kWh change = ηin × charge − discharge / ηout for hourly energy. Reserve, headroom, power and heat constrain each step.</p>
          <p>Imports + PV + discharge = load + exports + spill + losses + charge. The AC study checks 0.95–1.05 pu on a synthetic radial network.</p>
          <p>NPV = sum of annual cash flows divided by (1 + discount rate) raised to each year. Include initial cost at year zero and replacement outlays when due.</p>
          <p>CO₂ tonnes = imported kWh × 0.000727. National average accounting cannot establish avoided marginal emissions.</p>${cite("pvlib","dispatch","dsm","sam","network","cea","trees","cqr")}`,
        ()=>`<h2>Source library</h2><div class="rail"><a download href="${base}references.bib">BibTeX bibliography</a><a download href="${base}ieee.txt">IEEE-style references</a><a download href="${base}sources.json">Full registry</a></div>
          <p>Bibliographies omit blocked and local records. The registry retains them for review.</p>
          <label>Search claims, authors or IDs <input type="search"></label><p role="status"></p><div class="results"></div>`,
        ()=>`<h2>Software reproduction</h2><p>Run <code>python -m scripts.verify_holdout</code> with the original grid. Synthetic annual savings R² is 0.9921 residential and 0.9887 industry. Corrected coverage is 85.17% and 84.55%. No field accuracy follows.</p>
          <h3>IITGN sensitivity · G vs A</h3><p>Run <code>node scripts/sensitivity46.mjs</code>. Each row changes one assumption. NPV includes expansion. 90 and 120 denote percent of reference, RTE is absolute. The yield proxy matches reported annual generation by construction.</p>
          ${table(["Variant","Grid kWh","Peak kW","NPV ₹","Flags","MAE kW"],stress.map(s=>[s.variant,s.grid,s.peak,s.npv,s.flags,s.mae]))}
          <p>Independent replay of legacy D found reverse flow in 155 IITGN hours and 2,195 DU account-hours. Do not infer export permission.</p>${cite("local-eval_report","local-data")}`,
        ()=>`<h2>Assumptions register</h2><p>Occupancy, cooling, pack ageing, forecast errors and prices are scenarios. Hourly shape and connectivity are model choices. Meter uncertainty is unknown. A one-week lag cannot anticipate special events. Compare matched intervals after metering.</p>
          <p>Require bills, single-line drawings, commissioning records and comfort constraints before procurement. No SAM equivalence, field trial or novelty established.</p>
          <h3>Illustrative tariff inputs</h3><p>${rates.replay}. Unknown effective years, tax and fixed charges. Confirm before prospective use. Edit campus prices in the VPP configuration.</p>
          ${table(["Region","Category","Import ₹/kWh","Demand ₹/kVA-mo","Export ₹/kWh"],rates.tariffs.map(t=>[t.region,t.category,t.energy,t.demand,t.export]))}
          <a href="${base}tariffs.json" download>Download schedules with time bands</a>
          <h3>Published historical extracts</h3><p>Partial charges only. No campus assignment or current rate inferred. Apparent energy (kVAh) cannot replace active energy (kWh).</p>
          ${table(["FY","Utility","Class","Energy","Fixed"],rates.historicalExtracts.map(t=>[t.effectiveFY,t.utility,t.category,t.energy+" "+t.energyUnit,t.fixed+" "+t.fixedUnit]))}
          ${cite("gerc","derc-fy22")}`
      ];
      function show(i){
        if(el.isConnected && location.hash.startsWith("#evidence"))
          history.replaceState(null,"","#evidence/"+i);
        tabs.forEach((t,j)=>{t.tabIndex=i===j?0:-1;t.setAttribute("aria-selected",String(i===j));});
        body.setAttribute("aria-labelledby",tabs[i].id);
        body.innerHTML=views[i]();
        if(i===2){
          const input=body.querySelector("input");
          input.oninput=()=>{
            const hits=sources.filter(s=>JSON.stringify(s).toLowerCase().includes(input.value.trim().toLowerCase()));
            body.querySelector("[role=status]").textContent=hits.length+" matching records";
            body.querySelector(".results").innerHTML=hits.map(source).join("");
          };
          input.oninput();
        }
      }
      tabs.forEach((t,i)=>{
        t.onclick=()=>show(i);
        t.onkeydown=e=>{
          const next={ArrowRight:(i+1)%5,ArrowLeft:(i+4)%5,Home:0,End:4}[e.key];
          if(next!=null){e.preventDefault();show(next);tabs[next].focus();}
        };
      });
      show(Number(location.hash.split("/")[1]||0));
    } catch {el.innerHTML='<p role="alert">Evidence snapshot unavailable. Reload from the static site.</p>';}
  }
  const metrics={
    planner:["Synthetic simulation","Annual savings holdout · residential R² 0.9921","1 − residual sum of squares / total sum of squares. Simulated 2023–25 inputs, 472 test rows. No field accuracy.","local-eval_report","cqr"],
    climate:["Historical reanalysis","11 anchor locations · 2023–25","Hourly gridded weather. Annual mean = sum of hourly readings / hours. Original model unspecified.","archive"],
    twin:["Research-based method","Mono PERC coefficient · −0.0038 / °C","Power multiplier = 1 + γ(Tcell − 25). Illustrative catalogue value at 2724050. No manufacturer qualification.","local-hardware_catalog","pvlib"],
    finance:["Illustrative assumption","Campus comparison discount · 8% per year","NPV = Σ cash flow / 1.08ʸ over years 0–11. The live financial lab uses its own editable terms. Confirm prices before investment.","local-data"],
    vpp:["Synthetic simulation","Campus design voltage band · 0.95–1.05 pu","Voltage pu = magnitude / nominal. Synthetic star feeder, calendar 2025. Residential feeder settings are separate.","network"],
    campus:["Official data","IITGN annual consumption · 15,964,751 kWh","AY 2024–25 aggregate. Intensity = use / built area. Meter boundary unresolved. No hourly validation.","nirf","solar"]
  };
  async function panel(key,live){
    const d=document.createElement("dialog");
    d.className="ev46";
    d.setAttribute("aria-label","Metric evidence");
    d.innerHTML='<form method="dialog"><button autofocus>Close</button></form><div role="status">Loading evidence…</div>';
    document.body.append(d);
    d.onclose=()=>d.remove();
    d.onkeydown=e=>{if(e.key==="Escape"){e.preventDefault();d.close();d.remove();}};
    d.showModal();
    const box=d.querySelector("div");
    try {
      const records=await read("sources");
      const [kind,title,note,...ids]=live||metrics[key];
      box.innerHTML=`<p class="kind">${kind}</p><h2>${title}</h2><p>${note}</p>`+
        ids.map(id=>source(records.find(s=>s.id===id))).join("");
    } catch {box.textContent="Source unavailable in this snapshot.";}
  }
  window.Evidence={mount,read,source,panel,metrics};
})();
