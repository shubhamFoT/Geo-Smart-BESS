import { simulate, limit } from "../frontend/plant/engine.mjs";
import data from "../frontend/plant/data.json" with { type: "json" };
import { writeFileSync } from "node:fs";
const result = {};
for (const key of ["iitgn", "north"]) {
  const c = data.sites[key],
    w = data.weather[c.city],
    out = (result[key] = {});
  for (const mode of ["A", "C", "B", "D", "E"]) {
    const grid = new Float64Array(8760);
    const r = simulate(data, c, mode, 1, 365, (i, a, xs) => {
      for (const x of xs) grid[i] += x.grid;
    });
    const i = grid.indexOf(r.peak),
      day = 1 + Math.floor(i / 24),
      h = i % 24;
    const { trace } = simulate(data, c, mode, day, day);
    const peak = trace[h].nodes.map((x, j) => {
      const b = c.nodes[j],
        prev = trace[h - 1]?.nodes[j];
      return {
        ...x,
        name: b.name,
        account: b.account,
        opening: prev?.stored ?? x.floor,
        kwLimit: x.floor ? limit(prev.temp, w.temp[i], b, data.pack) : 0,
      };
    });
    out[mode] = {
      hour: i,
      ist: new Date(Date.UTC(2025, 0, 1, i)).toISOString().slice(0, 16),
      peak: r.peak,
      bill: r.bill,
      ambient: w.temp[i],
      annualShared: r.shared,
      monthly: r.accounts.map((a) => a.peaks),
      nodes: peak,
      links: trace[h].links,
      day: trace.map(({ nodes }) =>
        Object.fromEntries(
          [
            "grid",
            "demand",
            "pv",
            "charge",
            "discharge",
            "stored",
            "sent",
            "spill",
          ].map((k) => [k, nodes.reduce((s, n) => s + n[k], 0)]),
        ),
      ),
    };
    console.log(key, mode, out[mode].ist, r.peak, r.bill, out[mode].day[h]);
  }
}
writeFileSync(
  "reports/v4_4/investigation/peaks.json",
  JSON.stringify(result, null, 2) + "\n",
);
