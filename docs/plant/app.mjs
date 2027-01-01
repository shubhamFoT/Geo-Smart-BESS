import { pilot } from "./pilot.mjs";
import { cases, validate } from "./engine.mjs";
const $ = (id) => document.getElementById(id),
  html = (id, s) => ($(id).innerHTML = s),
  txt = (id, s) => ($(id).textContent = s);
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll('"', "&quot;");
const fmt = (n) =>
  n == null ? "—" : n.toLocaleString("en-IN", { maximumFractionDigits: 1 });
const sum = (a, k) => a.reduce((v, x) => v + x[k], 0);
const cards = (o) =>
  Object.entries(o)
    .map(([k, v]) => `<div class="metric">${k}<b>${v}</b></div>`)
    .join("");
const table = (heads, rows) =>
  `<table><thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((t) => `<td>${t}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const [data, directory] = await Promise.all(
  ["data", "catalogue"].map((p) => fetch(p + ".json").then((x) => x.json())),
);
let c, r, worker, timer, lab, generation = 0;
for (const id of ["map", "chart", "annual", "nodes", "table", "edit"]) {
  $(id).tabIndex = 0;
  $(id).setAttribute("role", "region");
  $(id).setAttribute("aria-label", "Scrollable campus " + id);
}
html(
  "mode",
  Object.entries(cases)
    .map(([k, n]) => `<option value="${k}">${k} · ${n}</option>`)
    .join(""),
);
$("mode").value = "D";
const chart = (id, series, legend) => {
  const peak = Math.max(1, ...series.flat()),
    colors = ["#2167b0", "#bd6610", "#068473"];
  html(
    id,
    `<svg viewBox="0 0 1040 200" role="img" aria-label="${legend.join(", ")}"><rect width="1040" height="200" fill="#f5f9fc"/>${[0, 0.5, 1].map((f) => `<text x="8" y="${170 - f * 118}">${fmt(peak * f)}</text><path d="M80 ${165 - f * 118}H1020" stroke="#d1dee7"/>`).join("")}${series.map((s, i) => `<text x="${90 + i * 305}" y="24" fill="${colors[i]}" font-weight="bold">${esc(legend[i])}</text><polyline fill="none" stroke="${colors[i]}" stroke-width="2.6" points="${s.map((n, h) => [80 + (940 * h) / (s.length - 1), 165 - (n / peak) * 118].join(",")).join(" ")}"/>`).join("")}${Array.from({ length: 12 }, (_, i) => `<text y="190" x="${78 + i * 80}">${id === "annual" ? "D" + (1 + i * 31) : i * 2 + ":00"}</text>`).join("")}</svg>`,
  );
};
function frame() {
  const h = +$("hour").value,
    { nodes, links } = r[$("mode").value].trace[h];
  txt("time", h.toString().padStart(2, "0") + ":00 IST");
  html(
    "stats",
    cards({
      "End use": fmt(sum(nodes, "demand")) + " kW",
      Solar: fmt(sum(nodes, "pv")) + " kW",
      "Delivered across nodes": fmt(sum(links, "received")) + " kW",
      "Grid in / out":
        fmt(sum(nodes, "grid")) + " / " + fmt(sum(nodes, "export")) + " kW",
      "Pack in / out":
        fmt(sum(nodes, "charge")) +
        " / " +
        fmt(sum(nodes, "discharge")) +
        " kW",
    }),
  );
  const y = (i) => 51 + 52 * i,
    short = (i) =>
      esc(
        c.nodes[i].name
          .replace("Library and administration", "Library + admin")
          .replace("Cafeteria and common facilities", "Cafeteria + common")
          .slice(0, 23),
      ),
    height = y(nodes.length);
  const lines = links
    .map((l) => {
      const color =
        l.type === "PV"
          ? "#a84d00"
          : l.type === "Charge"
            ? "#006959"
            : "#205ca6";
      return `<path d="M330 ${y(l.from)} C505 ${y(l.from)} 555 ${y(l.to)} 730 ${y(l.to)}" stroke="${color}" stroke-width="${Math.min(10, 1.5 + Math.sqrt(l.received) / 2)}" fill="none" opacity=".9"><title>${short(l.from)} → ${short(l.to)} · ${fmt(l.received)} kW</title></path><path d="M720 ${y(l.to) - 7}l14 7 -14 7Z" fill="${color}"/>`;
    })
    .join("");
  html(
    "map",
    `<svg viewBox="0 0 1060 ${height}" role="img" aria-label="Hourly transfers by origin and destination"><g font-size="12" fill="#435970" letter-spacing="1.3"><text x="18" y="21">SOURCE · PV OUTPUT</text><text x="745" y="21">RECEIVER · END USE</text><text x="388" y="21" fill="#a84d00">PV</text><text x="446" y="21" fill="#006959">TO PACK</text><text x="555" y="21" fill="#205ca6">FROM PACK</text></g>${lines}${nodes.map((n, i) => [0, 1].map((j) => `<g transform="translate(${j ? 735 : 12},${y(i) - 19})"><rect rx="8" width="315" height="40" fill="${(j ? n.received : n.sent) > 0.01 ? "#d6eee9" : "#e5edf5"}"/><text x="10" y="25" fill="#102d47" font-size="14">${short(i)}</text><text x="304" y="25" text-anchor="end" font-weight="bold" fill="${j ? "#035947" : "#884000"}">${fmt(j ? n.demand : n.pv)} kW</text></g>`).join("")).join("")}${links.length ? "" : `<text x="530" y="${height / 2}" fill="#102d47" text-anchor="middle">No eligible transfers this hour</text>`}</svg>`,
  );
  html(
    "links",
    links
      .map(
        (l) =>
          `<span>${short(l.from)} → ${short(l.to)} · ${l.type} ${fmt(l.received)} kW</span>`,
      )
      .join(""),
  );
  html(
    "nodes",
    table(
      [
        "Account / group",
        "PV local",
        "Sent",
        "Received",
        "Grid in",
        "Export",
        "Spill",
        "SOC / floor kWh",
        "Cell °C",
        "Feeder %",
        "V pu",
        "Dispatch · kW",
      ],
      nodes.map((n, i) => [
        c.nodes[i].account + " / " + esc(c.nodes[i].name),
        ...[n.local, n.sent, n.received, n.grid, n.export, n.spill].map(fmt),
        fmt(n.stored) + " / " + fmt(n.floor),
        n.floor ? fmt(n.temp) : "—",
        fmt(n.loading * 100),
        n.voltage.toFixed(3),
        n.charge
          ? "Surplus charge " + fmt(n.charge)
          : n.discharge
            ? "Serve deficit " + fmt(n.discharge)
            : n.spill
              ? "Export or transfer limited"
              : n.grid
                ? "Grid covers residual"
                : n.sent
                  ? "Share surplus"
                  : "Local balance",
      ]),
    ),
  );
}
function render() {
  const { A, B, C, D, E, I } = r,
    x = r[$("mode").value];
  frame();
  const ids = c.nodes.map((_, i) => i).filter((i) => c.nodes[i].count);
  const groups = [
    ids.find((i) => c.nodes[i].kind === "Academic") ?? 0,
    ids.find((i) => c.nodes[i].kind === "Hostels") ?? ids[1] ?? 0,
  ];
  chart(
    "chart",
    [
      ...groups.map((i) => x.trace.map((f) => f.nodes[i].demand)),
      x.trace.map((f) => sum(f.nodes, "pv")),
    ],
    [...groups.map((i) => c.nodes[i].name.slice(0, 30)), "Total PV"],
  );
  chart(
    "annual",
    [A.daily, B.daily, D.daily],
    ["A · Existing", "B · Independent", "D · Coordinated"],
  );
  html(
    "delta",
    cards({
      "B → D · bill reduction": "₹" + fmt(B.bill - D.bill),
      "Peak reduction": fmt(B.peak - D.peak) + " kW",
      "D → E · task value": "₹" + fmt(D.bill - E.bill),
      "E → I · conserved": fmt(E.demand - I.demand) + " kWh",
    }),
  );
  html(
    "table",
    table(
      [
        "Scenario",
        "Imports MWh",
        "PV shared MWh",
        "Shift MWh",
        "Peak kW",
        "Bill ₹",
        "NPV vs A ₹",
        "Pack °C",
        "Flagged h",
      ],
      Object.values(r).map((a) => [
        a.mode + " · " + cases[a.mode],
        ...[
          a.grid / 1000,
          a.shared / 1000,
          a.shift / 1000,
          a.peak,
          a.bill,
          a.npv,
          a.hot,
          a.violations,
        ].map(fmt),
      ]),
    ),
  );
  html(
    "money",
    cards({
      "Selected case": x.mode,
      "Capital ₹": fmt(x.capex),
      "Annual O&M ₹": fmt(x.maintenance),
      "Demand fees ₹": fmt(x.demandCost),
      "Grid CO₂ t": fmt(x.co2),
      "C → D NPV ₹": fmt(D.npv - C.npv),
      "B → D NPV ₹": fmt(D.npv - B.npv),
      "Storage loss MWh": fmt(x.storageLoss / 1000),
      "Transfer loss MWh": fmt(x.loss / 1000),
      "PV used MWh": fmt(x.self / 1000),
      "Essential MWh": fmt(x.essential / 1000),
      "Unserved kWh": fmt(x.unserved),
    }),
  );
  html(
    "cash",
    table(
      [
        "Year",
        "Bill reduction ₹",
        "Upkeep ₹",
        "Replacement ₹",
        "Net ₹",
        "Present value ₹",
      ],
      x.cash.map((v, y) => [
        y,
        ...[
          y ? x.saving : 0,
          y ? x.maintenance : 0,
          x.replacements[y],
          v,
          v / 1.08 ** y,
        ].map(fmt),
      ]),
    ),
  );
  const score = (a) =>
    ({
      balanced: -a.npv,
      peak: a.peak,
      cost: a.bill,
      renewable: a.spill,
      preserve: a.throughput,
    })[c.priority];
  const best = [B, r.R, D]
    .filter((a) => !a.violations)
    .sort((a, b) => score(a) - score(b))[0];
  txt(
    "plan",
    [
      $("title").textContent + " · " + $("date").value + " · " + cases[x.mode],
      best
        ? "Matched fleet, " +
          c.priority +
          " priority · " +
          cases[best.mode] +
          " ranks first among B, R and D under the selected metric."
        : "No matched fleet controller clears network screening.",
      "Price assumptions · ₹" +
        fmt(c.rate) +
        "/kWh and ₹" +
        fmt(c.demand) +
        "/kVA-month. Network allowance ₹" +
        fmt(c.networkCost) +
        ".",
      x.violations
        ? "Hold design. Review " +
          x.violations +
          " flagged hours with the utility."
        : "Verify transformer, voltage, reverse flow and protection against an approved single-line diagram.",
      D.npv > C.npv
        ? "Seek pack and inverter quotes before proceeding."
        : "Defer coordinated battery procurement. Incremental NPV versus PV alone is ₹" +
          fmt(D.npv - C.npv) +
          ".",
      C.npv > 0
        ? "Survey roofs, shading and metering before pricing PV."
        : "Reassess PV and network investment before procurement.",
      "Validate schedules with facilities staff. Meter eligible circuits within each authorized account for a term. Test in shadow mode and retain manual overrides. No cross-meter credits assumed.",
    ].join("\n"),
  );
}
$("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        $("plan").textContent +
          "\n" +
          $("table").innerText +
          "\n" +
          $("money").innerText,
      ],
      { type: "text/plain" },
    ),
  );
  a.download = "campus-plan.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
};
function stop() {
  clearInterval(timer);
  timer = null;
  txt("play", "Play");
}
$("play").onclick = () => {
  if (timer) return stop();
  txt("play", "Pause");
  timer = setInterval(() => {
    $("hour").value = (+$("hour").value + 1) % 24;
    frame();
  }, 1200);
};
$("hour").oninput = frame;
function saveDemo(){
  if(!["iitgn","north","fot","building"].includes($("site").value))return;
  const url=new URL(location.href);
  url.searchParams.set("demo",$("site").value);
  url.searchParams.set("mode",$("mode").value);
  url.searchParams.set("hour",$("hour").value);
  if($("date").validity.valid)url.searchParams.set("day",$("date").value);
  history.replaceState(null,"",url);
}
$("hour").addEventListener("change",saveDemo);
$("date").addEventListener("change",saveDemo);
$("mode").onchange = ()=>{saveDemo();render()};
function dirty() {
  txt("reportStatus","");
  generation++;
  $("cancelRun").hidden = true;
  resetLab();
  stop();
  worker?.terminate();
  $("output").hidden = true;
  txt("status", "Draft changed · run again to update comparisons.");
}
$("cancelRun").onclick = () => {
  dirty();
  txt("status", "Cancelled. Run the annual comparison to retry.");
};
async function run(demo) {
  dirty();
  try {
    validate(c, data);
    const day = 1 + ($("date").valueAsNumber - Date.UTC(2025, 0, 1)) / 86400000;
    if (!(day >= 1 && day <= 365)) throw Error("Choose a date in 2025");
    txt("error", "");
    txt("status", "Comparing ten annual dispatch cases locally…");
    const current = generation;
    $("cancelRun").hidden = false;
    const show = (data, source) => {
      if (current !== generation) return;
      $("cancelRun").hidden = true;
      worker?.terminate();
      if (data.error) return txt("status", data.error);
      r = data.result;
      render();
      $("output").hidden = false;
      txt("status", source + " · " +
        c.city +
          " weather · " +
          new Set(c.nodes.map((b) => b.account)).size +
          " synthetic account(s) · " +
          fmt(sum(c.nodes, "existing") + sum(c.nodes, "extra")) +
          " kWp expanded · " +
          fmt(sum(c.nodes, "capacity")) +
          " kWh proposed · " +
          (c.nodes.some((b) => b.meter)
            ? "user meter included"
            : "synthetic loads"),
      );
    };
    if (typeof demo === "string" && day === 11) {
      txt("status", "Loading precomputed comparison…");
      try {
        const response = await fetch(demo + ".json.gz?v=450");
        const saved = await new Response(response.body.pipeThrough(new DecompressionStream("gzip"))).json();
        if (current !== generation) return;
        if (JSON.stringify(saved.c) === JSON.stringify(c))
          return show(saved, "Precomputed demo · V4.4 (489d2e1) · 11 Jan 2025");
      } catch { /* Static host or browser lacks gzip support. Recompute locally. */ }
      if (current !== generation) return;
      txt("status", "Demo unavailable. Computing locally…");
    }
    worker = new Worker("worker.mjs", { type: "module" });
    worker.onerror = () => show({error:"Worker failed. Serve over HTTP and retry."});
    worker.onmessage = ({data}) => show(data, "Fresh local simulation · V4.5");
    worker.postMessage({ c, day });
  } catch (e) {
    $("cancelRun").hidden = true;
    txt("error", e.message);
    txt("status", e.message);
  }
}
$("date").onchange = run;
$("run").onclick = () => {
  run();
  window.scrollTo(0, 0);
};

