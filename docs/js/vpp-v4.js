(function () {
    "use strict";

    const API = location.hostname.endsWith("github.io")
        ? "https://geo-smart-bess.onrender.com"
        : "";

    const modes = [
        "baseline",
        "independent",
        "coordinated"
    ];

    const labels = {
        baseline: "Solar-only",
        independent: "Independent BESS",
        coordinated: "Coordinated VPP"
    };

    const colors = {
        baseline: "#dc2626",
        independent: "#d97706",
        coordinated: "#16a34a"
    };

    const cities = [
        "jaipur","delhi","patna","bhopal",
        "mumbai","pune","chennai","kochi",
        "guwahati","dehradun","leh"
    ];

    const batteries = {
        lfp_tropic_max: "LFP Tropic-Max",
        climate_flex_ip65: "Climate-Flex IP65",
        climate_flex_naion: "Climate-Flex Na-ion",
        nmc_generic: "Generic NMC"
    };

    const esc = value => String(value).replace(
        /[&<>"']/g,
        ch => ({
            "&":"&amp;",
            "<":"&lt;",
            ">":"&gt;",
            '"':"&quot;",
            "'":"&#39;"
        })[ch]
    );

    const fmt = (value, digits = 2) =>
        Number.isFinite(value)
            ? value.toLocaleString("en-IN", {
                minimumFractionDigits: digits,
                maximumFractionDigits: digits
            })
            : "N/A";

    const title = value =>
        value.charAt(0).toUpperCase() + value.slice(1);

    const option = (value,label) =>
        `<option value="${esc(value)}">${esc(label)}</option>`;

    const kpi = (label,value,note="") => `
        <div class="vpp-kpi">
            <div class="vpp-kpi-label">${esc(label)}</div>
            <div class="vpp-kpi-value">${esc(value)}</div>
            <div class="vpp-kpi-note">${esc(note)}</div>
        </div>`;

    let cleanup = null;

    function unmount() {
        if (cleanup) cleanup();
        cleanup = null;
    }

    function chart(heading,xlabels,series,unit,bounds=null) {

        const values = series.flatMap(s =>
            s.values.filter(Number.isFinite)
        );

        let min = bounds ? bounds[0] : Math.min(0,...values);
        let max = bounds ? bounds[1] : Math.max(0,...values);

        if (max <= min) max = min + 1;

        const x = i => 65 + i * 570 /
            Math.max(1,xlabels.length-1);

        const y = v => 225 -
            (v-min)/(max-min)*190;

        const ticks = Array.from({length:5},(_,i) => {
            const v = min+(max-min)*i/4;
            return `
                <line x1="65" x2="635"
                    y1="${y(v)}" y2="${y(v)}"
                    stroke="#e2e8f0"/>
                <text x="57" y="${y(v)+4}"
                    text-anchor="end" font-size="10"
                    fill="#64748b">${fmt(v,1)}</text>`;
        }).join("");

        const xticks = xlabels.map((v,i) =>
            xlabels.length > 12 &&
            i % 3 !== 0 &&
            i !== xlabels.length-1
                ? ""
                : `<text x="${x(i)}" y="245"
                    text-anchor="middle" font-size="10"
                    fill="#64748b">${esc(v)}</text>`
        ).join("");

        const lines = series.map(s => {

            const points = s.values.map((v,i) =>
                Number.isFinite(v)
                    ? `${x(i)},${y(v)}`
                    : ""
            ).filter(Boolean).join(" ");

            return `
                <polyline points="${points}"
                    fill="none" stroke="${s.color}"
                    stroke-width="2.6"
                    stroke-linejoin="round"/>
                ${s.values.map((v,i) =>
                    Number.isFinite(v)
                        ? `<circle cx="${x(i)}"
                            cy="${y(v)}" r="3"
                            fill="${s.color}">
                            <title>${esc(s.name)}:
                            ${esc(xlabels[i])},
                            ${fmt(v)} ${esc(unit)}</title>
                           </circle>`
                        : ""
                ).join("")}`;
        }).join("");

        return `
            <div class="vpp-panel vpp-chart">
                <h3>${esc(heading)}</h3>
                <svg viewBox="0 0 660 260"
                    role="img"
                    aria-label="${esc(heading)}">
                    <text x="65" y="18" font-size="11"
                        fill="#64748b">${esc(unit)}</text>
                    ${ticks}${xticks}${lines}
                </svg>
                <div class="vpp-legend">
                    ${series.map(s => `
                        <span>
                            <i style="background:${s.color}"></i>
                            ${esc(s.name)}
                        </span>
                    `).join("")}
                </div>
            </div>`;
    }

    function peakBars(summary) {

        const max = Math.max(
            1,
            ...modes.map(m => summary[m].peak_import_mw)
        );

        return `
            <div class="vpp-panel">
                <h3>Peak feeder demand</h3>
                ${modes.map(m => `
                    <div class="vpp-bar-label">
                        <span>${labels[m]}</span>
                        <strong>
                            ${fmt(summary[m].peak_import_mw)} MW
                        </strong>
                    </div>
                    <div class="vpp-bar-track">
                        <div class="vpp-bar-fill"
                            style="width:${
                                100*summary[m].peak_import_mw/max
                            }%;background:${colors[m]}">
                        </div>
                    </div>
                `).join("")}
            </div>`;
    }

    function comparisonTable(summary) {

        const metrics = [
            ["Peak import","peak_import_mw","MW"],
            ["Peak reduction","peak_reduction_pct","%"],
            ["Maximum ramp","maximum_ramp_mw_per_hour","MW/h"],
            ["Grid import","grid_import_mwh","MWh"],
            ["Grid export","grid_export_mwh","MWh"],
            ["Battery charge","battery_charge_mwh","MWh"],
            ["Battery discharge","battery_discharge_mwh","MWh"],
            ["Peak pack temperature","peak_pack_temp_c","°C"]
        ];

        return `
            <div class="vpp-panel">
                <h3>Engineering comparison</h3>
                <div class="vpp-table-wrap">
                    <table class="vpp-table">
                        <thead>
                            <tr>
                                <th>Metric</th>
                                ${modes.map(m =>
                                    `<th>${labels[m]}</th>`
                                ).join("")}
                            </tr>
                        </thead>
                        <tbody>
                            ${metrics.map(([label,key,unit]) => `
                                <tr>
                                    <td>${label} (${unit})</td>
                                    ${modes.map(m =>
                                        `<td>${
                                            fmt(summary[m][key])
                                        }</td>`
                                    ).join("")}
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            </div>`;
    }

    function mount(page) {

        unmount();

        let controller = null;
        let disposed = false;
        let result = null;
        let resultMode = null;

        let cancelStudies;
        cleanup = () => {
            cancelStudies?.();
            disposed = true;
            if (controller) controller.abort();
        };

        page.innerHTML = `
            <div class="gs-vpp">
                <div class="vpp-hero">
                    <div class="vpp-eyebrow">
                        GRID INTELLIGENCE & VPP
                    </div>
                    <h1>Distributed storage.<br>
                        Coordinated intelligence.</h1>
                    <p>
                        Simulate thousands of household batteries
                        as a coordinated virtual power plant using
                        historical weather, synthetic demand and
                        electro-thermal battery constraints.
                    </p>
                </div>

                <form class="vpp-panel" id="vpp-form">
                    <h2>Configure distribution feeder</h2>
                    <div class="vpp-config">

                        <label class="vpp-field">Climate anchor
                            <select name="city">
                                ${cities.map(c =>
                                    option(c,title(c))
                                ).join("")}
                            </select>
                        </label>

                        <label class="vpp-field">Selected date
                            <input name="day" type="date"
                                min="2023-01-01"
                                max="2025-12-31"
                                value="2025-06-17" required>
                        </label>

                        <label class="vpp-field">Households
                            <input name="households"
                                type="number" min="1"
                                max="1000000" value="30000"
                                required>
                        </label>

                        <label class="vpp-field">Solar households
                            <input name="solar_households"
                                type="number" min="0"
                                max="1000000" value="10000"
                                required>
                        </label>

                        <label class="vpp-field">Battery households
                            <input name="battery_households"
                                type="number" min="0"
                                max="1000000" value="10000"
                                required>
                        </label>

                        <label class="vpp-field">
                            Monthly demand / home (kWh)
                            <input name="monthly_kwh"
                                type="number" min="1"
                                max="5000" value="510"
                                required>
                        </label>

                        <label class="vpp-field">
                            Solar / installation (kWp)
                            <input name="pv_kwp"
                                type="number" min="0"
                                max="30" step=".1" value="3"
                                required>
                        </label>

                        <label class="vpp-field">
                            Storage / battery home (kWh)
                            <input name="batt_kwh"
                                type="number" min=".1"
                                max="100" step=".01"
                                value="5.12" required>
                        </label>

                        <label class="vpp-field">Battery chemistry
                            <select name="battery_key">
                                ${Object.entries(batteries)
                                    .map(([k,v]) =>
                                        option(k,v)
                                    ).join("")}
                            </select>
                        </label>

                        <label class="vpp-field">PV technology
                            <select name="panel_key">
                                ${option("mono_perc","Mono PERC")}
                                ${option(
                                    "topcon_bifacial",
                                    "TOPCon bifacial"
                                )}
                            </select>
                        </label>

                        <label class="vpp-field">
                            Backup reserve (%)
                            <input name="reserve_pct"
                                type="number" min="0"
                                max="100" value="20"
                                required>
                        </label>

                        <label class="vpp-field">
                            Initial annual SOC (%)
                            <input name="initial_soc_pct"
                                type="number" min="0"
                                max="100" value="50"
                                required>
                        </label>

                        <label class="vpp-field">
                            Independent dispatch start
                            <input name="independent_start"
                                type="number" min="0"
                                max="23" value="18" required>
                        </label>

                        <label class="vpp-field">
                            Coordinated dispatch start
                            <input name="coordinated_start"
                                type="number" min="0"
                                max="23" value="17" required>
                        </label>

                        <label class="vpp-field">
                            Dispatch end (exclusive)
                            <input name="dispatch_end"
                                type="number" min="1"
                                max="24" value="22" required>
                        </label>

                        <label class="vpp-field">
                            Cohorts per population group
                            <input name="cohorts"
                                type="number" min="1"
                                max="24" value="12" required>
                        </label>

                    </div>

                    <div class="vpp-toolbar">
                        <button type="submit"
                            class="vpp-btn primary"
                            id="vpp-day">
                            Simulate selected day
                        </button>

                        <button type="button"
                            class="vpp-btn"
                            id="vpp-year">
                            Simulate full year
                        </button>

                        <button type="button"
                            class="vpp-btn"
                            id="vpp-csv" disabled>
                            Export CSV
                        </button>

                        <span class="vpp-status"
                            id="vpp-status"
                            role="status">
                            Ready to simulate
                        </span>
                    </div>

                    <p class="vpp-note">
                        Battery households must be a subset
                        of solar households. Dispatch times
                        are in IST. Charging uses local
                        rooftop PV surplus.
                    </p>
                </form>

                <div id="vpp-studies"></div>
                <div id="vpp-results" hidden></div>

                <div class="vpp-panel vpp-note">
                    Research prototype. Uses representative
                    household cohorts, synthetic loads and
                    historical weather. Coordinated dispatch
                    assumes perfect historical demand forecasts
                    and permitted battery export. The separate Distribution Grid study adds synthetic
                    voltages and transformer losses. Islanding is excluded. Field and
                    hardware validation remain pending.
                </div>
            </div>`;

        const $ = id => page.querySelector("#"+id);

        const form = $("vpp-form");

        function payload() {

            const p = Object.fromEntries(
                new FormData(form)
            );

            [
                "households","solar_households",
                "battery_households","monthly_kwh",
                "pv_kwp","batt_kwh","reserve_pct",
                "initial_soc_pct","independent_start",
                "coordinated_start","dispatch_end",
                "cohorts"
            ].forEach(k => p[k] = Number(p[k]));

            p.year = Number(p.day.slice(0,4));
            p.seed = 42;
            p.include_hourly = false;

            if (
                p.battery_households > p.solar_households ||
                p.solar_households > p.households
            ) {
                throw new Error(
                    "Require batteries ≤ solar homes ≤ households."
                );
            }

            if (
                p.coordinated_start > p.independent_start ||
                p.independent_start >= p.dispatch_end
            ) {
                throw new Error("Invalid dispatch window.");
            }

            return p;
        }

        cancelStudies = window.GeoStudies.grid($("vpp-studies"), () => {
            if (!form.reportValidity()) throw Error("Check the fleet fields above");
            return payload();
        });
        form.addEventListener("input", () => {
            cancelStudies();
            if (!controller && !result) return;
            controller?.abort();
            controller = result = resultMode = null;
            $("vpp-results").hidden = true;
            $("vpp-csv").disabled = true;
            $("vpp-day").disabled = $("vpp-year").disabled = false;
            $("vpp-status").classList.remove("error");
            $("vpp-status").textContent = "Inputs changed. Run the simulation again.";
        });

        function seriesFromDay(key,scale=1,selected=modes) {

            return selected.map(m => ({
                name: labels[m],
                color: colors[m],
                values: result.hourly.map(r =>
                    Number.isFinite(r[m][key])
                        ? r[m][key]*scale
                        : null
                )
            }));
        }

        function render() {

            const c = result.configuration;
            const s = result.summary;

            const annual = resultMode === "day"
                ? result.annual_summary
                : s;

            const saving = s.baseline.peak_import_mw -
                s.coordinated.peak_import_mw;

            const ramp = s.baseline.maximum_ramp_mw_per_hour;

            const rampReduction = ramp > 0
                ? 100*(ramp-s.coordinated.maximum_ramp_mw_per_hour)/ramp
                : 0;

            let charts = "";

            if (resultMode === "day") {

                const hours = result.hourly.map(r =>
                    r.timestamp.slice(11,16)
                );

                charts += chart(
                    "Feeder demand comparison",
                    hours,
                    seriesFromDay("feeder_kw",.001),
                    "MW"
                );

                charts += chart(
                    "Battery discharge",
                    hours,
                    seriesFromDay(
                        "discharge_kw",.001,
                        ["independent","coordinated"]
                    ),
                    "MW"
                );

                if (c.battery_households > 0) {

                    charts += chart(
                        "Fleet state of charge",
                        hours,
                        seriesFromDay(
                            "soc_pct",1,
                            ["independent","coordinated"]
                        ),
                        "%",
                        [0,100]
                    );

                    charts += chart(
                        "Maximum cohort pack temperature",
                        hours,
                        seriesFromDay(
                            "peak_pack_temp_c",1,
                            ["independent","coordinated"]
                        ),
                        "°C"
                    );
                }

                charts += chart(
                    "Feeder demand and rooftop generation",
                    hours,
                    [
                        {
                            name:"Demand",
                            color:"#0f2740",
                            values:result.hourly.map(r =>
                                r.baseline.load_kw/1000
                            )
                        },
                        {
                            name:"Solar PV",
                            color:"#eab308",
                            values:result.hourly.map(r =>
                                r.baseline.pv_kw/1000
                            )
                        }
                    ],
                    "MW"
                );

                charts += chart(
                    "Battery charging",
                    hours,
                    seriesFromDay(
                        "charge_kw",.001,
                        ["independent","coordinated"]
                    ),
                    "MW"
                );

            } else {

                const months = [
                    "Jan","Feb","Mar","Apr","May","Jun",
                    "Jul","Aug","Sep","Oct","Nov","Dec"
                ];

                const monthlySeries = key =>
                    modes.map(m => ({
                        name:labels[m],
                        color:colors[m],
                        values:result.monthly.map(r =>
                            r[m][key]
                        )
                    }));

                charts += chart(
                    "Monthly peak demand",
                    months,
                    monthlySeries("peak_import_mw"),
                    "MW"
                );

                charts += chart(
                    "Monthly peak reduction",
                    months,
                    monthlySeries("peak_reduction_pct"),
                    "%"
                );

                charts += chart(
                    "Monthly grid imports",
                    months,
                    monthlySeries("grid_import_mwh"),
                    "MWh"
                );

                charts += chart(
                    "Monthly battery discharge",
                    months,
                    monthlySeries("battery_discharge_mwh"),
                    "MWh"
                );
            }

            $("vpp-results").innerHTML = `
                <div class="vpp-panel">
                    <div class="vpp-eyebrow"
                        style="color:#b7791f">
                        SIMULATION RESULTS
                    </div>
                    <h2>
                        ${esc(title(c.city))} · ${
                            esc(result.date || result.metadata.year)
                        }
                    </h2>
                    <p class="vpp-note">
                        ${esc(batteries[c.battery_key])} ·
                        ${fmt(c.batt_kwh)} kWh per battery ·
                        ${fmt(
                            100*c.battery_households/c.households,
                            1
                        )}% battery adoption
                    </p>
                </div>

                <div class="vpp-kpis">
                    ${kpi(
                        "Households",
                        fmt(c.households,0)
                    )}
                    ${kpi(
                        "Participating batteries",
                        fmt(c.battery_households,0)
                    )}
                    ${kpi(
                        "Installed fleet capacity",
                        fmt(result.installed_storage_mwh)+" MWh"
                    )}
                    ${kpi(
                        "Peak demand avoided",
                        fmt(saving)+" MW",
                        "Relative to solar-only"
                    )}
                    ${kpi(
                        "Coordinated peak demand",
                        fmt(s.coordinated.peak_import_mw)+" MW"
                    )}
                    ${kpi(
                        "Peak reduction",
                        fmt(s.coordinated.peak_reduction_pct)+"%"
                    )}
                    ${kpi(
                        "Maximum ramp reduction",
                        fmt(rampReduction)+"%"
                    )}
                    ${kpi(
                        "Battery energy delivered",
                        fmt(s.coordinated.battery_discharge_mwh)+" MWh"
                    )}
                </div>

                ${peakBars(s)}

                <div class="vpp-charts">
                    ${charts}
                </div>

                ${comparisonTable(s)}

                <div class="vpp-panel">
                    <h2>Dispatch compensation laboratory</h2>

                    <p class="vpp-note">
                        Uses full-year coordinated discharge,
                        including when a daily simulation is
                        selected. Assumes all discharged energy
                        is eligible for hypothetical compensation.
                    </p>

                    <label class="vpp-field">
                        Compensation rate:
                        <strong id="vpp-rate-label">₹0.00/kWh</strong>
                        <input class="vpp-range"
                            id="vpp-rate"
                            type="range" min="0" max="5"
                            step=".1" value="0">
                    </label>

                    <div class="vpp-kpis"
                        id="vpp-compensation"></div>

                    <p class="vpp-note">
                        Gross hypothetical revenue only.
                        Not a current DISCOM tariff, guaranteed
                        payment, or net financial return.
                        Battery degradation, aggregator fees
                        and eligibility restrictions are excluded.
                    </p>
                </div>`;

            const rate = $("vpp-rate");

            function updateCompensation() {

                const r = Number(rate.value);

                const energy =
                    annual.coordinated.battery_discharge_mwh
                    * 1000;

                const revenue = energy*r;

                $("vpp-rate-label").textContent =
                    "₹"+fmt(r)+"/kWh";

                $("vpp-compensation").innerHTML =
                    kpi(
                        "Eligible energy assumed",
                        fmt(energy/1000)+" MWh"
                    ) +
                    kpi(
                        "Annual gross compensation",
                        "₹"+fmt(revenue/10000000)+" Cr"
                    ) +
                    kpi(
                        "Average per battery / year",
                        c.battery_households > 0
                            ? "₹"+fmt(
                                revenue/c.battery_households,0
                            )
                            : "N/A"
                    ) +
                    kpi(
                        "Compensation rate",
                        "₹"+fmt(r)+"/kWh"
                    );
            }

            rate.addEventListener(
                "input",updateCompensation
            );

            updateCompensation();

            $("vpp-results").hidden = false;
        }

        async function simulate(mode) {

            if (!form.reportValidity()) return;

            if (controller) controller.abort();

            const request = new AbortController();

            controller = request;

            const status = $("vpp-status");

            let timeout;

            try {

                const body = payload();

                if (mode === "year") delete body.day;

                result = null;
                resultMode = null;

                $("vpp-results").hidden = true;
                $("vpp-day").disabled = true;
                $("vpp-year").disabled = true;
                $("vpp-csv").disabled = true;

                status.classList.remove("error");
                status.textContent =
                    "Running annual electro-thermal fleet simulation…";

                timeout = setTimeout(
                    () => request.abort(),
                    330000
                );

                const response = await Cloud471.request(
                    API + (
                        mode === "day"
                            ? "/vpp/day"
                            : "/vpp/simulate"
                    ),
                    {
                        method:"POST",
                        headers:{
                            "Content-Type":"application/json"
                        },
                        body:JSON.stringify(body),
                        signal:request.signal
                    }
                );

                if (response.status === 503 || response.status === 429) {
                    const delay = Number(response.headers.get("Retry-After")) || 5;
                    throw new Error("Simulation busy. Retry in " + delay + " seconds using the same button.");
                }
                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        typeof data.detail === "string"
                            ? data.detail
                            : JSON.stringify(
                                data.detail || data
                            )
                    );
                }

                if (
                    disposed ||
                    controller !== request
                ) return;

                if (
                    !data.summary ||
                    !modes.every(m => data.summary[m])
                ) {
                    throw new Error(
                        "Incomplete simulation summary."
                    );
                }

                if (
                    mode === "day" &&
                    data.hourly?.length !== 24
                ) {
                    throw new Error(
                        "Expected 24 hourly records."
                    );
                }

                if (
                    mode === "year" &&
                    data.monthly?.length !== 12
                ) {
                    throw new Error(
                        "Expected 12 monthly records."
                    );
                }

                result = data;
                resultMode = mode;

                render();

                $("vpp-csv").disabled = false;

                status.textContent =
                    "Simulation complete · "+resultSource(response);

            } catch (error) {

                if (
                    disposed ||
                    controller !== request
                ) return;

                status.classList.add("error");

                status.textContent =
                    error.name === "AbortError"
                        ? "Simulation timed out. Try again."
                        : error.message;

            } finally {

                clearTimeout(timeout);

                if (
                    !disposed &&
                    controller === request
                ) {
                    $("vpp-day").disabled = false;
                    $("vpp-year").disabled = false;
                }
            }
        }

        function exportCSV() {

            if (!result) return;

            const source = resultMode === "day"
                ? result.hourly
                : result.monthly;

            const rows = source.map(row => {

                const out = {
                    period:row.timestamp || row.month
                };

                modes.forEach(m => {
                    Object.entries(row[m]).forEach(
                        ([key,value]) => {
                            out[m+"_"+key] = value;
                        }
                    );
                });

                return out;
            });

            const keys = Object.keys(rows[0]);

            const quote = value =>
                '"'+String(value ?? "")
                    .replace(/"/g,'""')+'"';

            const csv = [
                keys.map(quote).join(","),
                ...rows.map(r =>
                    keys.map(k => quote(r[k])).join(",")
                )
            ].join("\n");

            const url = URL.createObjectURL(
                new Blob(
                    [csv],
                    {type:"text/csv;charset=utf-8"}
                )
            );

            const a = document.createElement("a");

            a.href = url;

            a.download =
                "geosmart-vpp-"+
                result.configuration.city+"-"+
                (result.date || result.metadata.year)+
                ".csv";

            a.click();

            setTimeout(
                () => URL.revokeObjectURL(url),
                1000
            );
        }

        form.addEventListener("submit",event => {
            event.preventDefault();
            simulate("day");
        });

        $("vpp-year").addEventListener(
            "click",() => simulate("year")
        );

        $("vpp-csv").addEventListener(
            "click",exportCSV
        );
    }

    window.GeoSmartVPP = {mount,unmount};

})();
