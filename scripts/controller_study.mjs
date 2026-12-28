import data from "../frontend/plant/data.json" with { type: "json" };
import {
  study,
  controllers,
  price,
  design,
  frontier,
} from "../frontend/plant/design.mjs";
import { writeFileSync } from "node:fs";
const path = "reports/v4_4/investigation/";
const save = (key, x) =>
  writeFileSync(path + key + ".json", JSON.stringify(x, null, 2) + "\n");
for (const key of ["iitgn", "north"]) {
  const config = data.sites[key],
    r = {},
    days = {};
  const candidates = {
    ...Object.fromEntries(
      Object.keys(controllers).map((m) => [m, [config, m]]),
    ),
    peakPolicy: [design(config, { priority: "peak" }), "G"],
    localPeak: [design(config, { priority: "peak" }), "L"],
    existingTasks: [design(config, { pv: 0 }), "S"],
    existingIdle: [design(config, { pv: 0 }), "K"],
    existingJoint: [design(config, { pv: 0 }), "P"],
    existingLocal: [design(config, { pv: 0 }), "V"],
  };
  if (key === "north") {
    const connected = structuredClone(config);
    connected.nodes.forEach((n) => (n.account = 1));
    connected.networkCost = 1e7;
    candidates.hypothetical = [connected, "P"];
  }
  for (const [label, [c, m]] of Object.entries(candidates)) {
    const day = key === "iitgn" ? 135 : 148,
      trace = [];
    const outcome = study(data, c, m, (i, a, xs, p, ac) => {
      if (Math.floor(i / 24) !== day) return;
      const row = (trace[i % 24] ??= {
        grid: 0,
        demand: 0,
        pv: 0,
        charge: 0,
        discharge: 0,
        stored: 0,
      });
      row.grid += Math.max(0, ac.grid);
      for (const x of xs)
        for (const k of ["demand", "pv", "charge", "discharge", "stored"])
          row[k] += x[k];
    });
    days[label] = trace;
    r[label] = price(outcome, r.A ?? outcome);
    console.log(
      key,
      label,
      outcome.bill,
      outcome.peak,
      outcome.miss,
      outcome.flags,
    );
  }
  save(key + "-annual", r);
  save(key + "-days", days);
  const variants = [];
  for (const pv of [0, 0.5, 1, 1.5])
    for (const storage of [0, 0.5, 1, 2]) variants.push({ pv, storage });
  for (const [k, values] of Object.entries({
    inverter: [0.5, 1.25],
    central: [true],
    reserve: [0.1, 0.45],
    transfer: [0, 50, 500],
    availability: [0, 0.5],
    daytime: [0.25, 1],
    offset: [-1, 1],
    transformer: [400],
    exportLimit: [50],
    ...(key === "iitgn" ? { hostel: [0, 0.5, 1] } : {}),
  }))
    for (const value of values) variants.push({ [k]: value });
  const rows = [];
  for (const options of variants) {
    const c = design(config, options);
    const record = { options };
    const anchor = [
      "offset",
      "daytime",
      "transfer",
      "exportLimit",
      "transformer",
    ].some((k) => Object.hasOwn(options, k))
      ? study(data, c, "A")
      : r.A;
    record.baseline = { bill: anchor.bill, peak: anchor.peak };
    for (const m of ["B", "V", "P", "G", "Q"]) {
      const a = price(study(data, c, m), anchor);
      delete a.accounts;
      record[m] = a;
    }
    rows.push(record);
  }
  const pareto = frontier(rows.slice(0, 16).map((x) => x.G));
  save(
    key + "-surface",
    rows.map((x, i) => ({ ...x, pareto: i < 16 && pareto.includes(x.G) })),
  );
}