const columns = {
  name: "Group",
  account: "Account",
  count: "Count",
  occupancy: "Occupied 0–1",
  start: "Open",
  end: "Close",
  critical: "Critical kW",
  existing: "PV kWp",
  extra: "Add kWp",
  capacity: "Pack kWh",
  power: "Inverter kW",
  reserve: "Reserve 0–1",
  feeder: "Feeder kVA",
};
const settings = {
  transfer: "Transfer kW",
  transformer: "Transformer kVA",
  loss: "Transfer loss 0–0.25",
  exportLimit: "Export kW",
  rate: "Import ₹/kWh",
  demand: "₹/kVA-month",
  networkCost: "Network capex ₹",
  controls: "Controls ₹",
  daytime: "Hostel day factor",
  flexible: "Plug share 0–0.2",
  recovery: "Idle recovery 0–1",
};
function editor() {
  dirty();
  html(
    "edit",
    table(
      Object.values(columns),
      c.nodes.map((b, i) =>
        Object.keys(columns).map(
          (k) =>
            `<input aria-label="${i + 1} ${columns[k]}" data-i="${i}" data-k="${k}" type="${k === "name" ? "text" : "number"}" step="any" value="${esc(b[k])}">`,
        ),
      ),
    ),
  );
  html(
    "fields",
    Object.entries(settings)
      .map(
        ([k, n]) =>
          `<label>${n}<input type="number" step="any" data-k="${k}" value="${esc(c[k])}"></label>`,
      )
      .join("") +
      `<label>Priority<select data-k="priority">${["balanced", "peak", "cost", "renewable", "preserve"].map((p) => `<option ${p === c.priority ? "selected" : ""}>${p}</option>`).join("")}</select></label>`,
  );
  html(
    "meterNode",
    c.nodes
      .map((b, i) => `<option value="${i}">${esc(b.name)}</option>`)
      .join(""),
  );
  $("json").value = JSON.stringify(c, null, 2);
  document.querySelectorAll("[data-k]").forEach(
    (el) =>
      (el.oninput = () => {
        dirty();
        const { i, k } = el.dataset;
        (i == null ? c : c.nodes[i])[k] =
          el.type === "number" ? el.valueAsNumber : el.value;
        $("json").value = JSON.stringify(c, null, 2);
      }),
  );
}
$("apply").onclick = () => {
  try {
    const draft = JSON.parse($("json").value);
    validate(draft, data);
    c = draft;
    editor();
    txt("error", "Applied");
  } catch (e) {
    txt("error", e.message);
  }
};
$("add").onclick = () => {
  if (c.nodes.length >= 32) return;
  c.nodes.push({
    ...(data.sites.fot.nodes.find((b) => b.kind === $("kind").value) ??
      data.sites.fot.nodes[0]),
    count: 1,
    name: $("kind").value + " " + (c.nodes.length + 1),
    kind: $("kind").value,
    extra: 0,
    capacity: 0,
    power: 0,
    account: 1 + Math.max(...c.nodes.map((n) => n.account)),
  });
  editor();
};
$("isolate").onclick = () => {
  c.nodes.forEach((b, i) => (b.account = i + 1));
  editor();
};
$("meter").onchange = async (e) => {
  const file = e.target.files[0],
    b = c.nodes[$("meterNode").value];
  if (!file) return;
  try {
    if (file.size > 350000) throw Error("File too large");
    const rows = (await file.text()).trimEnd().split(/\r?\n/);
    if (rows.shift() !== "timestamp,kwh" || rows.length !== 8760)
      throw Error("Expected timestamp,kwh and one full year");
    b.meter = rows.map((s, i) => {
      const t = new Date(Date.UTC(2025, 0, 1, i)).toISOString().slice(0, 16),
        [stamp, n, ...extra] = s.split(",");
      if (
        extra.length ||
        t !== stamp ||
        !/^\d+(\.\d{1,3})?$/.test(n) ||
        +n > 1e5
      )
        throw Error("Check reading at " + t);
      return +n;
    });
    editor();
    txt("error", "Local meter applied to " + b.name);
  } catch (err) {
    txt("error", err.message);
  }
  e.target.value = "";
};
const names = {
  "University of Delhi · North": "north",
  "Faculty of Technology · DU": "building",
};
for (const [id, [family, name]] of Object.entries(directory))
  names[family + " · " + name] = id === "111" ? "iitgn" : "custom";
