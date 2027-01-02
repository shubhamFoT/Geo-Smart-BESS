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
    existing_kwh: "Existing PV · kWh",
    additional_kwh: "New PV · kWh",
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
  async function request(path, body, signal) {
    const res = await apiFetch(
      path,
      body
        ? {
            signal, method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        : {signal},
    );
    if (res.status === 404) throw Error("Job expired or server restarted. Submit again.");
    if (res.status === 429) throw Error("Queue full. Retry in " + (res.headers.get("Retry-After") || 10) + " seconds.");
    const data = await res.json();
    if (!res.ok) throw Error(data.detail || "Request failed");
    return data;
  }
  const names = {
    fot: "Legacy Delhi — nine synthetic buildings",
    north: "University of Delhi — North Campus",
    iitgn: "IIT Gandhinagar",
    custom: "Custom university campus",
  };
  const scope = {
    fot: "Historical scenario including hypothetical residences. The new FoT building excludes DU hostels and off-campus PGs.",
    north:
      "Selected North Campus core around University Enclave and adjacent colleges. Separate illustrative accounts and equivalent blocks. College loads exclude university shared services. The DU RESCO proposal is excluded.",
    iitgn:
      "Campus-wide synthetic load. Baseline includes efficient lighting, occupancy controls, solar hot water and responsive cooling. Only residual idle loads are eligible. Existing storage unknown.",
    custom:
      "Editable single-account example. Replace the sample assumptions with local evidence.",
  };
  const evidence = {
    fot: "No institutional measurements.",
    custom: "No institutional reference assigned.",
    north:
      '<a href="https://www.dr.du.ac.in/sites/default/files/2025-04/DRC%202024-25%20Annual%20Report%20_compressed.pdf">Daulat Ram annual report</a> · 333 kWdc installed. Other solar quantities unknown. Zero excludes unquantified systems.',
    iitgn:
      '<a href="https://iitgn.ac.in/assets/pdfs/nirf/nirf-2026/SDG_Institution_NIRF_2026.pdf">NIRF 2026, pp. 2–3</a> · AY 2024–25 consumption 15,964,751 kWh, renewable generation 626,501 kWh, built area 2,169,552 ft². <a href="https://csd.iitgn.ac.in/wp/practice3/">Installed PV</a> 500 kWp. Dates and gross meter coverage unresolved. Annual totals are context only. Hostel capacity is not occupancy.',
  };
  const fold = (title, body) =>
    `<details><summary>${title}</summary>${body}</details>`;
  function assumptions(c, d, json) {
    const t = d.tariff,
      accounts = c.accounts.length ? c.accounts.filter((a) => a.enabled) : [c];
    const blocks = accounts.flatMap((a) =>
      Object.entries(a.buildings).map(([k, b]) => [
        (a.name ? a.name + " / " : "") + k,
        ...Object.values(b),
      ]),
    );
    const count = accounts.length;
    const rates = accounts.map((a) => [
      a.name || "Campus",
      a.existing_kwp,
      a.energy_rate ?? c.energy_rate ?? "Regional",
      a.demand_rate ?? c.demand_rate ?? t.demand_charge_inr_kva_mo,
      d.accounts?.[a.name]?.life ?? d.life,
    ]);
    return panel(
      "Run assumptions",
      `<h4>${names[c.profile]} · ${c.city} / ${c.year} IST</h4>
    <p>${scope[c.profile]} ${count} active account(s) · ${c.meter ? "Imported annual aggregate" : blocks.reduce((s, b) => s + b[1], 0) + " equivalent buildings"}.</p>
    <div class="stats">${[
      ["Existing PV", accounts.reduce((s, a) => s + a.existing_kwp, 0), "kWp"],
      ["Proposed PV", count * c.pv_kwp, "kWp"],
      ["New tropical LFP", count * c.battery_kwh, "kWh"],
      ["Inverter", count * c.inverter_kw, "kW"],
    ]
      .map(
        ([label, x, u]) => `<div>${label}<strong>${fmt(x)} ${u}</strong></div>`,
      )
      .join("")}</div>
    <p>Estimated battery lifetime · ${count === 1 ? fmt(rates[0][4]) + " years" : "see individual accounts below"}. Mono PERC PV. Existing assets carry no new capital charge.</p>` +
        (c.meter
          ? ""
          : fold(
              "Inventory, operating hours and equipment",
              `<p>Per building in kW · occupancy fraction · local opening to closing hour. Break months ${c.vacation.join(", ") || "none"} · holidays ${esc(c.holidays.join(", ") || "none")}. Recover ${fmt(c.recovery * 100)}% of closed-room idle demand. Flexible plugs ${fmt(c.flexible * 100)}%.</p>` +
                table(
                  [
                    "Category",
                    "Count",
                    "Occupancy",
                    "Open",
                    "Close",
                    "Lights kW",
                    "HVAC kW",
                    "Fans kW",
                    "Plugs kW",
                    "Lab kW",
                    "Critical kW",
                  ],
                  blocks,
                ),
            )) +
        fold(
          "Tariffs, finance and estimated lifetime",
          table(
            [
              "Account",
              "Existing kWp",
              "₹/kWh",
              "₹/kVA/month",
              "Estimated battery lifetime · yr",
            ],
            rates,
          ) +
            `<p>Illustrative regional base / solar / peak ₹${[t.base_import_inr_kwh, t.tod_solar_inr_kwh, t.tod_peak_inr_kwh].join(" / ")} per kWh · PF ${t.power_factor}. Controls ₹${fmt(count * c.control_cost)} · 11 years · 8% discount · 1% annual maintenance · zero export credit.</p>`,
        ) +
        `<h4>Data provenance and uncertainty</h4><dl><dt>Officially reported</dt><dd>${evidence[c.profile]}</dd><dt>Imported measurement</dt><dd>${c.meter ? "Full year · intervals withheld" : "None"}</dd>
    <dt>Modelled estimate</dt><dd>Open-Meteo ${c.profile === "iitgn" ? "ERA5 · 23.21° N, 72.685° E · outside ML domain · " : ""}${c.year === 2024 ? 8784 : 8760} hourly records. Physics dispatch. ${c.meter ? "" : "Synthetic schedules."}</dd>
    <dt>User assumption</dt><dd>Editable scenario values, tariffs and investments. Floor area ${fmt(c.area_m2)} m² · occupants ${fmt(c.occupants)}.</dd>
    <dt>Unknown</dt><dd>Meter boundaries, applicable contracts, roof feasibility and residual flexibility need verification. No hourly validation. ${c.meter ? "" : `Scaling connected ratings from 70% to 140% gives ${fmt((0.7 * d.cases.A.load_kwh) / 1e6)}–${fmt((1.4 * d.cases.A.load_kwh) / 1e6)} GWh baseline demand. Illustrative stress range only.`}</dd></dl>` +
        fold(
          "Advanced Technical Details",
          `<div class="actions"><button id="ca-copy">Copy JSON</button><button id="ca-download">Download Assumptions</button><span aria-live="polite"></span></div><pre tabindex="0">${esc(json)}</pre>`,
        ),
    );
  }
  function compare(view, runs) {
    const keys = ["fot", "north", "iitgn"];
    const fields = {
      kwh_m2: "A · kWh/m²",
      kwh_person: "A · kWh/occupant",
      peak_pct: "Peak reduction %",
      conserved_pct: "Conserved %",
      renewable_pct: "D · renewable share of end use %",
      bill_saving_per_kwh: "Bill savings ₹/baseline kWh",
    };
    view.innerHTML = panel(
      "Campus comparison",
      `<p>Run each profile to populate its column. Latest results this session · D versus A. Different coverage, tariffs and assumptions preclude ranking. A dash indicates missing data or an undefined ratio.</p>` +
        table(
          ["Annual metric", ...keys.map((k) => names[k])],
          [
            ["Weather", ...keys.map((k) => runs[k]?.weather)],
            ["Coverage", ...keys.map((k) => runs[k]?.coverage)],
            ...["load_kwh", "grid_kwh", "peak_kw", "bill_inr"].map((m) => [
              "A · " + metrics[m],
              ...keys.map((k) => runs[k]?.cases.A[m]),
            ]),
            ...Object.entries(fields).map(([m, label]) => [
              label,
              ...keys.map((k) => runs[k]?.normalized[m]),
            ]),
            ...Object.entries(metrics).map(([m, label]) => [
              "D · " + label,
              ...keys.map((k) => runs[k]?.cases.D[m]),
            ]),
          ],
        ),
    );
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
    const hours = (h.grid || []).map((_, i) => [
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
    const { meter: privateData, ...input } = c;
    const json = JSON.stringify(
      {
        input,
        source: d.source,
        regional: d.tariff,
        technology: "Tropical LFP",
        estimated_life_years: d.accounts
          ? Object.values(d.accounts).map((a) => a.life)
          : d.life,
      },
      null,
      2,
    );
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
 <div class="actions"><button id="ca-year">Annual CSV</button>${c.meter ? "" : `<button id="ca-day">Hourly CSV · ${day}</button>`}<button id="ca-print">Print audit</button></div>`,
      ) +
      (c.meter
        ? ""
        : `<div class="pair">${chart("Campus demand · kW / " + day, h, profiles)}${chart(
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
 )} </div>`) +
      panel(
        "Annual comparison",
        `<p>A Existing · B Managed with existing PV · C Managed + PV expansion · D Managed + solar + battery</p>${table(["Annual metric", "A", "B", "C", "D"], annual)}
 <p>Saved energy removes idle demand. Shifted tasks still consume energy. Retained solar includes conversion losses and any increase in stored energy. Grid supply is assumed continuous. No backup performance is inferred.</p>
 <p>Bills use hourly imports and monthly peak kVA at regional power factor, with no export credit. Net savings subtract 1% of capital per year. NPV discounts constant annual net savings at 8% and includes modelled pack replacement if due. Simple payback divides capital by positive net savings before replacements. A dash means no positive savings.</p>
 <p>CO₂ uses 0.727 kg per imported kWh, <a href="https://cea.nic.in/api/cdm-report-version/view-pdf/hi/76#page=24">CEA Baseline Database, Annexure I</a>, India FY 2023–24 average. Excludes embodied emissions and marginal effects. Storage losses may increase imports.</p>`,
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
      (d.accounts
        ? panel(
            "Independent accounts",
            Object.entries(d.accounts)
              .map(([n, r]) =>
                fold(
                  n,
                  table(
                    ["Annual metric", "A", "B", "C", "D"],
                    Object.entries(metrics).map(([k, v]) => [
                      v,
                      ...Object.values(r.cases).map((x) => x[k]),
                    ]),
                  ),
                ),
              )
              .join(""),
          )
        : "") +
      assumptions(c, d, json) +
      (c.meter
        ? ""
        : fold(
            "Hourly audit · " + day + " IST",
            `<p>Hourly kWh · SOC at end of hour · individual pack temperature in °C where available.</p>${table(["Hour", ...Object.keys(h)], hours)}`,
          ));
    out.querySelector("#ca-copy").onclick = async (e) => {
      const note = e.target.parentElement.querySelector("span");
      try {
        await navigator.clipboard.writeText(json);
        note.textContent = "Copied.";
      } catch {
        note.textContent = "Clipboard unavailable. Select the text below.";
      }
    };
    out.querySelector("#ca-download").onclick = () => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([json], { type: "application/json" }),
      );
      a.download = "assumptions.json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    };
    out.querySelector("#ca-year").onclick = () =>
      download(c.city + c.year, [
        ["case", ...Object.keys(metrics)],
        ...Object.entries(d.cases).map(([k, v]) => [
          k,
          ...Object.keys(metrics).map((m) => v[m]),
        ]),
      ]);
    if (!c.meter)
      out.querySelector("#ca-day").onclick = () =>
        download(c.city + day, [["hour_ist", ...Object.keys(h)], ...hours]);
    out.querySelector("#ca-print").onclick = () => window.print();
  }
  async function mount(page) {
    const token = (active = {});
    const [,profile="iitgn",section]=location.hash.split("/");
    if(section!=="live"&&!/^[1-8]$/.test(section)){
      page.innerHTML='<p role="status">Opening campus planner…</p>';
      try{
        const module=await import("../plant/simple471.mjs");
        if(active===token)token.close=module.mount(page);
      }catch{if(active===token)page.innerHTML='<p role="alert">Planner unavailable. Reload to retry.</p>';}
      return;
    }
    if(section!=="live"){
      page.innerHTML=`<div class="audit471"><h2>Advanced Engineering &amp; Evidence</h2>
      <div class="gs-links"><a id="simpleLink471" href="#campus/${profile}/describe">Campus planner</a>
      <a id="live471" href="#campus/${profile}/live">Live annual study</a>
      <a href="./plant/">Network design lab</a>
      <a href="https://github.com/shubhamFoT/Geo-Smart-BESS/tree/main/reports/v4_4/investigation">AC and MILP benchmarks</a>
      <a href="#finance/2">Financial sensitivity</a><a href="#evidence">Research &amp; Evidence</a></div></div>
      <div id="guide47" role="region" aria-label="Eight-step campus audit"></div>`;
      const guide=page.querySelector("#guide47");
      try{
        const [audit,planner]=await Promise.all([import("../plant/guide47.mjs"),import("../plant/simple471.mjs")]);
        if(active===token)token.close=await audit.mount(guide,planner.auditDraft(profile));
      }catch{guide.textContent="Audit unavailable. Reload to retry.";}
      return;
    }
    page.innerHTML=`<div id="campus"><section class="lead">
      <h2>Live annual study</h2><p>Historical model · compare separately from the revised AC study. Inputs submitted here go to the simulation server.</p>
      <div class="gs-links"><a href="#campus/${profile}/1">Return to audit</a><a href="./plant/">Network design lab</a></div>
      </section><div role="status">Loading campus assumptions…</div></div>`;
    const root=page.querySelector("#campus"),status=root.querySelector("[role=status]");
    try {
      const connection=new AbortController();
      token.cancel=()=>connection.abort();
      const { profiles, cities, tariffs } = await request("/campus/config",null,connection.signal);
      token.cancel=null;
      if (token !== active) return;
      const runs = {},
        drafts = {},
        view = document.createElement("div"),
        out = document.createElement("div");
      root.append(out, view);
      root.querySelector(".lead").insertAdjacentHTML(
        "afterend",
        `<section><label>Campus profile<select id="ca-profile">${Object.entries(
          names,
        )
          .map(([k, n]) => `<option value="${k}">${n}</option>`)
          .join(
            "",
          )}</select></label><p id="ca-scope"></p><button id="ca-compare" aria-expanded="false">Campus comparison</button></section>`,
      );
      const picker = root.querySelector("#ca-profile"),
        toggle = root.querySelector("#ca-compare");
      view.hidden = true;
      toggle.onclick = () => {
        view.hidden = !view.hidden;
        toggle.setAttribute("aria-expanded", String(!view.hidden));
        if (!view.hidden) {
          compare(view, runs);
          view.tabIndex = -1;
          view.focus();
          view.scrollIntoView();
        }
      };
      picker.onchange = () => render();
      function render(reset = false) {
        const key = picker.value,
          p = profiles[key],
          north = key === "north",
          gn = key === "iitgn";
        const previous = root.querySelector("form");
        if (previous) {
          drafts[previous.dataset.key] = previous;
          previous.remove();
        }
        view.hidden = true;
        toggle.setAttribute("aria-expanded", "false");
        root.querySelector("#ca-scope").textContent = scope[key];
        out.replaceChildren();
        status.textContent = "";
        if (!reset && drafts[key]) {
          status.before(drafts[key]);
          return;
        }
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
        const inventory = (blocks, prefix = "") =>
          Object.entries(blocks)
            .map(
              ([name, b], i) =>
                `<fieldset><legend>${name}</legend><div class="fields">${Object.entries(
                  b,
                )
                  .map(([k, v], j) =>
                    field(
                      prefix + i + k,
                      labels[j] + (j >= 4 ? " · kW" : ""),
                      v,
                      [100, 1, 23, 24][j],
                      j === 3 ? 1 : 0,
                      [0, 2, 3].includes(j) ? 1 : "any",
                    ),
                  )
                  .join("")}</div></fieldset>`,
            )
            .join("");
        status.insertAdjacentHTML(
          "beforebegin",
          `<form data-key="${key}"><h3>Annual study · ${names[key]}</h3>
 <p>${evidence[key]} ${north ? "New PV, battery, inverter and control cost apply to each enabled account. Local rates override common assumptions." : ""} Tariffs and new capacity are illustrative.</p>
 <div class="fields">${select("city", "Weather anchor", gn || north ? [p.city] : cities)}${select("year", "Archive year", gn ? [2025] : [2023, 2024, 2025])}${field("day", "Audit day of year", p.day, 366, 1, 1)}${north ? "" : field("existing_kwp", "Existing PV · kWp", p.existing_kwp)}${field("pv_kwp", "Additional PV · kWp", p.pv_kwp)}${field("battery_kwh", "New battery · kWh", p.battery_kwh)}${field("inverter_kw", "Inverter · kW", p.inverter_kw)}${field("area_m2", "In-scope floor area · m²", p.area_m2, 1e9, 0.01)}${field("occupants", "Unique occupants", null, 1e7, 1, 1)}</div>
 <details ${north ? "open" : ""}><summary>${north ? "Institutions and independent accounts" : "Buildings, occupancy and installed loads"}</summary><p>Equivalent blocks. Circuit ratings per building. Use 0–24 for continuous service. Critical loads run continuously. Lab operations follow occupancy and cannot shift.</p>
 ${north ? p.accounts.map((a, i) => `<div class="account"><label><input type="checkbox" checked name="enabled${i}">${a.name}</label>${fold("Edit account and schedule", `<div class="fields">${field("pv" + i, "Installed PV · kWp", a.existing_kwp)}${field("rate" + i, "Energy · ₹/kWh", null, 1000)}${field("demand" + i, "Demand · ₹/kVA/month", null, 1000)}</div>` + inventory(a.buildings, i + "-"))}</div>`).join("") : inventory(p.buildings)}</details>
 <details><summary>Calendar, task limits and tariffs</summary><div class="fields">
 <label>Vacation months<input name="vacation" value="${p.vacation}"></label><label>Holidays · MM-DD<input name="holidays" value="${p.holidays}"></label>
 ${field("recovery", "Idle recovery (0–1)", p.recovery, 1)}${field("flexible", "Eligible plug share (0–0.2)", p.flexible, 0.2)}
 ${field("control_cost", "Controls · ₹", p.control_cost, 1e9, 1000)}${field("energy_rate", "Flat override · ₹/kWh", null, 1000)}${field("demand_rate", "Override · ₹/kVA/month", null, 1000)}</div>
 <p id="ca-rate"></p><p>Separate dates and months with commas. Occupancy drops on weekends and breaks. Closed rooms draw ${gn ? 2 : 10}% of weather-adjusted lighting, fan and HVAC loads before recovery. A daily plug task can move from the final open hour to the lowest demand less potential PV within hours. B uses the same schedule as C and D. This heuristic assumes known weather.</p></details>
 ${north ? "" : `<details><summary>Import an authorized gross meter CSV</summary><p>Plain timestamp,kwh header then YYYY-MM-DDTHH:00,12.345 in IST for every hour starting January 1. Up to three decimals. No missing hours. Values are sent to the simulation server. All meter demand is protected. No savings or building split inferred.</p><label>Hourly CSV<input type="file" accept=".csv" name="file"></label></details>`}
 <div class="actions"><button type="submit">Compare four scenarios →</button><button type="reset">Restore preset</button></div></form>`,
        );
        const form = root.querySelector("form"),
          f = form.elements;

        const update = () => {
          const t = tariffs[f.city.value];
          root.querySelector("#ca-rate").textContent =
            "Blank overrides use illustrative regional rates. Base / solar / peak ₹" +
            [
              t.base_import_inr_kwh,
              t.tod_solar_inr_kwh,
              t.tod_peak_inr_kwh,
            ].join(" / ") +
            " per kWh · demand ₹" +
            t.demand_charge_inr_kva_mo +
            " per kVA/month.";
          f.day.max = f.year.value === "2024" ? 366 : 365;
          out.replaceChildren();
          status.textContent = "";
        };
        form.oninput = () => {
          delete runs[key];
          compare(view, runs);
          update();
        };
        form.onreset = (e) => {
          e.preventDefault();
          delete runs[key];
          render(true);
        };
        form.addEventListener(
          "invalid",
          (e) => {
            let el = e.target;
            while ((el = el.parentElement))
              if (el.tagName === "DETAILS") el.open = true;
          },
          true,
        );
        update();
        form.onsubmit = async (e) => {
          e.preventDefault();
          if (token.cancel) return;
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
            } else if (
              !["buildings", "meter", "accounts", "profile"].includes(key) &&
              f[key]
            )
              c[key] = f[key].value === "" ? null : Number(f[key].value);
          }
          Object.values(c.buildings).forEach((b, i) =>
            Object.keys(b).forEach((k) => (b[k] = Number(f[i + k].value))),
          );
          c.accounts.forEach((a, i) => {
            a.enabled = f["enabled" + i].checked;
            a.existing_kwp = Number(f["pv" + i].value);
            for (const [k, prefix] of [
              ["energy_rate", "rate"],
              ["demand_rate", "demand"],
            ]) {
              const v = f[prefix + i].value;
              a[k] = v === "" ? null : Number(v);
            }
            Object.values(a.buildings).forEach((b, j) =>
              Object.keys(b).forEach(
                (k) => (b[k] = Number(f[i + "-" + j + k].value)),
              ),
            );
          });
          if (north && !c.accounts.some((a) => a.enabled)) {
            status.textContent = "Enable at least one account.";
            return;
          }
          const file = f.file?.files[0];
          const lock = (value) =>
            [picker, ...Array.from(f)].forEach((el) => (el.disabled = value));
          lock(true);
          const cancel = document.createElement("button");
          cancel.textContent = "Cancel study";
          cancel.type = "button";
          status.after(cancel);
          let cancelled = false, path;
          const pending=new AbortController();
          const unsubscribe = () => fetch(API_BASE + path, {method:"DELETE"}).catch(() => {});
          token.cancel = cancel.onclick = () => {
            cancelled = true;
            pending.abort();
            if (path) unsubscribe();
            cancel.disabled = true;
            status.textContent = "Cancellation requested…";
          };
          status.textContent = "Checking annual inputs…";
          try {
            if (file) c.meter = await meter(file, c.year);
            if (cancelled || active !== token) return;
            const job = await request("/jobs", {
              operation: "campus",
              inputs: c,
            },pending.signal);
            path = "/jobs/" + job.job_id;
            if (cancelled) return unsubscribe();
            while (!cancelled && active === token) {
              const state = await request(path,null,pending.signal);
              if (cancelled) return;
              if (state.status === "completed") {
                const data = await request(path + "/result",null,pending.signal);
                if (cancelled || active !== token) return;
                report(out, data, c);
                runs[key] = {
                  cases: data.cases,
                  normalized: data.normalized,
                  weather: c.city + " " + c.year,
                  coverage: c.meter
                    ? "Imported measurement"
                    : north
                      ? Object.keys(data.accounts).length + " accounts"
                      : "Synthetic",
                };
                compare(view, runs);
                out.tabIndex = -1;
                out.focus();
                out.scrollIntoView();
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
            cancel.remove();
            token.cancel = null;
            if (cancelled) status.textContent = "Cancelled. Submit again to retry.";
            lock(false);
          }
        };
      }
      render();
    } catch (err) {
      status.textContent = "Unable to load campus settings. " + err.message;
      const retry=document.createElement("button");
      retry.textContent="Retry live study";retry.onclick=()=>mount(page);
      status.after(retry);
    }
  }
  window.GeoSmartCampus = {
    mount,
    unmount() {
      active?.close?.();
      active?.cancel?.();
      active = null;
    },
  };
})();
