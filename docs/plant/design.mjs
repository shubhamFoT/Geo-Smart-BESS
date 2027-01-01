// V4.4 investigation. All power in kW. One loss model per experiment.
// Use branch losses at the slack, never the legacy transfer penalty as well.
import {
  simulate,
  profile,
  schedule,
  thermal,
  limit,
  validate,
  shave,
} from "./engine.mjs";
const { min, max, abs, sqrt } = Math;
const sum = (a, f) => a.reduce((s, x, i) => s + f(x, i), 0);
export const controllers = {
  A: "Installed PV",
  C: "Expanded PV",
  B: "Independent",
  D: "Legacy heuristic",
  J: "Joint surplus",
  P: "Causal surplus",
  V: "Local causal surplus",
  L: "Local precharge",
  G: "Joint precharge",
  Q: "Guarded joint",
  U: "Guarded local",
  O: "Perfect forecast",
  S: "Tasks only",
  K: "Idle recovery",
  H: "Perfect + tasks",
};
const qFactor = sqrt(1 / 0.95 ** 2 - 1);
// DistFlow fixed point on the same star as scripts/plant_ac.py.
// Sending-end powers include I²Z, voltages are squared pu.
export function radial(p, demand, bs, transformer) {
  const r = 0.08 / 121000,
    x = 0.06 / 121000,
    rt = 0.01 / 5000,
    xt = 0.05 / 5000;
  let bus = 1,
    ip = 0,
    vmin = 1,
    vmax = 1,
    loading = 0,
    grid = 0;
  const currents = p.map(() => 0);
  for (let iter = 0; iter < 30; iter++) {
    let real = 0,
      reactive = 0,
      delta = 0;
    vmin = min(bus, 1);
    vmax = max(bus, 1);
    loading = 0;
    if (bus < 0.25) break;
    for (let i = 0; i < p.length; i++) {
      const a = p[i] + r * currents[i],
        b = demand[i] * qFactor + x * currents[i];
      const current = (a * a + b * b) / bus;
      delta = max(delta, abs(currents[i] - current));
      currents[i] = current;
      const v = bus - 2 * (r * a + x * b) + (r * r + x * x) * current;
      vmin = min(vmin, v);
      vmax = max(vmax, v);
      loading = max(loading, sqrt(current) / bs[i].feeder);
      real += a;
      reactive += b;
    }
    grid = real + rt * ip;
    const q = reactive + xt * ip,
      next = grid * grid + q * q;
    delta = max(delta, abs(next - ip));
    ip = next;
    loading = max(loading, sqrt(ip) / transformer);
    bus = 1 - 2 * (rt * grid + xt * q) + (rt * rt + xt * xt) * ip;
    if (delta < 1e-6 && vmin > 0)
      return {
        grid,
        loading,
        low: sqrt(vmin),
        high: sqrt(vmax),
        loss: grid - sum(p, (n) => n),
      };
  }
  throw Error("Radial load flow did not converge");
}
function feasible(a, c) {
  return (
    a.low >= 0.95 &&
    a.high <= 1.05 &&
    a.loading <= 1 &&
    a.grid >= -c.exportLimit - 1e-7
  );
}
function powers(xs) {
  return xs.map((x) => x.demand - x.pv + x.spill + x.charge - x.discharge);
}
// The sum of outward active injections covers transfers plus permitted export.
// No cross-meter trade. Reject surplus before the independent AC replay.
export function constrain(xs, bs, c) {
  let p = powers(xs),
    need = sum(p, (v) => max(0, v)),
    room = need > c.transfer ? c.transfer : need + c.exportLimit;
  for (let i = 0; i < p.length; i++) {
    const neg = max(0, -p[i]),
      take = min(neg, room, 0.95 * bs[i].feeder);
    const trim = min(neg - take, xs[i].pv - xs[i].spill);
    xs[i].spill += trim;
    p[i] += trim;
    room -= take;
  }
  return p;
}
function currentRoom(b, x) {
  const q = x.demand * qFactor;
  return sqrt(max(0, (0.95 * b.feeder) ** 2 - q * q));
}
// Commit the current hour only. Carry inventory forward unchanged across
// midnight if an emergency has prevented terminal service. Report the miss.
function step(c, bs, states, xs, t, h, prediction, monthly, k, mode) {
  if (c.efficiency) bs.forEach((b,i)=>{
    b.etaIn=b.etaOut=Math.sqrt(c.efficiency(states[i].temp));
  });
  const guarded = mode === "Q" || mode === "U",
    local = "LUV".includes(mode),
    backed = "LGOHQU".includes(mode);
  const net = xs.map((x) => x.demand - x.pv);
  const total = sum(net, (v) => v);
  const caps = states.map((s, i) => limit(s.temp, t, bs[i], k));
  const loads = xs.map((x) => x.demand);
  const capacity = sum(caps, (v) => v);
  const remaining = sum(states, (s, i) => s.e * bs[i].etaOut);
  const future = prediction.slice();
  future[h] = total;
  const maxFuture = max(0, ...future.slice(h + 1));
  const wear = k.pack_capex_inr_per_kwh / k.rated_cycles;
  const value =
    (c.demand / 0.95) *
    min(capacity, max(0, maxFuture - monthly + (guarded ? capacity : 0)));
  const penalty = (wear + c.rate * (1 / k.rte - 1)) * capacity;
  const buy =
    backed &&
    h >= 8 &&
    h < 15 &&
    (c.priority === "peak" || value > penalty) &&
    c.priority !== "renewable";
  const request =
    c.priority === "renewable"
      ? max(0, total)
      : shave(future, h, remaining, capacity);
  // Assume dark hours 20–23. Allocate guaranteed critical load to
  // packs first locally, then in proportion to firm remote headroom.
  const firm = bs.map((b) => (b.meter ? 0 : b.critical * b.count));
  const localSink = bs.map((b, i) => min(firm[i], caps[i]));
  const spare = min(
    c.transfer,
    sum(firm, (n, i) => n - localSink[i]),
  );
  const need = sum(caps, (n, i) => n - localSink[i]);
  // Do not spend the last inverter-hour far below the observed
  // billing watermark. This is an exploratory risk margin, not a fitted forecast.
  const goal = guarded
    ? min(request, max(0, total - monthly + capacity))
    : request;
  const base = states.map((s, i) => {
    const b = bs[i],
      unused =
        b.capacity * (1 - b.reserve) * (c.priority === "preserve" ? 0.5 : 1);
    const sink =
      localSink[i] +
      (local || !need ? 0 : (caps[i] - localSink[i]) * min(1, spare / need));
    const bound = min(unused, (4 * sink) / b.etaOut);
    return {
      i,
      available: min(caps[i], s.e * b.etaOut),
      charge:
        s.temp < k.t_low_charge_c
          ? 0
          : min(caps[i], max(0, bound - s.e) / b.etaIn),
    };
  });
  // Base PV routing has priority. Unroutable PV can also charge locally.
  let deliverable = min(
    c.transfer,
    sum(net, (v) => max(v, 0)),
  );
  const residue = net.map((n) => {
    const q = min(deliverable, max(0, -n));
    deliverable -= q;
    return max(0, -n - q);
  });
  const surplus = sum(residue, (v) => v);
  let budget = surplus;
  const margin = min(maxFuture - capacity, 0.92 * c.transformer);
  if (buy) budget = max(budget, max(0, margin - total));
  const proposed = xs.map(() => 0);
  if (budget > 1e-7 && h < 18) {
    for (const { i, charge } of [...base].sort(
      (a, b) => residue[b.i] - residue[a.i],
    )) {
      const q = max(
        0,
        min(
          charge,
          budget,
          currentRoom(bs[i], xs[i]) - net[i],
          buy ? Infinity : residue[i],
        ),
      );
      proposed[i] = q;
      budget -= q;
      residue[i] -= min(q, residue[i]);
    }
    // Use unmatched generation from remote roofs only within transfer headroom.
    if (!local && budget > 0 && !buy) {
      let room = max(0, c.transfer - sum(net, (v) => max(v, 0)));
      for (const { i, charge } of base) {
        const q = max(
          0,
          min(
            budget,
            room,
            charge - proposed[i],
            currentRoom(bs[i], xs[i]) - net[i] - proposed[i],
          ),
        );
        proposed[i] += q;
        budget -= q;
        room -= q;
      }
    }
  } else {
    // Hours 18–23 progressively drain usable inventory into service. No
    // terminal edits. Prefer local deficits, then allocate residual over the bus.
    let take = min(
      max(0, total),
      h >= 20
        ? remaining / (24 - h)
        : max(goal, h >= 18 ? remaining / (24 - h) : 0),
    );
    const own = net.map((n) => max(0, n));
    for (const { i, available } of [...base].sort(
      (a, b) => own[b.i] - own[a.i],
    )) {
      const q = min(
        own[i],
        take,
        available,
        h >= 20 ? (states[i].e * bs[i].etaOut) / (24 - h) : Infinity,
      );
      proposed[i] = -q;
      take -= q;
    }
    if (!local) {
      let room = max(0, c.transfer - sum(net, (v) => max(-v, 0)));
      for (const { i, available } of base) {
        const q = max(
          0,
          min(
            take,
            room,
            available + proposed[i],
            h >= 20
              ? (states[i].e * bs[i].etaOut) / (24 - h) + proposed[i]
              : Infinity,
            currentRoom(bs[i], xs[i]) + net[i] + proposed[i],
          ),
        );
        proposed[i] -= q;
        room -= q;
        take -= q;
      }
    }
  }
  function trial(scale) {
    xs.forEach((x, i) => {
      x.spill = 0;
      x.charge = max(0, scale * proposed[i]);
      x.discharge = max(0, -scale * proposed[i]);
    });
    const p = constrain(xs, bs, c);
    const ac = radial(p, loads, bs, c.transformer);
    return { p, ac };
  }
  let result = trial(1);
  if (!feasible(result.ac, c) && proposed.some((v) => v > 0)) {
    // Enforce the transformer and branch screen inside charge acceptance.
    let lo = 0,
      hi = 1;
    for (let j = 0; j < 18; j++) {
      const m = (lo + hi) / 2;
      if (feasible(trial(m).ac, c)) lo = m;
      else hi = m;
    }
    result = trial(lo);
  }
  states.forEach((s, i) => {
    const x = xs[i],
      b = bs[i];
    s.e += x.charge * b.etaIn - x.discharge / b.etaOut;
    if (c.hourly) x.previousTemp = s.temp;
    x.temp = s.temp = thermal(s.temp, t, x.charge + x.discharge, b, k);
    x.stored = s.e + b.capacity * b.reserve;
    if (
      s.e < -1e-6 ||
      x.stored > b.capacity + 1e-6 ||
      x.charge * x.discharge ||
      x.charge + x.discharge > caps[i] + 1e-6
    )
      throw Error("Invalid pack dispatch");
  });
  return result;
}
export function study(data, c, mode = "G", observe, days = 365, forecastScale = 1) {
  validate(c, data);
  if (!Object.hasOwn(controllers, mode)) throw Error("Unknown design mode");
  const w = data.weather[c.city],
    k = data.pack;
  const fleet = Object.values(
    Object.groupBy(
      c.nodes.map((b, id) => ({
        ...b,
        id,
        capacity: "ACSK".includes(mode) ? 0 : b.capacity,
      })),
      (b) => b.account,
    ),
  );
  const hours = new Float64Array(days * 24),
    checks = new Set();
  const r = {
    mode,
    grid: 0,
    export: 0,
    pv: 0,
    demand: 0,
    spill: 0,
    loss: 0,
    charge: 0,
    discharge: 0,
    shift: 0,
    hot: null,
    transfer: 0,
    mae: 0,
    forecastCount: 0,
    miss: 0,
    inventory: 0,
    peak: 0,
    bill: 0,
    reverse: 0,
    capex: 0,
    cycles: 0,
    wear: 0,
    accounts: [],
    replacementPV: 0,
    maxLoading: 0,
  };
  for (const bs of fleet) {
    const peaks = Array(12).fill(0),
      account = bs[0].account;
    const states = bs.map(() => ({
      temp: w.temp[0] - (c.pcmOffset ?? 0) + k.start_offset_c,
      e: 0,
      total: 0,
      out: 0,
    }));
    const history = [];
    function log(idx, xs, p, ac) {
      const m = new Date(Date.UTC(2025, 0, 1, idx)).getUTCMonth();
      const transfer = min(
        sum(p, (v) => max(0, -v)),
        sum(p, (v) => max(0, v)),
      );
      if (transfer > c.transfer + 1e-6 || !feasible(ac, c)) checks.add(idx);
      r.maxLoading = max(r.maxLoading, ac.loading);
      r.transfer += transfer;
      r.loss += ac.loss;
      r.reverse += Number(ac.grid < -1e-7);
      r.grid += max(0, ac.grid);
      r.export += max(0, -ac.grid);
      hours[idx] += max(0, ac.grid);
      peaks[m] = max(peaks[m], ac.grid);
      xs.forEach((x, i) => {
        for (const key of [
          "pv",
          "spill",
          "demand",
          "charge",
          "discharge",
          "shift",
        ])
          r[key] += x[key];
        if (x.demand < x.essential - 1e-6) throw Error("Protected service");
        if (bs[i].capacity) r.hot = max(r.hot ?? -Infinity, x.temp);
        states[i].total += x.temp;
        states[i].out += x.discharge;
      });
      observe?.(idx, account, xs, p, ac);
    }
    if ("ACBDSK".includes(mode)) {
      // Replay unchanged legacy decisions on the identical zero-proxy-loss bus.
      const single = { ...c, nodes: bs, loss: 0 };
      simulate(data, single, mode, 1, days, (idx, a, xs) => {
        const p = powers(xs);
        log(
          idx,
          xs,
          p,
          radial(
            p,
            xs.map((x) => x.demand),
            bs,
            c.transformer,
          ),
        );
      });
    } else
      for (let d = 0; d < days; d++) {
        const date = new Date(Date.UTC(2025, 0, d + 1)),
          m = date.getUTCMonth();
        const sample = (h) => c.hourly ? c.hourly(bs,date,h,24*d+h,w) :
          bs.map((b) =>
            profile(
              b,
              c,
              date,
              h,
              w.temp[24 * d + h],
              w.pv[24 * d + h] * (b.existing + b.extra),
              24 * d + h,
              false,
            ),
          );
        const oracle = mode === "J" || mode === "O" || mode === "H";
        const rows = oracle
          ? Array.from({ length: 24 }, (_, h) => sample(h))
          : null;
        if (mode === "H") schedule(rows, bs);
        const prediction = oracle
          ? rows.map((xs) => sum(xs, (x) => x.demand - x.pv))
          : (history.at(-7) ?? history.at(-1) ?? Array(24).fill(0)).map(x => x * forecastScale);
        const actual = [];
        for (let h = 0; h < 24; h++) {
          const idx = d * 24 + h,
            xs = rows ? rows[h] : sample(h);
          actual.push(sum(xs, (x) => x.demand - x.pv));
          if (!oracle && d) {
            r.mae += abs(actual[h] - prediction[h]);
            r.forecastCount++;
          }
          const { p, ac } = step(
            c,
            bs,
            states,
            xs,
            w.temp[idx] - (c.pcmOffset ?? 0),
            h,
            prediction,
            peaks[m],
            k,
            mode,
          );
          log(idx, xs, p, ac);
        }
        history.push(actual);
        if (history.length > 7) history.shift();
        r.miss += Number(states.some((s) => s.e > 1e-6));
      }
    r.accounts.push({ account, peaks });
    r.bill += (sum(peaks, (v) => v) * c.demand) / 0.95;
    for (const [i, s] of states.entries()) {
      const b = bs[i];
      r.inventory += s.e;
      if (mode !== "A") r.capex += 39000 * b.extra;
      if (!b.capacity) continue;
      const price = b.capacity * k.pack_capex_inr_per_kwh;
      r.capex += price + b.capacity * k.bos_install_inr_per_kwh_ci;
      const cycles = ((s.out / b.etaOut / b.capacity) * 365) / days;
      const accel = max(
        1,
        Math.exp(
          k.arrhenius_ea_over_r *
            (1 / 298.15 - 1 / (273.15 + s.total / (24 * days))),
        ),
      );
      const fade =
        accel * (k.calendar_fade_per_yr + (0.2 * cycles) / k.rated_cycles);
      r.wear = max(r.wear, fade);
      r.cycles = max(r.cycles, cycles);
      const life = Math.ceil(min(15, 0.2 / fade));
      for (let y = life; y < 11; y += life) {
        r.replacementPV += price / 1.08 ** y;
        c.onReplacement?.(y, price);
      }
    }
  }
  r.mae /= max(1, r.forecastCount);
  r.bill += r.grid * c.rate;
  r.capex +=
    (mode === "A" ? 0 : c.networkCost) +
    ("ACBLUV".includes(mode) ? 0 : c.controls);
  r.peak = max(...hours);
  r.hour = hours.indexOf(r.peak);
  r.flags = checks.size;
  r.balance =
    r.grid +
    r.pv +
    r.discharge -
    r.export -
    r.demand -
    r.spill -
    r.loss -
    r.charge;
  if (abs(r.balance) > 1e-4) throw Error("AC ledger mismatch");
  r.utilization = r.pv ? 1 - (r.spill + r.export) / r.pv : 0;
  return r;
}
export const annuity = (1 - 1.08 ** -11) / 0.08;
export function price(r, baseline) {
  r.savings = baseline.bill - r.bill;
  r.npv = (r.savings - 0.01 * r.capex) * annuity - r.capex - r.replacementPV;
  r.shave = baseline.peak - r.peak;
  r.ok = !(r.flags || r.miss);
  return r;
}
export function design(config, options) {
  const c = structuredClone(config);
  for (const b of c.nodes) {
    b.extra *= options.pv ?? 1;
    b.capacity *= options.storage ?? 1;
    b.power *= options.inverter ?? options.storage ?? 1;
    if (options.reserve != null) b.reserve = options.reserve;
    if (options.availability != null) b.available = options.availability;
    if (b.kind === "Academic" && options.offset) {
      b.start += options.offset;
      b.end += options.offset;
    }
  }
  if (options.hostel != null) {
    const hostel = c.nodes.find((n) => n.kind === "Hostels"),
      academic = c.nodes.find((n) => n.kind === "Academic");
    const total = hostel.extra + academic.extra;
    hostel.extra = total * options.hostel;
    academic.extra = total - hostel.extra;
  }
  if (options.central) {
    for (const group of Object.values(
      Object.groupBy(c.nodes, (n) => n.account),
    )) {
      const capacity = sum(group, (b) => b.capacity),
        power = sum(group, (b) => b.power);
      if (!capacity) continue;
      for (const b of group) b.capacity = b.power = 0;
      c.nodes.push({
        ...group[0],
        name: "Bus storage",
        kind: "Central",
        count: 0,
        existing: 0,
        extra: 0,
        capacity,
        power,
        meter: undefined,
      });
    }
  }
  for (const key of [
    "transfer",
    "daytime",
    "priority",
    "rate",
    "demand",
    "transformer",
    "exportLimit",
  ])
    if (options[key] != null) c[key] = options[key];
  return c;
}
export function frontier(rows, budget) {
  const allowed = rows.filter(
    (r) => r.ok && (budget == null || r.capex <= budget),
  );
  const score = (x) => [x.shave, x.npv, x.utilization, -x.wear];
  return allowed.filter(
    (a) =>
      !allowed.some((b) => {
        const y = score(b),
          x = score(a);
        return y.every((v, i) => v >= x[i]) && y.some((v, i) => v > x[i]);
      }),
  );
}
