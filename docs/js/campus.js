(() => {
  "use strict";
  let active;
  const fmt = (n) =>
    n == null ? "—" : n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const esc = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");
  const metrics = {
    load_kwh: "Gross end use · kWh",
    grid_kwh: "Grid imports · kWh",
    pv_kwh: "PV generated · kWh",
    direct_kwh: "PV used directly · kWh",
    self_kwh: "PV retained incl. charging · kWh",
    export_kwh: "PV exported · kWh",
    peak_kw: "Highest hourly import · kW",
    saved_kwh: "End use conserved · kWh",
    shifted_kwh: "Tasks moved · kWh",
    avoided_kwh: "Imports avoided vs A · kWh",
    charge_kwh: "AC into pack · kWh",
    discharge_kwh: "AC delivered · kWh",
    loss_kwh: "Conversion loss · kWh",
    inventory_kwh: "Closing less opening SOC · kWh",
    unserved_kwh: "Unserved essential · kWh",
    bill_inr: "Annual grid bill · ₹",
    capex_inr: "Upfront investment · ₹",
    net_saving_inr: "Yearly savings after O&M · ₹",
    npv_inr: "11-year NPV vs A · ₹",
    payback_yr: "Simple payback · years",
    co2_t: "Grid CO₂ · tonnes",
  };
  const table = (heads, rows) =>
    `<div class="scroll" tabindex="0" role="region" aria-label="${heads[0]} table"><table><thead><tr>${heads.map((k) => `<th scope="col">${k}</th>`).join("")}</tr></thead><tbody>${rows.map(([k, ...r]) => `<tr><th scope="row">${k}</th>${r.map((x) => `<td>${fmt(x)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  const panel = (title, body) => `<section><h3>${title}</h3>${body}</section>`;
  function chart(title, h, lines) {
    const top = Math.max(1, ...lines.flatMap(([k]) => h[k]));
    const y = (v) => 178 - (v / top) * 150;
    const colors = ["#274978", "#007565", "#bb5800"];
    return panel(
      title,
      `<svg role="img" aria-label="${title}, hourly values in the data table" viewBox="0 0 460 210" font-size="14" fill="#36526a">
 ${[0, 0.5, 1].map((f) => `<path stroke="#cedae4" d="M50 ${y(top * f)} H448"/><text x="44" y="${y(top * f) + 4}" text-anchor="end">${Math.round(top * f)}</text>`).join("")}
 ${[0, 6, 12, 18, 23].map((i) => `<text x="${50 + i * 17}" y="200" text-anchor="middle">${i}h</text>`).join("")}
 ${lines.map(([k, label], j) => `<text x="${50 + 130 * j}" y="15" fill="${colors[j]}">${label}</text><polyline stroke="${colors[j]}" stroke-width="3" stroke-dasharray="${["none", "7 3", "2 3"][j]}" fill="none" points="${h[k].map((v, i) => [50 + i * 17, y(v)].join(",")).join(" ")}"/>`).join("")}</svg>`,
    );
  }
  function download(name, rows) {
    const url = URL.createObjectURL(
      new Blob([rows.map((r) => r.join(",")).join("\r\n")], {
        type: "text/csv",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = name + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }
  async function meter(file, year) {
    if (file.size > 512000) throw Error("CSV exceeds 512 kB.");
    const lines = (await file.text()).replace(/\r?\n$/, "").split(/\r?\n/);
    const count = year === 2024 ? 8784 : 8760;
    if (lines.shift() !== "timestamp,kwh" || lines.length !== count)
      throw Error("Expected timestamp,kwh and " + count + " hourly records.");
    const bytes = new Uint8Array(count * 4),
      view = new DataView(bytes.buffer);
    lines.forEach((line, i) => {
      const [stamp, v, ...rest] = line.split(",");
      const expected = new Date(Date.UTC(year, 0, 1, i))
        .toISOString()
        .slice(0, 16);
      if (
        rest.length ||
        stamp !== expected ||
        !/^\d+(\.\d{1,3})?$/.test(v) ||
        Number(v) > 100000
      )
        throw Error(
          "Invalid CSV row " +
            (i + 2) +
            ". Expected " +
            expected +
            " and 0–100000 kWh.",
        );
      view.setUint32(4 * i, Math.round(Number(v) * 1000), true);
    });
    return btoa(String.fromCharCode(...bytes));
  }
  async function request(path, body) {
    const res = await apiFetch(
      path,
      body
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        : {},
      1,
    );
    const data = await res.json();
    if (!res.ok) throw Error(data.detail || "Request failed");
    return data;
  }
  function report(out, d, c) {
    const { A, B, C, D } = d.cases,
      h = d.hourly;
    const day = new Date(Date.UTC(c.year, 0, c.day)).toISOString().slice(0, 10);
    const profiles = [
      ["baseline", "A · baseline"],
      ["managed", "B–D · load"],
      ["grid", "D · grid"],
    ];
    const hours = h.grid.map((_, i) => [
      i,
      ...Object.values(h).map((v) => v[i]),
    ]);
    const annual = Object.entries(metrics).map(([k, v]) => [
      v,
      ...Object.values(d.cases).map((row) => row[k]),
    ]);
    const delta = D.npv_inr - C.npv_inr;
    const groups = Object.entries(d.groups).sort(
      (a, b) => b[1].saved_kwh - a[1].saved_kwh,
    );
    const input = { ...c, meter: !!c.meter };
    out.innerHTML =
      panel(
        "Geo-Smart BESS · " + c.city.toUpperCase() + " / " + c.year,
        `<p>${d.source} · Scenario D compared with A · Annual simulation</p>
 <div class="stats">${[
   ["Conserved", D.saved_kwh / 1000, "MWh"],
   ["Shifted", D.shifted_kwh / 1000, "MWh"],
   ["Import reduction", D.avoided_kwh / 1000, "MWh"],
   ["Peak reduction", A.peak_kw - D.peak_kw, "kW"],
 ]
   .map(([k, v, u]) => `<div>${k}<strong>${fmt(v)} ${u}</strong></div>`)
   .join("")}</div>
 <div class="actions"><button id="ca-year">Annual CSV</button><button id="ca-day">Hourly CSV · ${day}</button><button id="ca-print">Print audit</button></div>`,
      ) +
      `<div class="pair">${chart("Campus demand · kW / " + day, h, profiles)}${chart(
        "Solar alignment · kW / IST",
        h,
        [
          ["managed", "Demand"],
          ["pv", "PV"],
          ["grid", "Grid"],
        ],
      )}
 ${chart("Stored energy · kWh / IST", h, [["soc", "End of hour"]])}
 ${panel(
   "Where to start",
   `<p>${groups.length ? "Check after-hours settings first in " + groups[0][0] + ". Only idle room equipment is eligible." : "Meter totals reveal no eligible circuits. All consumption is protected."}</p>
 <p>Storage adds ₹${fmt(delta)} in NPV vs C and changes retained solar by ${fmt(D.self_kwh - C.self_kwh)} kWh. ${delta <= 0 ? "Defer storage on these terms." : "Check replacement costs and supplier quotes before investing."}</p>
 <p>1. Meter a block and agree exclusions. 2. Trial schedules with manual override. 3. Check bills, comfort and task completion before scaling.</p>`,
 )} </div>` +
      panel(
        "Annual comparison",
        `<p>A Conventional · B Managed · C Managed + solar · D Managed + solar + battery</p>${table(["Annual metric", "A", "B", "C", "D"], annual)}
 <p>Saved energy removes idle demand. Shifted tasks still consume energy. Retained solar includes conversion losses and any increase in stored energy. Grid supply is assumed continuous. No backup performance is inferred.</p>
 <p>Bills use hourly imports and monthly peak kVA at regional power factor, with no export credit. Net savings subtract 1% of capital per year. NPV discounts constant annual net savings at 8% and includes modelled pack replacement if due. Simple payback divides capital by positive net savings before replacements. A dash means no positive savings.</p>
 <p>CO₂ uses 0.727 kg per imported kWh, <a href="https://www.cea.nic.in/api/dashboardReports/view-pdf/en/7c7eaae9-5250-481d-8663-1489e9c4d27e#page=28">CEA Annual Report 2024–25, p. 28</a>, India FY 2023–24 average. Excludes embodied emissions and marginal effects.</p>`,
      ) +
      (groups.length
        ? panel(
            "Building mix · synthetic",
            table(
              ["Group", "Installed kW", "A · kWh", "Saved kWh"],
              groups.map(([k, v]) => [
                k,
                v.installed_kw,
                v.load_kwh,
                v.saved_kwh,
              ]),
            ) +
              table(
                ["Plug task · " + day, "From IST", "To IST", "kWh"],
                d.tasks.map((t) => [t.group, t.origin, t.destination, t.kwh]),
              ),
          )
        : "") +
      panel(
        "Hourly audit · " + day + " IST",
        `<p>One-hour energy in kWh, end-of-hour SOC in kWh and pack temperature in °C. Grid and battery columns refer to D.</p>${table(["Hour", ...Object.keys(h)], hours)}`,
      ) +
      panel(
        "Run assumptions",
        `<p>Regional rates below apply unless overridden. Mono PERC · tropical LFP · estimated pack life ${fmt(d.life)} yr. Input meter values omitted.</p><pre>${esc(JSON.stringify({ input, regional: d.tariff }, null, 1))}</pre>`,
      );
    out.querySelector("#ca-year").onclick = () =>
      download(c.city + c.year, [
        ["case", ...Object.keys(metrics)],
        ...Object.entries(d.cases).map(([k, v]) => [
          k,
          ...Object.keys(metrics).map((m) => v[m]),
        ]),
      ]);
    out.querySelector("#ca-day").onclick = () =>
      download(c.city + day, [["hour_ist", ...Object.keys(h)], ...hours]);
    out.querySelector("#ca-print").onclick = () => window.print();
  }
  async function mount(page) {
    const token = (active = {});
    page.innerHTML =
      '<div id="campus"><section class="lead"><small>CAMPUS INTELLIGENCE / ANNUAL STUDY</small><h2>Which loads can wait until noon?</h2>Compare demand controls, rooftop solar and storage with the same service requirements.</section><div role="status">Loading campus assumptions…</div></div>';
    const root = page.querySelector("#campus"),
      status = root.querySelector("[role=status]");
    try {
      const { preset: p, cities, tariffs } = await request("/campus/config");
      if (token !== active) return;
      const field = (k, label, value, max = 10000, min = 0, step = "any") =>
        `<label>${label}<input name="${k}" type="number" min="${min}" max="${max}" step="${step}" value="${value ?? ""}" ${value === null ? "" : "required"}></label>`;
      const select = (k, label, values) =>
        `<label>${label}<select name="${k}">${values.map((v) => `<option ${v === p[k] ? "selected" : ""}>${v}</option>`).join("")}</select></label>`;
      const labels = [
        "Buildings",
        "Occupancy (0–1)",
        "Open hour",
        "Close hour",
        "Lights",
        "HVAC",
        "Fans",
        "Plugs",
        "Lab",
        "Critical",
      ];
      status.insertAdjacentHTML(
        "beforebegin",
        `<form><h3>Faculty of Technology, University of Delhi · illustrative preset</h3>
 <p>All campus inputs are assumptions. No university bills or meters supplied. Change the defaults to explore another site.</p>
 <div class="fields">${select("city", "Weather anchor", cities)}${select("year", "Archive year", [2023, 2024, 2025])}${field("day", "Audit day of year", p.day, 366, 1, 1)}${field("pv_kwp", "Rooftop PV · kWp", p.pv_kwp)}${field("battery_kwh", "Battery · kWh", p.battery_kwh)}${field("inverter_kw", "Inverter · kW", p.inverter_kw)}</div>
 <details><summary>Buildings, occupancy and installed loads</summary><p>Per building in kW. Installed load is the sum of six circuits. Use 0–24 for continuous service. Critical equipment runs around the clock. Lab operations follow occupancy and cannot shift.</p>
 ${Object.entries(p.buildings)
   .map(
     ([k, b], i) =>
       `<fieldset><legend>${k}</legend><div class="fields">${Object.entries(b)
         .map(([key, v], j) =>
           field(
             i + key,
             labels[j],
             v,
             [100, 1, 23, 24][j],
             j === 3 ? 1 : 0,
             [0, 2, 3].includes(j) ? 1 : "any",
           ),
         )
         .join("")}</div></fieldset>`,
   )
   .join("")}</details>
 <details><summary>Calendar, task limits and tariffs</summary><div class="fields">
 <label>Vacation months<input name="vacation" value="${p.vacation}"></label><label>Holidays · MM-DD<input name="holidays" value="${p.holidays}"></label>
 ${field("recovery", "Idle recovery (0–1)", p.recovery, 1)}${field("flexible", "Eligible plug share (0–0.2)", p.flexible, 0.2)}
 ${field("control_cost", "Controls · ₹", p.control_cost, 1e9, 1000)}${field("energy_rate", "Flat override · ₹/kWh", null, 1000)}${field("demand_rate", "Override · ₹/kVA/month", null, 1000)}</div>
 <p id="ca-rate"></p><p>Separate dates and months with commas. Occupancy drops on weekends and breaks. Closed rooms draw 10% of weather-adjusted lighting, fan and HVAC loads before recovery. A daily plug task can move from the final open hour to the lowest demand less potential PV within hours. B uses the same schedule as C and D. This heuristic assumes known weather.</p></details>
 <details><summary>Import an authorized gross meter CSV</summary><p>Plain timestamp,kwh header then YYYY-MM-DDTHH:00,12.345 in IST for every hour starting January 1. Up to three decimals. No missing hours. Values are sent to the simulation server. All meter demand is protected. No savings or building split inferred.</p><label>Hourly CSV<input type="file" accept=".csv" name="file"></label></details>
 <div class="actions"><button type="submit">Compare four scenarios →</button><button type="reset">Restore preset</button></div></form>`,
      );
      const form = root.querySelector("form"),
        f = form.elements;
      const out = document.createElement("div");
      root.append(out);
      const update = () => {
        const t = tariffs[f.city.value];
        root.querySelector("#ca-rate").textContent =
          "Blank overrides use illustrative regional rates. Base / solar / peak ₹" +
          [t.base_import_inr_kwh, t.tod_solar_inr_kwh, t.tod_peak_inr_kwh].join(
            " / ",
          ) +
          " per kWh · demand ₹" +
          t.demand_charge_inr_kva_mo +
          " per kVA/month.";
        f.day.max = f.year.value === "2024" ? 366 : 365;
        out.replaceChildren();
        status.textContent = "";
      };
      form.oninput = update;
      form.onreset = () => setTimeout(update);
      update();
      form.onsubmit = async (e) => {
        e.preventDefault();
        update();
        const c = structuredClone(p);
        for (const key of Object.keys(p)) {
          if (key === "city") c.city = f.city.value;
          else if (["holidays", "vacation"].includes(key)) {
            const s = f[key].value.trim();
            c[key] = s
              ? s
                  .split(",")
                  .map((v) => (key === "holidays" ? v.trim() : Number(v)))
              : [];
          } else if (!["buildings", "meter"].includes(key))
            c[key] = f[key].value === "" ? null : Number(f[key].value);
        }
        Object.values(c.buildings).forEach((b, i) =>
          Object.keys(b).forEach((k) => (b[k] = Number(f[i + k].value))),
        );
        const file = f.file.files[0];
        const lock = (value) =>
          Array.from(f).forEach((el) => (el.disabled = value));
        lock(true);
        status.textContent = "Checking annual inputs…";
        try {
          if (file) c.meter = await meter(file, c.year);
          if (active !== token) return;
          const job = await request("/jobs", {
            operation: "campus",
            inputs: c,
          });
          const path = "/jobs/" + job.job_id;
          while (active === token) {
            const state = await request(path);
            if (state.status === "completed") {
              const data = await request(path + "/result");
              if (active !== token) return;
              report(out, data, c);
              status.textContent = "Annual comparison complete.";
              break;
            }
            if (!["queued", "running"].includes(state.status))
              throw Error(state.error || state.status);
            status.textContent = state.stage || state.status;
            await new Promise((done) => setTimeout(done, 450));
          }
        } catch (err) {
          status.textContent = err.message;
        } finally {
          lock(false);
        }
      };
    } catch (err) {
      status.textContent = "Unable to load campus settings. " + err.message;
    }
  }
  window.GeoSmartCampus = {
    mount,
    unmount() {
      active = null;
    },
  };
})();
