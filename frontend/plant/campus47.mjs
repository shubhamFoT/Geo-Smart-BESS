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
