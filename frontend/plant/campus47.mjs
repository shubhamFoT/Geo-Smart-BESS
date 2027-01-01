// Only public presets cross the report boundary. Keep private overrides in memory.
import {pilot} from "./pilot.mjs";
import {validate} from "./engine.mjs";
import {study, design, price, annuity} from "./design.mjs";

export function scenario(data, id) {
  if (!["iitgn","north","building","jaipur","kochi","pune","mumbai"].includes(id))
    throw Error("Unknown institution or climate");
  const campus = ["iitgn","north"].includes(id) ? structuredClone(data.sites[id]) : pilot(data.sites.fot);
  if (!["iitgn","north","building"].includes(id)) campus.city=id;
  Object.assign(campus,{idle:.02,recovery:.15,controls:100000,exportLimit:0});
  return {
    version:"4.7.0-study.1", id, campus, existingStorage:null,
    climate:campus.city, year:2025, roofs:campus.nodes.map(()=>({
      gross:null, usable:.7, clearance:0, footprint:null, packing:.8,
      structure:"unknown", shade:0
    })),
    panel:"mono_perc", azimuth:180, pack:"lfp_tropic_max", tasks:[],
    policy:{mode:"none",credit:0,peakAdder:0},
    finance:{years:11, discount:.08, om:.01, kgPerKWh:.727},
    provenance:{weather:"Open-Meteo archive",demand:"synthetic gross before PV",
      topology:"assumed radial per account",prices:"illustrative INR",assets:"proposals except reported PV"}
  };
}

export function solar(array, panel, kwp, shade=0) {
  const scale = kwp*(1-shade);
  const monthly = array.monthly.map(n=>n*scale);
  const generation = monthly.reduce((a,b)=>a+b,0);
  return {kwp, generation, monthly, thermalKWh:array.thermalKWh*scale,
    specific:kwp ? generation/kwp : 0,
    perLayoutM2:kwp ? generation/kwp/panel.area_m2_per_kwp : 0,
    installedINR:panel.capex_ci_inr_per_kwp*kwp};
}

function range(value, lo=0, hi=1e8) {
  if(!Number.isFinite(value)||value<lo||value>hi) throw Error("Check input range "+lo+" to "+hi);
  return value;
}

// Catalogue area is a layout allowance. Packing represents additional obstructions only.
export function roof(b, r, panel) {
  const occupied=range(r.footprint ?? b.existing*8.6);
  const density=range(r.packing,.01,1)/range(panel.area_m2_per_kwp,.01);
  const usable=range(r.usable,.01,1), clearance=range(r.clearance);
  range(r.shade,0,1);
  const minimum=(occupied+range(b.extra)/density+clearance)/usable;
  const limit=r.gross==null ? null : Math.max(0,(range(r.gross)*usable-clearance-occupied)*density);
  if(b.extra && (r.structure==="blocked" || (limit!=null && b.extra>limit+1e-8)))
    throw Error(b.name+" needs "+Math.ceil(minimum)+" gross m² and structural clearance");
  return {name:b.name,minimum,limit,occupied,extra:b.extra,
    status:!b.extra?"no addition":limit==null||r.structure!=="approved"?"unknown":"within supplied limits"};
}

export function equivalent(kwp, base, alternative, basis) {
  if(basis==="roof") return kwp*base.area_m2_per_kwp/alternative.area_m2_per_kwp;
  if(basis==="budget") return kwp*base.capex_ci_inr_per_kwp/alternative.capex_ci_inr_per_kwp;
  if(basis==="kWp") return kwp;
  throw Error("Unknown comparison");
}
