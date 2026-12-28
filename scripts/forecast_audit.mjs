import { study } from "../frontend/plant/design.mjs";
import data from "../frontend/plant/data.json" with { type: "json" };
import { writeFileSync } from "node:fs";
const results = [];
for (const [site, day, account] of [
  ["iitgn", 135, 1],
  ["north", 148, 2],
]) {
  for (const mode of ["G", "Q"]) {
    const r = {
      site,
      account,
      mode,
      priorMayPeak: 0,
      weeklyForecast: [],
      actual: [],
    };
    study(
      data,
      data.sites[site],
      mode,
      (i, a, xs, p, ac) => {
        if (a !== account) return;
        const d = Math.floor(i / 24),
          net = xs.reduce((s, x) => s + x.demand - x.pv, 0);
        if (d >= 120 && d < day)
          r.priorMayPeak = Math.max(r.priorMayPeak, ac.grid);
        if (d === day - 7) r.weeklyForecast.push(net);
        if (d === day) r.actual.push(net);
      },
      day + 1,
    );
    results.push(r);
  }
}
writeFileSync(
  "reports/v4_4/investigation/forecast.json",
  JSON.stringify(results, null, 2) + "\n",
);
