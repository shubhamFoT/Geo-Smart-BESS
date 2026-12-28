import assert from "node:assert/strict";
import test from "node:test";
import data from "../frontend/plant/data.json" with { type: "json" };
import {
  study,
  design,
  price,
  frontier,
  radial,
} from "../frontend/plant/design.mjs";
import { shave } from "../frontend/plant/engine.mjs";
import ac from "../reports/v4_4/investigation/independent-ac.json" with { type: "json" };
import milp from "../reports/v4_4/investigation/milp.json" with { type: "json" };
import peaks from "../reports/v4_4/investigation/peaks.json" with { type: "json" };

function fixture() {
  const d = structuredClone(data),
    c = d.sites.iitgn;
  c.nodes = c.nodes.slice(0, 2);
  const w = d.weather[c.city];
  w.temp.fill(25);
  w.pv.fill(0);
  w.pv[12] = 1;
  for (const b of c.nodes)
    Object.assign(b, {
      lighting: 0,
      hvac: 0,
      fans: 0,
      lab: 0,
      plugs: 0,
      count: 1,
      critical: 2,
      extra: 0,
      existing: 0,
      capacity: 0,
      power: 0,
      etaIn: 1,
      etaOut: 1,
      reserve: 0.2,
    });
  Object.assign(c.nodes[0], { existing: 8 });
  Object.assign(c.nodes[1], { capacity: 5, power: 2.5 });
  return { d, c, w };
}
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, a + " vs " + b);
test("two loads of 2, 8 solar, 2.5 kW remote inverter", () => {
  const { d, c } = fixture();
  const joint = study(d, c, "P", null, 1);
  near(joint.charge, 2.5);
  near(joint.spill, 1.5);
  near(joint.discharge, 2.5);
  near(joint.balance, 0);
  near(joint.inventory, 0);
  near(study(d, c, "V", null, 1).charge, 0);
  c.transfer = 3;
  near(study(d, c, "P", null, 1).charge, 1);
  c.nodes[0].account = 2;
  near(study(d, c, "P", null, 1).charge, 0);
});
test("known peak from an isolated 4 kWh pulse and bounded peak shaving", () => {
  const { d, c } = fixture();
  c.nodes[0].meter = Array(8760).fill(2);
  c.nodes[0].meter[17] = 12;
  let grid;
  study(
    d,
    c,
    "J",
    (i, a, xs, p) => {
      if (i === 17) grid = p.reduce((x, y) => x + y);
    },
    1,
  );
  near(grid, 11.5);
  near(shave([15, 11, ...Array(22).fill(0)], 0, 6, 8), 5);
  near(shave([15, 11, ...Array(22).fill(0)], 0, 6, 3), 3);
});
test("causal actions unaffected by arbitrary future temperature, load and PV", () => {
  for (const mode of ["P", "G", "L", "V", "Q", "U"]) {
    const d = structuredClone(data),
      c = d.sites.iitgn,
      w = d.weather[c.city];
    c.nodes[1].meter = Array(8760).fill(500);
    const prefix = () => {
      const values = [];
      study(
        d,
        c,
        mode,
        (i, a, xs) => {
          if (i <= 254)
            values.push(
              xs.map((x) => [x.charge, x.discharge, x.stored, x.temp, x.spill]),
            );
        },
        11,
      );
      return values;
    };
    const before = prefix();
    w.temp.fill(49, 255);
    w.pv.fill(0.6, 255);
    c.nodes[1].meter.fill(2700, 255);
    assert.deepEqual(prefix(), before);
  }
});
test("AC sign and export budget, infeasibility and lifecycle ranking", () => {
  const { d, c } = fixture();
  const a = radial([100], [100], [c.nodes[0]], 5000);
  assert(a.grid > 100 && a.low < 1);
  c.exportLimit = 1;
  const r = study(d, c, "P", null, 1);
  assert(r.export > 0 && r.export < 1 && !r.flags);
  c.transformer = 1;
  assert(study(d, c, "P", null, 1).flags > 0);
  const base = {
    npv: 0,
    wear: 0,
    utilization: 1,
    shave: 0,
    capex: 0,
    ok: true,
  };
  assert.deepEqual(
    frontier(
      [
        base,
        { ...base, npv: -1 },
        { ...base, ok: false, npv: 200 },
        { ...base, npv: 100, capex: 50 },
      ],
      0,
    ),
    [base],
  );
});
test("central storage stays inside each meter and inactivity preserves service", () => {
  const c = design(data.sites.north, { central: true, availability: 0 });
  assert.equal(c.nodes.filter((b) => b.capacity).length, 4);
  const r = study(data, c, "Q", null, 3);
  near(r.charge + r.discharge, 0);
  near(r.balance, 0);
});
test("original boundary and independent AC benchmark retain zero and negative outcomes", () => {
  for (const site of ["iitgn", "north"]) {
    const r = ac[site + "-G"];
    assert(!r.excess && !r.overload && r.error_kw < 1e-6);
    assert(
      ac[site + "-permitted"].reversals > 0 && !ac[site + "-permitted"].excess,
    );
    assert.equal(
      ac[site + "-original"].reversals,
      site === "iitgn" ? 155 : 2195,
    );
    assert(milp[site + "-precharge"].acPeak < milp[site + "-surplus"].acPeak);
  }
  near(peaks.iitgn.B.peak, peaks.iitgn.D.peak);
  const { d, c } = fixture();
  const a = study(d, c, "A", null, 2);
  near(price(a, a).npv, 0);
});
