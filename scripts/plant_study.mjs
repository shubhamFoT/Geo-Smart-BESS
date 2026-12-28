import { compare, simulate } from "../frontend/plant/engine.mjs";
import data from "../frontend/plant/data.json" with { type: "json" };
import { writeFileSync } from "node:fs";
const out = {},
  perf = {};
const variants = {
  central: {},
  occupied: { daytime: 1 },
  solar: { pvFactor: 0.5 },
  battery: { batteryFactor: 2 },
  tariff: { rate: 4, demand: 100 },
  bottleneck: { transfer: 50 },
  overload: { transformer: 400 },
  noExpansion: { pvFactor: 0 },
  connected: { networkCost: 10000000, connected: true },
};
for (const [key, c] of Object.entries(data.sites)) {
  out[key] = {};
  for (const [label, params] of Object.entries(variants)) {
    if (
      (key === "fot" && label !== "central") ||
      (key !== "north" && params.connected)
    )
      continue;
    const test = structuredClone({ ...c, ...params });
    for (const b of test.nodes) {
      b.extra *= params.pvFactor ?? 1;
      b.capacity *= params.batteryFactor ?? 1;
      b.power *= params.batteryFactor ?? 1;
      if (params.connected) b.account = 1;
    }
    let t = performance.now();
    const r = compare(data, test);
    const elapsed = performance.now() - t;
    for (const x of Object.values(r)) {
      delete x.trace;
      delete x.daily;
      if (label !== "central") delete x.accounts;
    }
    out[key][label] = r;
    console.log(key, label, r.D.chargeDay, r.B.bill - r.D.bill, elapsed);
    if (label === "central") {
      t = performance.now();
      simulate(data, c, "D", 1, 1);
      perf[key] = {
        annualTenCasesMs: elapsed,
        firstDayMs: performance.now() - t,
      };
    }
    writeFileSync(
      "reports/v4_4/results.json",
      JSON.stringify(out, null, 2) + "\n",
    );
  }
}
writeFileSync(
  "reports/v4_4/performance.json",
  JSON.stringify(
    {
      ...perf,
      peakRSSKiB: process.resourceUsage().maxRSS,
      node: process.version,
    },
    null,
    2,
  ) + "\n",
);