const labels = Object.keys(names);
html("options", labels.map((n) => `<option value="${esc(n)}">`).join(""));
function choose(n) {
  const key = Object.hasOwn(names, n) ? names[n] : "custom";
  if (key !== "custom") {
    $("site").value = key;
    saveDemo();load();
  } else {
    $("site").value = "";
    c = structuredClone(data.sites.fot);
    txt("title", n + " · synthetic");
    editor();
    location.hash = "audit";
    return;
  }
  window.scrollTo(0, 0);
}
function list() {
  const s = $("name").value.toLowerCase();
  $("list").replaceChildren(
    ...labels
      .filter((n) => n.toLowerCase().includes(s))
      .map((n) => {
        const b = document.createElement("button");
        b.textContent = n;
        b.append(document.createElement("br"));
        const scope=document.createElement("small");
        scope.textContent=({"IIT · Indian Institute of Technology Bombay":"Historical PV record · see Research & Evidence","IISER · Pune":"Reported PV only · see Research & Evidence"})[n] || ({iitgn:"Annual disclosure · no hourly meters",north:"Partial PV data · analytical accounts",building:"Proposed building · synthetic zones"})[names[n]] || "Directory only · no verified energy data";
        b.append(scope);
        b.onclick = () => choose(n);
        return b;
      }),
  );
}
$("custom").onclick = () =>
  choose($("name").value.trim() || "Custom institution");
