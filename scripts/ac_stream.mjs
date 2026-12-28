import { writeSync } from "node:fs";
import data from "../frontend/plant/data.json" with { type: "json" };
import { study, design } from "../frontend/plant/design.mjs";
import { simulate } from "../frontend/plant/engine.mjs";
for (const site of ["iitgn", "north"]) {
  const c = data.sites[site];
  for (const label of [
    "A",
    "C",
    "B",
    "D",
    "J",
    "P",
    "V",
    "L",
    "G",
    "Q",
    "U",
    "O",
    "S",
    "K",
    "H",
    "peakPolicy",
    "localPeak",
    "permitted",
  ]) {
    const cfg =
      label === "permitted"
        ? design(c, { exportLimit: 50 })
        : label.length > 1
          ? design(c, { priority: "peak" })
          : c;
    const mode =
      { peakPolicy: "G", localPeak: "L", permitted: "G" }[label] ?? label;
    study(data, cfg, mode, (idx, a, xs, p, ac) => {
      const row = [site, label, idx, a, ac.grid, p, xs.map((x) => x.demand)];
      writeSync(1, JSON.stringify(row) + "\n");
    });
  }
  // Separate the fixed-loss scheduling error from actual feeder losses.
  simulate(data, c, "D", 1, 365, (idx, a, xs) => {
    const p = xs.map((x) => x.demand + x.charge - x.discharge - x.pv + x.spill);
    writeSync(
      1,
      JSON.stringify([
        site,
        "original",
        idx,
        a,
        null,
        p,
        xs.map((x) => x.demand),
      ]) + "\n",
    );
  });
}
