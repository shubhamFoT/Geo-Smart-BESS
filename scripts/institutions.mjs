import {writeFileSync} from "node:fs";
import assert from "node:assert/strict";
import archived from "../reports/v4_4/results.json" with {type:"json"};
const rows = [
  ["2022–23",12117504,635709,500,1887129],
  ["2023–24",14372559,650159,500,2169552],
  ["2024–25",15964751,626501,500,2169552],
];
const years = rows.map(([year,kWh,renewable,kWp,ft2],i)=>{
  const previous=rows[i-1];
  const growth=(value,base)=>i?100*(value/base-1):null;
  return {year,kWh,renewable,kWp,ft2,
    growthPct:growth(kWh,previous?.[1]),areaGrowthPct:growth(ft2,previous?.[4]),
    intensityGrowthPct:growth(kWh/ft2,i && previous[1]/previous[4]),
    renewablePct:100*renewable/kWh,kWhPerM2:kWh/(ft2*.09290304),
    kWhPerKWp:renewable/kWp,capacityPct365:100*renewable/(8760*kWp)};
});
const baseline = Object.fromEntries(["iitgn","north"].map(site=>{
  const {demand,pv}=archived[site].central.A;
  return [site,{demand,pv}];
}));
assert.equal(190+120+190, years[2].kWp);
assert.equal(years[2].kWhPerKWp,1253.002);
assert.equal(years[2].growthPct,years[2].intensityGrowthPct);
assert.equal(Math.round(baseline.north.demand/1000),8128);
writeFileSync("frontend/evidence/institutions.json",JSON.stringify({version:"4.6.0-study.1",source:"nirf",years,baseline},null,2)+"\n");