$("name").oninput = list;
list();
function load(demo) {
  c = $("site").value === "building" ? pilot(data.sites.fot) : structuredClone(data.sites[$("site").value]);
  txt("title", $("site").selectedOptions[0].textContent);
  editor();
  run(demo);
}
$("site").onchange = ()=>{saveDemo();load()};
const params=new URLSearchParams(location.search);
if(Object.hasOwn(cases,params.get("mode")))$("mode").value=params.get("mode");
if(/^([01]?\d|2[0-3])$/.test(params.get("hour")))$("hour").value=params.get("hour");
if(/^2025-\d\d-\d\d$/.test(params.get("day"))){
  const prior=$("date").value;
  $("date").value=params.get("day");
  if(!$("date").value)$("date").value=prior;
}
const demo = new URLSearchParams(location.search).get("demo");
if (["iitgn", "north", "fot", "building"].includes(demo)) $("site").value = demo;
load($("site").value === demo && demo !== "building" ? demo : null);

import { frontier } from "./design.mjs";
function resetLab() {
  lab?.terminate();
  $("labResults").hidden = true;
  $("cancelLab").hidden = true;
  txt("labStatus", "");
}
function showDesigns(rows, budget) {
  const eligible = rows.filter(
    (x) => x.ok && (budget === null || x.capex <= budget),
  );
  const front = frontier(rows, budget);
  const metric = $("rank").value,
    sign = metric === "wear" ? -1 : 1;
  const best = front.sort(
    (a, b) => sign * (b[metric] - a[metric]) || b.npv - a.npv,
  )[0];
  const X = Math.max(1, ...rows.map((x) => Math.abs(x.shave))),
    Y = Math.max(1, ...rows.map((x) => Math.abs(x.npv)));
  const bars = rows
    .map((x, i) => {
      const color = front.includes(x)
        ? "#047564"
        : eligible.includes(x)
          ? "#396695"
          : "#8796a2";
      const y = 52 + i * 24;
      function bar(center, ratio) {
        const end = center + ratio * 177;
        return (
          '<path stroke="#c5d5de" d="M' +
          (center - 177) +
          " " +
          y +
          'h354"/><path stroke="' +
          color +
          '" stroke-width="7" d="M' +
          center +
          " " +
          y +
          "H" +
          end +
          '"/><circle cx="' +
          end +
          '" cy="' +
          y +
          '" r="5" fill="' +
          color +
          '"/>'
        );
      }
      return (
        '<text x="15" y="' +
        (y + 5) +
        '" fill="' +
        color +
        '">' +
        (i + 1) +
        " · " +
        esc(x.name) +
        "</text>" +
        bar(405, x.shave / X) +
        bar(810, x.npv / Y)
      );
    })
    .join("");
  html(
    "plot",
    '<svg viewBox="0 0 1020 290" role="img" aria-label="Peak reduction and net present value relative to existing assets"><rect width="1020" height="290" fill="#f4f8fb"/><g text-anchor="middle" font-weight="bold"><text x="405" y="25">Peak reduction ± ' +
      fmt(X) +
      ' kW</text><text x="810" y="25">NPV ± ₹' +
      fmt(Y / 1e6) +
      'm</text></g><path d="M405 36V281 M810 36V281" stroke="#17374d"/>' +
      bars +
      "</svg>",
  );
  html(
    "designTable",
    table(
      [
        "Option",
        "Status",
        "kWp",
        "kWh",
        "Capex ₹",
        "Peak cut kW",
        "Bill ₹",
        "NPV ₹",
        "PV used %",
        "Fade %/yr",
        "Flags / misses",
      ],
      rows.map((x, i) => [
        i + 1 + " · " + x.name,
        !x.ok
          ? "Infeasible"
          : !eligible.includes(x)
            ? "Over budget"
            : front.includes(x)
              ? "Pareto"
              : "Dominated",
        ...[
          x.kwp,
          x.kwh,
          x.capex,
          x.shave,
          x.bill,
          x.npv,
          x.utilization * 100,
          x.wear * 100,
        ].map(fmt),
        x.flags + " / " + x.miss,
      ]),
    ),
  );
  txt(
    "recommend",
    !best
      ? "No eligible option. Check network constraints and budget."
      : best.name +
          " leads on " +
          $("rank").selectedOptions[0].textContent +
          " among " +
          eligible.length +
          " feasible designs. Incremental NPV ₹" +
          fmt(best.npv) +
          ". " +
          (best.npv <= 0
            ? "No positive investment case for this choice."
            : "Verify installed costs and site permissions.") +
          " As-entered storage and controls versus PV only change NPV by ₹" +
          fmt(rows[6].npv - rows[1].npv) +
          "." +
          ($("policy").value === "O" || !rows[3].ok || !rows[6].ok
            ? ""
            : " Compared with local pack routing, the same fleet changes the annual bill by ₹" +
              fmt(rows[6].bill - rows[3].bill) +
              " and peak by " +
              fmt(rows[6].peak - rows[3].peak) +
              " kW."),
  );
  $("labResults").hidden = false;
}
$("cancelLab").onclick = resetLab;
for (const id of ["policy", "rank", "placement", "budget"])
  $(id).oninput = resetLab;
