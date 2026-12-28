const $ = id => document.getElementById(id);
const fleet = new URLSearchParams(location.search).has("fleet");
const fmt = n => n == null ? "—" : n.toLocaleString("en-IN", {maximumFractionDigits:2});
const cards = entries => entries.map(([k,v]) => `<div class="metric">${k}<b>${fmt(v)}</b></div>`).join("");
const colors = ["#215da1","#006959","#a84d00"];
function render(d) {
  const rows = d.hourly;
  if (rows.length !== 24 || d.date !== "2025-06-17") throw Error();
  $("title").textContent = fleet ? "Residential VPP · 30,000 homes" : "Residential Digital Twin";
  $("scope").textContent = fleet
    ? "10,000 solar homes with storage · 3 kWp and 5.12 kWh each. Negative feeder power indicates export."
    : "510 kWh/month · 3 kWp solar · 5.12 kWh LFP · Net billing";
  $("inputs").textContent = JSON.stringify([d.configuration,d.metadata],null,2);
  $("live").href = "../?workspace=" + (fleet ? "vpp" : "twin");
  const series = fleet
    ? ["baseline","independent","coordinated"].map(k => [k+" · kW",rows.map(row=>row[k].feeder_kw)])
    : [["Load","load_kw"],["Solar","pv_kw"],["Grid in","grid_import_kw"]].map(([name,k])=>[name+" · kW",rows.map(row=>row[k])]);
  const values = series.flatMap(([,v])=>v);
  const low = Math.min(0,...values), high = Math.max(1,...values);
  const x = h => 86+h*33, y = v => 230-170*(v-low)/(high-low);
  $("chart").innerHTML = `<svg viewBox="0 0 880 270" role="img" aria-label="Hourly power, values in table below">
    ${[low, (high+low)/2, high].map(v=>`<text x="76" y="${y(v)+5}" text-anchor="end">${fmt(v)}</text><path d="M86 ${y(v)}H845" stroke="#ccdbe6"/>`).join("")}
    ${series.map(([label,v],i)=>`<text x="${86+245*i}" y="28" fill="${colors[i]}">${label}</text>
    <polyline fill="none" stroke="${colors[i]}" stroke-width="3" stroke-dasharray="${["none","9 4","3 3"][i]}" points="${v.map((n,h)=>x(h)+","+y(n)).join(" ")}"/>`).join("")}
    ${[0,4,8,12,16,20,23].map(h=>`<text x="${x(h)}" y="258" text-anchor="middle">${h}h</text>`).join("")}
    <path id="cursor" d="M0 45V235" stroke="#0f2740" stroke-width="2"/></svg>`;
  const annual = d.annual_kpis;
  $("money").innerHTML = cards(fleet
    ? Object.entries(d.annual_summary).map(([k,v])=>[k+" peak · MW",v.peak_import_mw])
    : [["Capex · ₹",annual.total_capex_inr],["Annual savings · ₹",annual.annual_saving_inr],["Simple payback · years",annual.simple_payback_yr]]);
  $("basis").textContent = fleet ? d.metadata.dispatch : "Illustrative system economics including solar. Hardware validation pending.";
  const hour = $("hour");
  function frame() {
    const h = +hour.value, row = fleet ? rows[h].coordinated : rows[h];
    $("time").textContent = String(h).padStart(2,"0")+":00 IST";
    $("cursor").setAttribute("transform", "translate("+x(h)+",0)");
    $("stats").innerHTML = cards([["Solar · kW",row.pv_kw],["Load · kW",row.load_kw],["Charging · kW",row.charge_kw],["Discharging · kW",row.discharge_kw],["End SOC · %",row.soc_pct]]);
    $("values").innerHTML = "<thead><tr>"+series.map(([k])=>"<th>"+k+"</th>").join("")+"</tr></thead><tbody><tr>"+series.map(([,v])=>"<td>"+fmt(v[h])+"</td>").join("")+"</tr></tbody>";
  }
  let timer;
  hour.oninput = frame;
  $("play").onclick = () => {
    if (timer) { clearInterval(timer); timer = null; }
    else timer = setInterval(()=>{ hour.value = (+hour.value+1)%24; frame(); },1200);
    $("play").textContent = timer ? "Pause" : "Play";
  };
  frame();
  $("status").textContent = "Precomputed demo · Archived weather and synthetic loads · Fixed inputs" + (fleet ? " · Hourly cards show coordinated dispatch" : "");
  $("output").hidden = false;
}
try {
  render(await (await fetch(fleet ? "fleet.json?v=450" : "twin.json?v=450")).json());
} catch {
  $("status").textContent = "Saved result unavailable. Reload to retry.";
}
