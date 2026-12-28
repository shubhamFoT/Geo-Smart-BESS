// One hour per sample. Power at the AC node, stored energy on the DC side.
const { min, max, exp, abs } = Math,
  sum = (xs, f) => xs.reduce((s, x) => s + f(x), 0);
export const cases = {
  A: "Existing PV",
  C: "Expanded PV",
  B: "Independent packs",
  R: "Evening rule",
  D: "Peak solver",
  F: "Persistence forecast",
  S: "Flexible only",
  K: "Conservation only",
  E: "Solver + flexible",
  I: "All measures",
};
const check = (x, msg) => {
  if (!x) throw Error(msg);
};
export function validate(c, data) {
  check(
    Object.hasOwn(data.weather, c.city) &&
      Array.isArray(c.nodes) &&
      c.nodes.length > 0 &&
      c.nodes.length <= 32,
    "Use 1–32 nodes and a supported weather city",
  );
  for (const key of ["holidays", "events", "exams"]) {
    check(
      Array.isArray(c[key]) &&
        c[key].every(
          (d) =>
            typeof d === "string" &&
            /^\d{2}-\d{2}$/.test(d) &&
            Number.isFinite(Date.parse("2025-" + d)) &&
            new Date("2025-" + d).toISOString().slice(5, 10) === d,
        ),
      "Invalid calendar date",
    );
  }
  check(
    Array.isArray(c.vacation) &&
      c.vacation.every((m) => Number.isInteger(m) && m >= 1 && m <= 12),
    "Invalid vacation month",
  );
  check(
    ["balanced", "peak", "cost", "preserve", "renewable"].includes(c.priority),
    "Unknown objective",
  );
  const range = (n, lo = 0, hi = 1e8) =>
    check(
      Number.isFinite(n) && n >= lo && n <= hi,
      "Input outside allowed range " + lo + " … " + hi,
    );
  for (const k of [
    "rate",
    "demand",
    "transfer",
    "exportLimit",
    "networkCost",
    "controls",
  ])
    range(c[k]);
  for (const k of ["loss", "daytime", "recovery", "idle"])
    range(c[k], 0, k === "loss" ? 0.25 : 1);
  range(c.flexible, 0, 0.2);
  range(c.transformer, 1);
  for (const b of c.nodes) {
    check(
      typeof b.name === "string" && typeof b.kind === "string",
      "Name and type required",
    );
    for (const k of [
      "lighting",
      "hvac",
      "fans",
      "plugs",
      "lab",
      "critical",
      "capacity",
      "power",
      "existing",
      "extra",
    ])
      range(b[k], 0, 1e5);
    range(b.feeder, 1);
    range(b.count, 0, 100);
    for (const k of ["account", "count", "start", "end"])
      check(Number.isInteger(b[k]), "Use integer accounts, counts and hours");
    range(b.account, 1, 9999);
    range(b.start, 0, 23);
    range(b.end, b.start + 1, 24);
    range(b.reserve, 0.1, 1);
    range(b.available, 0, 1);
    range(b.occupancy, 0, 1);
    for (const k of ["etaIn", "etaOut"]) range(b[k], 0.5, 1);
    if (b.meter)
      check(
        Array.isArray(b.meter) &&
          b.meter.length === 8760 &&
          b.meter.every((n) => Number.isFinite(n) && n >= 0 && n <= 1e5),
        "Invalid gross meter",
      );
  }
}
export function profile(b, c, date, h, t, pv, index, save) {
  const md = date.toISOString().slice(5, 10),
    week = date.getUTCDay() % 6 !== 0,
    term =
      !c.vacation.includes(date.getUTCMonth() + 1) && !c.holidays.includes(md);
  const open = h >= b.start && h < b.end;
  let activity = term ? (week ? 1 : 0.18) : 0.12;
  if (b.kind === "Hostels")
    activity = (term ? 1 : 0.35) * (week && h >= 9 && h < 17 ? c.daytime : 1);
  else if (b.kind.startsWith("Cafeteria"))
    activity = term ? (week ? 1 : 0.6) : 0.28;
  if (c.exams.includes(md)) activity = 0.85;
  if (c.events.includes(md)) activity = 1;
  const occ = open ? b.occupancy * activity : 0,
    thermal =
      min(1, max(0, (t - 24) / 14)) + 0.4 * min(1, max(0, (16 - t) / 16)),
    room =
      b.count *
      (b.lighting + b.hvac * thermal + b.fans * min(1, max(0, (t - 18) / 10))),
    idle = open ? 0 : room * c.idle,
    essential = b.count * (b.critical + b.lab * occ),
    saved = save && !b.meter ? idle * c.recovery : 0,
    plugs = b.count * b.plugs * occ;
  const demand = b.meter
    ? b.meter[index]
    : essential +
      room * occ +
      idle -
      saved +
      plugs * (h === b.end - 1 ? 1 : 0.8);
  return {
    demand,
    essential: b.meter ? demand : essential,
    pv,
    saved,
    task: b.meter ? 0 : plugs * c.flexible,
    shift: 0,
  };
}
// Existing VPP water filling. Minimise forecast maximum import in kW
// under a remaining AC energy budget and a common inverter bound.
export function shave(net, h, energy, power) {
  let low = 0,
    high = 0;
  for (let j = h; j < 24; j++) high = max(high, net[j]);
  for (let i = 0; i < 28; i++) {
    const level = (low + high) / 2;
    let need = 0;
    for (let j = h; j < 24; j++) need += max(0, net[j] - level);
    if (need > energy) low = level;
    else high = level;
  }
  return min(power, energy, max(0, net[h] - high));
}
export function thermal(T, ambient, p, b, k) {
  const q =
      ((((p * 5.12) / max(b.capacity, 1e-10)) * 1000) / k.v_nom) ** 2 *
      k.rint_ohm,
    eq = ambient + q * k.rth_k_per_w;
  return eq + (T - eq) * exp(-3600 / (k.rth_k_per_w * k.c_j_per_k));
}
export function limit(T, t, b, k) {
  const p =
    min(b.power, b.capacity * k.max_c_rate) *
    b.available *
    min(1, max(0, (k.t_cutoff_c - T) / (k.t_cutoff_c - k.t_derate_start_c)));
  const idle = thermal(T, t, 0, b, k),
    rise = thermal(T, t, p, b, k) - idle;
  return rise > 0
    ? p * min(1, Math.sqrt(max(0, k.t_cutoff_c - idle) / rise))
    : p;
}
function route(xs, i, offer, room, eff, links, type) {
  let sent = 0;
  for (let j = 0; j < xs.length && offer > 0 && room > 0; j++) {
    if (j === i) continue;
    const y = xs[j],
      q = min(offer, room, y.grid / eff);
    if (q <= 1e-9) continue;
    xs[i].sent += q;
    y.received += q * eff;
    y.grid = max(0, y.grid - q * eff);
    links.push({ from: xs[i].id, to: y.id, sent: q, received: q * eff, type });
    offer -= q;
    room -= q;
    sent += q;
  }
  return sent;
}
export function schedule(rows, bs) {
  const net = rows.map((xs) => sum(xs, (x) => x.demand - x.pv));
  bs.forEach((b, i) => {
    const origin = b.end - 1,
      q = rows[origin][i].task;
    net[origin] -= q;
    let dest = origin;
    for (let h = b.start; h < b.end; h++)
      if (net[h] < net[dest] - 1e-8) dest = h;
    net[dest] += q;
    if (dest !== origin) {
      rows[origin][i].demand -= q;
      rows[dest][i].demand += q;
      rows[dest][i].shift = q;
    }
  });
}
function dispatch(rows, bs, c, k, mode, state, temps, prior) {
  const eta = 1 - c.loss,
    net = [],
    links = rows.map(() => []);
  for (const [h, xs] of rows.entries()) {
    let room = c.transfer;
    xs.forEach((x, i) => {
      x.id = bs[i].id;
      x.local = min(x.demand, x.pv);
      x.grid = x.demand - x.local;
      x.surplus = x.pv - x.local;
      x.remote = x.sent = x.received = x.charge = x.discharge = 0;
    });
    xs.forEach((x, i) => {
      const q = route(xs, i, x.surplus, room, eta, links[h], "PV");
      x.left = x.surplus - q;
      room -= q;
    });
    net.push(sum(xs, (x) => x.grid));
  }
  const initial = state.map((s) => s.T);
  for (const [h, xs] of rows.entries()) {
    let room = max(0, c.transfer - sum(xs, (x) => x.sent));
    const caps = state.map((s, i) => limit(s.T, temps[h], bs[i], k));
    const energy = sum(state, (s) => s.e * s.b.etaOut);
    const forecast = mode === "F" ? prior.slice() : net;
    if (mode === "F") forecast[h] = net[h];
    let target =
      mode === "B" || c.priority === "renewable"
        ? net[h]
        : mode === "R"
          ? h >= 18
            ? net[h]
            : 0
          : shave(
              forecast,
              h,
              energy,
              sum(caps, (x) => x),
            );
    if (c.priority === "cost" && c.demand === 0) target = net[h];
    for (const [i, x] of xs.entries()) {
      const b = bs[i],
        s = state[i],
        cap = caps[i],
        maxE =
          b.capacity * (1 - b.reserve) * (c.priority === "preserve" ? 0.5 : 1);
      const request =
        s.T >= k.t_low_charge_c ? max(0, min(cap, (maxE - s.e) / b.etaIn)) : 0;
      x.charge = min(request, x.left);
      if (mode !== "B" && request > x.charge && room > 0) {
        for (const y of xs) {
          if (y === x) continue;
          const q = min(
            room,
            max(0, y.left - y.charge + y.remote),
            (request - x.charge) / eta,
          );
          if (q < 1e-8) continue;
          y.sent += q;
          y.left -= q;
          room -= q;
          x.received += q * eta;
          x.remote += q * eta;
          x.charge += q * eta;
          links[h].push({
            from: y.id,
            to: x.id,
            type: "Charge",
            sent: q,
            received: q * eta,
          });
        }
      }
      if (x.charge > 0) {
        s.e += x.charge * b.etaIn;
      } else {
        const hold =
          b.kind === "Hostels" &&
          h < 18 &&
          mode !== "B" &&
          c.priority === "balanced"
            ? 0.25 * maxE
            : 0;
        const offer = min(target, cap, max(0, s.e - hold) * b.etaOut);
        const own = min(x.grid, offer);
        x.grid -= own;
        const q =
          mode === "B"
            ? 0
            : route(xs, i, offer - own, room, eta, links[h], "Pack");
        room -= q;
        x.discharge = own + q;
        s.e = max(0, s.e - x.discharge / b.etaOut);
        target = max(0, target - x.discharge);
      }
      s.T = thermal(s.T, temps[h], x.charge + x.discharge, b, k);
    }
  }
  // Cancel unused input in reverse time. Earlier inventory stays sufficient.
  // Replay thermal state after cancellation. No residual receives a cash credit.
  for (const [i, s] of state.entries()) {
    let excess = s.e;
    for (let h = 23; h >= 0; h--) {
      const x = rows[h][i],
        remove = min(x.charge, excess / s.b.etaIn);
      x.charge -= remove;
      let undo = min(remove, x.remote);
      for (const l of links[h]) {
        if (!undo || l.type !== "Charge" || l.to !== x.id) continue;
        const q = min(l.received, undo),
          y = rows[h].find((z) => z.id === l.from);
        l.received -= q;
        l.sent -= q / eta;
        y.sent -= q / eta;
        y.left += q / eta;
        x.remote -= q;
        x.received -= q;
        undo -= q;
      }
      excess = max(0, excess - remove * s.b.etaIn);
    }
    s.T = initial[i];
    s.e = 0;
  }
  for (const [h, xs] of rows.entries()) {
    let allowed = c.exportLimit;
    for (const [i, x] of xs.entries()) {
      const s = state[i],
        b = s.b;
      x.export = min(allowed, max(0, x.left + x.remote - x.charge));
      allowed -= x.export;
      x.spill = max(0, x.left + x.remote - x.charge - x.export);
      s.e += x.charge * b.etaIn - x.discharge / b.etaOut;
      x.floor = b.capacity * b.reserve;
      x.stored = s.e + x.floor;
      x.temp = s.T = thermal(s.T, temps[h], x.charge + x.discharge, b, k);
      s.total += s.T;
      s.out += x.discharge;
      check(
        s.e >= -1e-6 &&
          x.stored <= b.capacity + 1e-6 &&
          !(x.charge * x.discharge) &&
          x.demand + 1e-6 >= x.essential,
        "Storage or service violation",
      );
      check(
        abs(
          x.pv +
            x.grid +
            x.received +
            x.discharge -
            x.sent -
            x.demand -
            x.export -
            x.spill -
            x.charge,
        ) < 1e-6,
        "Node imbalance",
      );
    }
  }
  for (const s of state) check(abs(s.e) < 1e-6, "Terminal imbalance");
  return { links: links.map((ls) => ls.filter((l) => l.sent > 1e-8)), net };
}
export function simulate(data, c, mode, day = 168, days = 365, observe) {
  validate(c, data);
  const k = data.pack,
    w = data.weather[c.city],
    battery = "BRDFEI".includes(mode);
  const groups = Object.values(
    Object.groupBy(
      c.nodes.map((b, id) => ({
        ...b,
        id,
        capacity: battery ? b.capacity : 0,
      })),
      (b) => b.account,
    ),
  );
  const r = {
    mode,
    demand: 0,
    saved: 0,
    shift: 0,
    pv: 0,
    local: 0,
    shared: 0,
    packShared: 0,
    remoteCharge: 0,
    loss: 0,
    grid: 0,
    export: 0,
    spill: 0,
    charge: 0,
    discharge: 0,
    peak: 0,
    hot: null,
    violations: 0,
    essential: 0,
    unserved: 0,
    demandCost: 0,
    capex: 0,
    accounts: [],
    trace: [],
    daily: [],
    replacements: Array(12).fill(0),
  };
  const hours = new Float64Array(days * 24),
    viol = new Set();
  for (const bs of groups) {
    const account = bs[0].account,
      peaks = Array(12).fill(0),
      state = bs.map((b) => ({
        b,
        e: 0,
        T: w.temp[0] + k.start_offset_c,
        total: 0,
        out: 0,
      }));
    let prior = Array(24).fill(0),
      imports = 0;
    for (let d = 0; d < days; d++) {
      const date = new Date(Date.UTC(2025, 0, d + 1)),
        m = date.getUTCMonth(),
        temps = w.temp.slice(d * 24, d * 24 + 24);
      const rows = temps.map((t, h) =>
        bs.map((b) =>
          profile(
            b,
            c,
            date,
            h,
            t,
            w.pv[d * 24 + h] * (b.existing + (mode === "A" ? 0 : b.extra)),
            d * 24 + h,
            "IK".includes(mode),
          ),
        ),
      );
      if ("SEI".includes(mode)) schedule(rows, bs);
      const { links, net } = dispatch(
        rows,
        bs,
        c,
        k,
        mode,
        state,
        temps,
        prior,
      );
      prior = net;
      for (const [h, xs] of rows.entries()) {
        const idx = d * 24 + h;
        let grid = 0,
          out = 0,
          received = 0,
          sent = 0;
        for (const [i, x] of xs.entries()) {
          for (const key of [
            "demand",
            "saved",
            "essential",
            "shift",
            "pv",
            "local",
            "grid",
            "export",
            "spill",
            "charge",
            "discharge",
          ])
            r[key] += x[key];
          grid += x.grid;
          out += x.export;
          received += x.received;
          sent += x.sent;
          if (bs[i].capacity) r.hot = max(r.hot ?? -Infinity, x.temp);
          const flow = x.grid + x.received - x.sent - x.export;
          x.loading = abs(flow) / 0.95 / bs[i].feeder;
          x.voltage = 1 - (0.04 * flow) / 0.95 / bs[i].feeder;
          if (x.loading > 1 || abs(x.voltage - 1) > 0.05) viol.add(idx);
        }
        check(
          abs(received - sent * (1 - c.loss)) < 1e-6 &&
            sent <= c.transfer + 1e-6,
          "Account transfer mismatch",
        );
        if (sum(xs, (x) => x.charge) > 1) r.chargeDay ??= d + 1;
        r.loss += sent - received;
        for (const l of links[h])
          r[
            l.type === "PV"
              ? "shared"
              : l.type === "Charge"
                ? "remoteCharge"
                : "packShared"
          ] += l.received;
        if ((grid + out) / 0.95 > c.transformer) viol.add(idx);
        peaks[m] = max(peaks[m], grid);
        imports += grid;
        hours[idx] += grid;
        if (observe) observe(idx, account, xs);
        if (d + 1 === day) {
          const frame = (r.trace[h] ??= { nodes: [], links: [] });
          for (const x of xs) frame.nodes[x.id] = x;
          frame.links.push(...links[h]);
        }
      }
    }
    r.demandCost += (sum(peaks, (x) => x) * c.demand) / 0.95;
    const packs = [];
    for (const s of state) {
      const b = s.b;
      if (mode !== "A") r.capex += b.extra * 39000;
      if (!b.capacity) continue;
      const price = b.capacity * k.pack_capex_inr_per_kwh;
      r.capex += price + b.capacity * k.bos_install_inr_per_kwh_ci;
      const accel = max(
        1,
        exp(
          k.arrhenius_ea_over_r *
            (1 / 298.15 - 1 / (273.15 + s.total / (days * 24))),
        ),
      );
      const cycles = ((s.out / b.etaOut / b.capacity) * 365) / days;
      const life = min(
        15,
        0.2 /
          (accel * (k.calendar_fade_per_yr + (0.2 * cycles) / k.rated_cycles)),
      );
      packs.push({ id: b.id, life, cycles });
      for (let y = Math.ceil(life); y < 11; y += Math.ceil(life))
        r.replacements[y] += price;
    }
    r.accounts.push({ account, imports, peaks, packs });
  }
  r.violations = viol.size;
  for (let d = 0; d < days; d++)
    r.daily.push(max(...hours.slice(d * 24, d * 24 + 24)));
  r.peak = max(...hours);
  r.energyCost = r.grid * c.rate;
  r.bill = r.energyCost + r.demandCost;
  r.storageLoss = r.charge - r.discharge;
  r.throughput = r.charge + r.discharge;
  r.self = r.local + r.shared + r.charge;
  r.co2 = r.grid * 0.000727;
  r.capex +=
    (mode === "A" ? 0 : c.networkCost) +
    ("RDFSEKI".includes(mode) ? c.controls : 0);
  check(
    abs(
      r.grid + r.pv - r.demand - r.loss - r.storageLoss - r.export - r.spill,
    ) < 1e-4,
    "Campus imbalance",
  );
  return r;
}
export function compare(data, c, day = 168) {
  const results = {};
  for (const mode of Object.keys(cases)) {
    const r = (results[mode] = simulate(data, c, mode, day));
    r.saving = results.A.bill - r.bill;
    r.maintenance = r.capex * 0.01;
    r.cash = r.replacements.map((cost, y) =>
      y ? r.saving - r.maintenance - cost : -r.capex,
    );
    r.npv = r.cash.reduce((v, q, y) => v + q / 1.08 ** y, 0);
  }
  return results;
}
