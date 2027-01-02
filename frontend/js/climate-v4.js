(() => {
    "use strict";

    const source = new URL(
        "../assets/climate-v4.json",
        document.currentScript.src
    );

    let datasetPromise;
    let selectedCity = "jaipur";
    let metric = "temperature";

    const months = [
        "Jan","Feb","Mar","Apr","May","Jun",
        "Jul","Aug","Sep","Oct","Nov","Dec"
    ];

    const esc = value => String(value ?? "")
        .replace(/[&<>"']/g, c => ({
            "&":"&amp;", "<":"&lt;", ">":"&gt;",
            '"':"&quot;", "'":"&#39;"
        }[c]));

    const fmt = n => Number(n).toLocaleString("en-IN");

    function loadData() {
        if (!datasetPromise) {
            datasetPromise = fetch(source)
                .then(r => {
                    if (!r.ok) throw new Error(`HTTP ${r.status}`);
                    return r.json();
                })
                .catch(e => {
                    datasetPromise = null;
                    throw e;
                });
        }
        return datasetPromise;
    }

    function kpi(label, value, note) {
        return `<div class="gs-card">
            <div class="gs-kpi-label">${esc(label)}</div>
            <div class="gs-kpi-value">${esc(value)}</div>
            <div class="gs-kpi-note">${esc(note)}</div>
        </div>`;
    }

    function chart(rows, mode) {
        const definitions = {
            temperature: {
                unit: "°C",
                series: [
                    ["max_temp_c", "#dc2626", "Maximum"],
                    ["mean_temp_c", "#d97706", "Mean"],
                    ["min_temp_c", "#2563eb", "Minimum"]
                ]
            },
            solar: {
                unit: "kWh/m²/day",
                series: [["ghi_daily", "#d97706", "Daily GHI"]]
            },
            wind: {
                unit: "m/s",
                series: [["wind_ms", "#0d9488", "Mean wind"]]
            },
            exposure: {
                unit: "Hours",
                series: [
                    ["hot_hours", "#dc2626", "≥40°C"],
                    ["freezing_hours", "#2563eb", "<0°C"]
                ]
            }
        };

        const d = definitions[mode];
        const values = rows.flatMap(
            r => d.series.map(s => Number(r[s[0]]))
        );

        const min = Math.min(0, ...values);
        const max = Math.max(1, ...values);
        const x = i => 58 + i * 59;
        const y = v => 230 - (v-min)/(max-min)*190;

        let svg = `<svg viewBox="0 0 780 270"
            role="img" aria-label="${esc(mode)} monthly chart">`;

        for (let i=0; i<=5; i++) {
            const v = min + (max-min)*i/5;
            svg += `<line x1="58" y1="${y(v)}"
                x2="720" y2="${y(v)}" stroke="#dce6f0"/>
                <text x="48" y="${y(v)+4}"
                text-anchor="end" font-size="11"
                fill="#64748b">${v.toFixed(1)}</text>`;
        }

        months.forEach((m,i) => {
            svg += `<text x="${x(i)}" y="253"
                text-anchor="middle" font-size="12"
                fill="#64748b">${m}</text>`;
        });

        d.series.forEach(([key,color,label]) => {
            const points = rows.map(
                (r,i) => `${x(i)},${y(r[key])}`
            ).join(" ");

            svg += `<polyline points="${points}"
                fill="none" stroke="${color}"
                stroke-width="3" stroke-linejoin="round"/>`;

            rows.forEach((r,i) => {
                svg += `<circle cx="${x(i)}"
                    cy="${y(r[key])}" r="4.5"
                    fill="${color}">
                    <title>${months[i]}: ${esc(label)}
                    ${r[key]} ${esc(d.unit)}</title>
                </circle>`;
            });
        });

        svg += "</svg>";

        return `<div class="gs-climate-legend">
            ${d.series.map(s => `<span>
                <i style="background:${s[1]}"></i>
                ${esc(s[2])}
            </span>`).join("")}
            <span>${esc(d.unit)}</span>
        </div>${svg}`;
    }

    function configTable(obj) {
        if (!obj || typeof obj !== "object") {
            return "<p>Configuration unavailable.</p>";
        }

        return `<div class="gs-climate-table"><table>
            <tbody>${Object.entries(obj).map(([k,v]) => `
                <tr>
                    <td>${esc(k.replaceAll("_"," "))}</td>
                    <td>${esc(typeof v === "object"
                        ? JSON.stringify(v) : v)}</td>
                </tr>
            `).join("")}</tbody>
        </table></div>`;
    }

    function render(page, data) {
        const c = data.cities[selectedCity];
        const cfg = c.config;

        const zone = Array.isArray(data.zones)
            ? data.zones.find(z =>
                z.id === cfg.climate_zone ||
                z.key === cfg.climate_zone ||
                z.zone_id === cfg.climate_zone ||
                z.climate_zone === cfg.climate_zone)
            : data.zones[cfg.climate_zone];

        page.innerHTML = `
            <div class="gs-climate-heading">
                <div class="gs-eyebrow">GEOGRAPHIC INTELLIGENCE</div>
                <h1>Climate Intelligence</h1>
                <p>Explore historical weather and regional
                engineering conditions across India.</p>
            </div>

            <div class="gs-card">
                <div class="gs-climate-toolbar">
                    <div>
                        <label for="gs-climate-city">Climate anchor</label>
                        <select id="gs-climate-city">
                            ${Object.entries(data.cities).map(([k,v]) =>
                                `<option value="${esc(k)}"
                                ${k===selectedCity?"selected":""}>
                                ${esc(v.config.name)}
                                </option>`).join("")}
                        </select>
                    </div>
                    <button class="gs-primary" id="gs-climate-plan">
                        Configure this site →
                    </button>
                </div>
                <h2>${esc(cfg.name)} · ${esc(cfg.state)}</h2>
                <p>${esc(cfg.region_label || cfg.climate_zone)}
                    · ${esc(cfg.discom)}</p>
                <p>Open-Meteo archive · 2023–2025 ·
                    ${fmt(c.hours)} hourly records</p>
            </div>

            <div class="gs-kpi-grid">
                ${kpi("Maximum temperature", c.max_temp_c+"°C",
                    "Historical hourly maximum")}
                ${kpi("Minimum temperature", c.min_temp_c+"°C",
                    "Historical hourly minimum")}
                ${kpi("Daily solar irradiation", c.ghi_daily+"",
                    "kWh/m²/day · GHI, not PV yield")}
                ${kpi("Mean wind speed", c.wind_ms+" m/s",
                    "Historical hourly mean")}
            </div>

            <div class="gs-card">
                <h2>Monthly climate profile</h2>
                <div class="gs-climate-tabs">
                    ${[
                        ["temperature","Temperature"],
                        ["solar","Solar irradiation"],
                        ["wind","Wind speed"],
                        ["exposure","Thermal exposure"]
                    ].map(([k,v]) => `
                        <button type="button"
                            data-climate-metric="${k}"
                            class="${metric===k?"active":""}">
                            ${v}
                        </button>`).join("")}
                </div>
                <div class="gs-climate-chart">
                    ${chart(c.monthly, metric)}
                </div>
                <p class="gs-kpi-note">
                    Monthly statistics aggregate all three weather
                    years. Exposure hours are three-year totals.
                </p>
            </div>

            <div class="gs-section-heading">
                Battery environmental exposure
            </div>
            <div class="gs-kpi-grid">
                ${kpi("Heat exposure ≥40°C",
                    fmt(c.hours_above_40)+" h", "Three-year total")}
                ${kpi("Extreme heat ≥45°C",
                    fmt(c.hours_above_45)+" h", "Three-year total")}
                ${kpi("Sub-zero exposure",
                    fmt(c.hours_below_zero)+" h", "Three-year total")}
            </div>

            <div class="gs-climate-two">
                <div class="gs-card">
                    <h2>Regional engineering configuration</h2>
                    ${configTable(zone || cfg)}
                </div>
                <div class="gs-card">
                    <h2>Site assumptions</h2>
                    <p>Seasonal grid outages (hours/year)</p>
                    ${configTable(cfg.outage_hours_per_yr)}
                    <p>Seasonal PV soiling factors</p>
                    ${configTable(cfg.soiling_by_season)}
                    <p class="gs-kpi-note">
                        Configured assumptions, not measured outages.
                    </p>
                </div>
            </div>

            <div class="gs-card">
                <h2>Battery hardware catalogue</h2>
                <p>Model parameters for available battery designs.
                    Suitability must be evaluated by the physics twin.</p>
                ${Object.entries(data.batteries).map(([k,b]) => `
                    <details>
                        <summary>${esc(b.label || k)}</summary>
                        ${configTable(b)}
                    </details>`).join("")}
            </div>

            <div class="gs-card">
                <h2>Compare all 11 climate anchors</h2>
                <div class="gs-climate-table">
                    <table>
                        <thead><tr>
                            <th>City</th><th>Min °C</th>
                            <th>Max °C</th><th>Daily GHI</th>
                            <th>Heat ≥40°C (h)</th>
                            <th>Cold &lt;0°C (h)</th>
                        </tr></thead>
                        <tbody>
                        ${Object.entries(data.cities).map(([k,v])=>`
                            <tr>
                                <td><button class="gs-climate-link"
                                    data-climate-city="${esc(k)}">
                                    ${esc(v.config.name)}
                                </button></td>
                                <td>${v.min_temp_c}</td>
                                <td>${v.max_temp_c}</td>
                                <td>${v.ghi_daily}</td>
                                <td>${fmt(v.hours_above_40)}</td>
                                <td>${fmt(v.hours_below_zero)}</td>
                            </tr>`).join("")}
                        </tbody>
                    </table>
                </div>
            </div>

            <div class="gs-disclaimer">
                The archive provides historical gridded data, not live
                weather or on-site sensor measurements. Climate
                anchors approximate regional conditions.
                Ambient exposure does not directly determine
                battery cell temperature or certified battery life.
            </div>`;

        page.querySelector("#gs-climate-city")
            .addEventListener("change", e => {
                selectedCity = e.target.value;
                history.replaceState(null,"","#climate/"+selectedCity);
                render(page,data);
            });

        page.querySelectorAll("[data-climate-metric]")
            .forEach(b => b.addEventListener("click", () => {
                metric = b.dataset.climateMetric;
                render(page,data);
            }));

        page.querySelectorAll("[data-climate-city]")
            .forEach(b => b.addEventListener("click", () => {
                selectedCity = b.dataset.climateCity;
                history.replaceState(null,"","#climate/"+selectedCity);
                render(page,data);
                window.scrollTo(0,0);
            }));

        page.querySelector("#gs-climate-plan")
            .addEventListener("click", () => {
                window.GeoSmartV4.navigate("planner");
                if (typeof window.selectCity === "function") {
                    window.selectCity(selectedCity);
                }
            });
    }

    window.GeoSmartClimate = {
        async mount(page) {
            const token = Symbol();
            page._climateToken = token;
            page.innerHTML = `<div class="gs-card" role="status">
                Loading historical climate data…
            </div>`;

            try {
                const data = await loadData();
                if(page._climateToken!==token)return;
                const city=location.hash.split("/")[1];
                if(Object.hasOwn(data.cities,city))selectedCity=city;
                render(page,data);
            } catch (e) {
                if (page._climateToken !== token) return;
                page.innerHTML = `<div class="gs-card" role="alert">
                    <h2>Climate data unavailable</h2>
                    <p>${esc(e.message)}</p>
                    <button class="gs-primary"
                        id="gs-climate-retry">Retry</button>
                </div>`;
                page.querySelector("#gs-climate-retry")
                    .onclick = () => this.mount(page);
            }
        }
    };
})();
