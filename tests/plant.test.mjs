import test from "node:test";
import assert from "node:assert/strict";
import data from "../frontend/plant/data.json" with { type: "json" };
import results from "../reports/v4_4/results.json" with { type: "json" };
import { simulate, limit, shave, compare } from "../frontend/plant/engine.mjs";
const site = () => structuredClone(data.sites.iitgn);
const run = (c, mode = "D") => simulate(data, c, mode, 11, 11);
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-5, a + " vs " + b);
test("shared bus uses existing PV before controller and reconciles all levels", () => {
  const c = site();
  for (const mode of ["A", "C", "B", "D", "F", "I"]) {
    const x = run(c, mode);
    assert(x.shared > 0);
    near(x.grid + x.pv, x.demand + x.export + x.spill + x.loss + x.storageLoss);
    near(
      x.accounts.reduce((a, b) => a + b.imports, 0),
      x.grid,
    );
    near(x.self, x.local + x.shared + x.charge);
    for (const { links, nodes } of x.trace) {
      for (const l of links) near(l.sent * 0.98, l.received);
      for (const [i, n] of nodes.entries()) {
        near(
          n.sent,
          links.filter((l) => l.from === i).reduce((v, l) => v + l.sent, 0),
        );
        near(
          n.received,
          links.filter((l) => l.to === i).reduce((v, l) => v + l.received, 0),
        );
        near(
          n.pv + n.grid + n.received + n.discharge,
          n.demand + n.sent + n.charge + n.export + n.spill,
        );
        assert(
          n.stored >= n.floor - 1e-7 && n.stored <= c.nodes[i].capacity + 1e-7,
        );
        assert(n.charge * n.discharge === 0 && n.demand >= n.essential - 1e-8);
      }
    }
    for (const n of x.trace.at(-1).nodes) near(n.stored, n.floor);
  }
});
test("no generation, no storage, no tasks, lost availability and isolated meters", () => {
  let c = site();
  c.nodes.forEach((n) => (n.existing = n.extra = 0));
  let x = run(c);
  near(x.grid, x.demand);
  near(x.discharge, 0);
  c = site();
  c.nodes.forEach((n) => (n.capacity = 0));
  c.flexible = 0;
  near(run(c, "I").shift, 0);
  near(run(c).grid, run(c, "C").grid);
  c = site();
  c.nodes.forEach((n, i) => {
    n.account = i + 1;
    n.available = 0;
  });
  x = run(c);
  near(x.shared + x.remoteCharge + x.packShared + x.discharge, 0);
  c = site();
  c.transfer = 1;
  c.exportLimit = 2;
  x = run(c);
  assert(x.export > 0 && x.spill > 0);
  for (const f of x.trace)
    assert(f.links.reduce((s, l) => s + l.sent, 0) <= 1 + 1e-7);
});
test("full, depleted, thermal cutoff and protected surprise load", () => {
  const c = site(),
    b = c.nodes[0];
  assert(limit(55, 30, b, data.pack) < limit(25, 30, b, data.pack));
  near(limit(60, 25, b, data.pack), 0);
  c.nodes.forEach((n) => (n.reserve = 1));
  near(run(c).throughput, 0);
  b.meter = Array(8760).fill(0);
  b.meter[240] = 8500;
  let x = run(c, "I");
  assert(x.violations > 0);
  near(x.trace[0].nodes[0].essential, 8500);
  near(x.trace[0].nodes[0].discharge, 0);
  b.meter.pop();
  assert.throws(() => run(c));
});
test("peak water filling, occupancy and prior-day errors", () => {
  near(shave([10, 8, ...Array(22).fill(0)], 0, 4, 6), 3);
  const c = site(),
    x = run(c);
  assert.notEqual(run(c, "F").grid, x.grid);
  c.daytime = 1;
  assert(run(c).demand > x.demand);
  c.events = ["01-11"];
  c.exams = ["01-10"];
  assert(run(c).demand > x.demand);
});
test("recompute IITGN annual record and discounted cash identities", () => {
  const r = compare(data, site(), 11);
  for (const [mode, x] of Object.entries(r)) {
    near(x.bill, results.iitgn.central[mode].bill);
    near(
      x.npv,
      -x.capex +
        x.cash.slice(1).reduce((v, n, i) => v + n / 1.08 ** (i + 1), 0),
    );
    near(x.energyCost + x.demandCost, x.bill);
    near(x.saving, r.A.bill - x.bill);
    near(x.demand + x.saved, r.A.demand);
  }
  near(r.D.pv, r.B.pv);
  near(r.D.demand, r.B.demand);
  near(r.C.shared, r.D.shared);
  assert(r.D.npv < r.C.npv);
});