$("explore").onclick = () => {
  resetLab();
  const field = $("budget"),
    budget = field.value === "" ? null : field.valueAsNumber;
  if (!field.validity.valid)
    return txt("labStatus", "Enter a non-negative budget or leave blank.");
  lab = new Worker("lab-worker.mjs", { type: "module" });
  $("cancelLab").hidden = false;
  txt("labStatus", "Starting annual AC comparisons…");
  const fail = (s) => {
    resetLab();
    txt("labStatus", s);
  };
  lab.onerror = () => fail("Unable to start design worker.");
  lab.onmessage = ({ data }) => {
    if (data.error) return fail(data.error);
    if (data.rows) {
      lab.terminate();
      $("cancelLab").hidden = true;
      showDesigns(data.rows, budget);
      txt("labStatus", "Completed · 10 annual designs");
    } else txt("labStatus", data.progress + " / 10 designs evaluated");
  };
  lab.postMessage({
    c,
    placement: $("placement").value,
    mode: $("policy").value,
  });
};

$("source46").onclick = async () => {
  await import("../js/evidence.js");
  const result = r[$("mode").value];
  window.Evidence.panel(null, [
    "Calculated result · " + (c.nodes.some(b=>b.meter) ? "user-provided measurement input" : "synthetic simulation"),
    fmt(result.co2) + " t CO₂ · imported electricity",
    fmt(result.grid) + " kWh × 0.000727 t/kWh. Calendar 2025 imports at FY 2023–24 national average. No marginal credit. Storage may increase consumption.",
    "cea"
  ]);
};

for(const format of ["csv","json","print"]) $(format+"46").onclick=async()=>{
  const current=generation;
  txt("reportStatus","Preparing annual comparison…");
  try {
    const {report,csv,printView}=await import("./report.mjs");
    if(current!==generation) return;
    const record=await report($("site").value,$("title").textContent,c,r,data.weather[c.city],data.pack);
    if(current!==generation) return;
    txt("reportStatus","Study "+record.scenario+" · model "+record.engineCommit);
    if(format==="print") {
      const appendix=printView(record,cases);
      document.body.append(appendix);
      try {window.print();} finally {appendix.remove();}
      return;
    }
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([format==="csv"?csv(record):JSON.stringify(record,null,2)],{type:format==="csv"?"text/csv":"application/json"}));
    a.download="campus-46-"+record.scenario.slice(0,16)+"."+format;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  } catch {
    txt("reportStatus","Cannot prepare study. Check local evidence files and use localhost or HTTPS.");
  }
};
