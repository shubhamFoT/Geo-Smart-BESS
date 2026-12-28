// Stream only public central cases. Remove the proxy transfer penalty for
// the independent AC calculation. The slack supplies the solver's own losses.
import data from "../frontend/plant/data.json" with { type: "json" };
import { simulate } from "../frontend/plant/engine.mjs";
for (const site of ["iitgn", "north"]) {
  const c = data.sites[site];
  for (const mode of ["D", "E"]) {
    simulate(data, c, mode, 1, 365, (hour, account, xs) => {
      const pq = xs.map((x) => [
        x.demand + x.charge - x.discharge - x.pv + x.spill,
        x.demand,
      ]);
      console.log(JSON.stringify([site, mode, hour, account, pq]));
    });
  }
}
