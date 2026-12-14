(() => {
    "use strict";

    const API = location.hostname.endsWith("github.io")
        ? "https://geo-smart-bess.onrender.com"
        : "";

    const cities = [
        "jaipur","delhi","patna","bhopal","mumbai","pune",
        "chennai","kochi","guwahati","dehradun","leh"
    ];

    const batteries = {
        lfp_tropic_max: "LFP Tropic-Max",
        climate_flex_ip65: "Climate-Flex IP65",
        climate_flex_naion: "Climate-Flex Na-ion",
        nmc_generic: "Generic NMC"
    };

    const profiles = {
        home_a: "Residential A",
        home_b: "Residential B",
        ci_cold_storage: "Cold storage",
        ci_1shift: "Industrial - one shift",
        ci_2shift: "Industrial - two shifts",
        ci_continuous: "Continuous industry",
        ci_bpcl_ev_hub: "BPCL EV energy hub",
        ci_commercial_it: "Commercial / IT"
    };

    const esc = value => String(value ?? "")
        .replace(/[&<>"']/g, c => ({
            "&":"&amp;","<":"&lt;",">":"&gt;",
            '"':"&quot;","'":"&#39;"
        })[c]);

    const fmt = (value, digits = 2) =>
        Number.isFinite(value) ? value.toFixed(digits) : "—";

    const titleCase = s => s.charAt(0).toUpperCase() + s.slice(1);

    const options = (items, selected) =>
        Object.entries(items).map(([k,v]) =>
            `<option value="${esc(k)}" ${k===selected?"selected":""}>${esc(v)}</option>`
        ).join("");

    const kpi = (label,value) =>
        `<div class="tw-kpi"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`;

    let currentCleanup = null;

    function unmount() {
        if (currentCleanup) currentCleanup();
        currentCleanup = null;
    }

    function mount(page) {
        unmount();

        let data = null;
        let hour = 0;
        let timer = null;
        let controller = null;
        let disposed = false;

        page.innerHTML = `
        <div class="gs-twin">
            <div class="tw-hero">
                <div class="tw-eyebrow">PHYSICS-BASED SIMULATION LAB</div>
                <h2>Electro-Thermal Digital Twin</h2>
                <p>Explore how climate, battery chemistry and electricity demand shape hourly energy dispatch.</p>
            </div>

            <form class="tw-panel" id="tw-form">
                <h3>Configure simulation</h3>
                <div class="tw-config">
                    <label class="tw-field">Climate region
                        <select name="city">
                            ${options(Object.fromEntries(cities.map(c=>[c,titleCase(c)])),"jaipur")}
                        </select>
                    </label>
                    <label class="tw-field">Historical date
                        <input name="day" type="date" min="2023-01-01" max="2025-12-31" value="2025-06-17" required>
                    </label>
                    <label class="tw-field">Site profile
                        <select name="archetype">${options(profiles,"home_a")}</select>
                    </label>
                    <label class="tw-field">Battery chemistry
                        <select name="battery_key">${options(batteries,"lfp_tropic_max")}</select>
                    </label>
                    <label class="tw-field">Solar capacity (kWp)
                        <input name="pv_kwp" type="number" min="0" max="5000" step="0.01" value="3" required>
                    </label>
                    <label class="tw-field">Battery capacity (kWh)
                        <input name="batt_kwh" type="number" min="0" max="20000" step="0.01" value="5.12" required>
                    </label>
                    <label class="tw-field">Monthly demand (kWh)
                        <input name="monthly_kwh" type="number" min="51" max="300000" value="510" required>
                    </label>
                    <label class="tw-field">Contract demand (kVA)
                        <input name="contract_kva" type="number" min="1.1" max="1000" step="0.1" value="5" required>
                    </label>
                    <label class="tw-field">Critical load (%)
                        <input name="critical_load_pct" type="number" min="15" max="100" value="80" required>
                    </label>
                    <label class="tw-field">Dispatch start (IST hour)
                        <input name="dispatch_start_hr" type="number" min="15" max="19" value="18" required>
                    </label>
                    <label class="tw-field">Solar panel
                        <select name="panel_key">
                            <option value="mono_perc">Mono PERC</option>
                            <option value="topcon_bifacial">TOPCon bifacial</option>
                        </select>
                    </label>
                    <label class="tw-field">Policy regime
                        <select name="policy_regime" id="tw-policy">
                            <option value="net_billing">Net billing</option>
                            <option value="net_metering">Net metering</option>
                            <option value="tod_only">Time of day</option>
                        </select>
                    </label>
                </div>
                <div class="tw-toolbar">
                    <button class="tw-btn gold" type="submit" id="tw-run">Run simulation</button>
                    <button class="tw-btn" type="button" id="tw-csv" disabled>Export CSV</button>
                    <span class="tw-status" id="tw-status" role="status" aria-live="polite">Ready to simulate</span>
                </div>
            </form>

            <div id="tw-results" hidden>
                <div class="tw-note" id="tw-context"></div>
                <div class="tw-kpis" id="tw-kpis"></div>

                <div class="tw-dark" style="margin-top:16px">
                    <h3>Hourly energy flow</h3>
                    <div class="tw-flow" id="tw-flow"></div>
                    <div class="tw-toolbar">
                        <div class="tw-clock" id="tw-clock">00:00 IST</div>
                        <button class="tw-btn gold" id="tw-play">Play</button>
                        <button class="tw-btn" id="tw-prev">Previous</button>
                        <button class="tw-btn" id="tw-next">Next</button>
                        <button class="tw-btn" id="tw-reset">Reset</button>
                        <select id="tw-speed" aria-label="Playback speed">
                            <option value="1500">0.5x</option>
                            <option value="750" selected>1x</option>
                            <option value="375">2x</option>
                            <option value="187">4x</option>
                        </select>
                    </div>
                    <input class="tw-range" id="tw-hour" aria-label="Simulation hour" type="range" min="0" max="23" value="0">
                    <div class="tw-flags" id="tw-flags"></div>
                    <p class="tw-note" style="color:#94a3b8">
                        Hourly average power; SOC and pack temperature are end-of-step states.
                        Arrows represent net bus-level energy exchange.
                    </p>
                </div>

                <div class="tw-charts" style="margin-top:16px">
                    <div class="tw-panel tw-chart" id="tw-soc-chart"></div>
                    <div class="tw-panel tw-chart" id="tw-temp-chart"></div>
                    <div class="tw-panel tw-chart" id="tw-power-chart"></div>
                    <div class="tw-panel tw-chart" id="tw-grid-chart"></div>
                </div>

                <div class="tw-panel" style="margin-top:16px">
                    <h3>Daily energy balance</h3>
                    <div class="tw-summary" id="tw-summary"></div>
                </div>
            </div>

            <div class="tw-note">
                Historical weather archive, synthetic load profiles and seeded outage simulation.
                Model predictions are not measured hardware performance.
                Hardware bench validation remains pending.
            </div>
        </div>`;

        const $ = id => page.querySelector("#"+id);
        const form = $("tw-form");

        function stop() {
            clearInterval(timer);
            timer = null;
            if ($("tw-play")) $("tw-play").textContent = "Play";
        }

        currentCleanup = () => {
            disposed = true;
            stop();
            if (controller) controller.abort();
        };

        function updatePolicy() {
            const industrial = form.elements.archetype.value.startsWith("ci_");
            $("tw-policy").innerHTML = industrial
                ? '<option value="ci_tod_kva">Industrial ToD / kVA</option>'
                : options({
                    net_billing:"Net billing",
                    net_metering:"Net metering",
                    tod_only:"Time of day"
                },"net_billing");
        }

        form.elements.archetype.addEventListener("change",updatePolicy);

        function payload() {
            const f = Object.fromEntries(new FormData(form));
            const result = {...f};
            result.year = Number(f.day.slice(0,4));
            result.sector = f.archetype.startsWith("ci_") ? "industry" : "residential";
            [
                "pv_kwp","batt_kwh","monthly_kwh","contract_kva",
                "critical_load_pct","dispatch_start_hr"
            ].forEach(k => result[k] = Number(f[k]));
            result.seed = 42;
            result.subsidy_pct = 0;
            result.include_dispatch_pay = false;
            result.include_backup_credit = false;
            return result;
        }

        async function simulate(event) {
            event.preventDefault();
            stop();
            if (controller) controller.abort();
            const request = new AbortController();
            controller = request;
            const timeout = setTimeout(()=>request.abort(),180000);
            data = null;
            $("tw-results").hidden = true;
            $("tw-csv").disabled = true;
            $("tw-run").disabled = true;
            $("tw-status").classList.remove("tw-error");
            $("tw-status").textContent = "Running physics engine. Backend may need to wake up...";

            try {
                const response = await fetch(API+"/simulate/day",{
                    method:"POST",
                    headers:{"Content-Type":"application/json"},
                    body:JSON.stringify(payload()),
                    signal:request.signal
                });
                const result = await response.json();

                if (!response.ok) {
                    throw new Error(typeof result.detail === "string"
                        ? result.detail : JSON.stringify(result.detail || result));
                }

                if (!Array.isArray(result.hourly) || result.hourly.length !== 24) {
                    throw new Error("Incomplete hourly simulation response.");
                }

                const fields = [
                    "soc_pct","pack_temp_c","ambient_c","pv_kw","load_kw",
                    "charge_kw","discharge_kw","grid_import_kw","grid_export_kw",
                    "dg_kw","unserved_kw","shed_noncritical_kw","curtailed_pv_kw",
                    "thermal_derate","thermal_guard_scale"
                ];

                if (result.hourly.some(row =>
                    fields.some(key=>!Number.isFinite(row[key])))) {
                    throw new Error("Invalid numeric telemetry received.");
                }

                if (disposed || controller !== request) return;

                data = result;
                hour = 0;
                $("tw-results").hidden = false;
                $("tw-csv").disabled = false;
                $("tw-status").textContent = "Simulation complete — 24 hourly steps.";
                render();

            } catch(error) {
                if (disposed || controller !== request) return;
                $("tw-status").classList.add("tw-error");
                $("tw-status").textContent = error.name === "AbortError"
                    ? "Request timed out. Please retry."
                    : "Simulation failed: "+error.message;
            } finally {
                clearTimeout(timeout);
                if (!disposed && controller === request) {
                    $("tw-run").disabled = false;
                }
            }
        }

        function wire(path,power,color,reverse=false) {
            return `<path d="${path}" class="tw-wire ${power>0.001?"active":""} ${reverse?"reverse":""}"
                style="stroke:${power>0.001?color:"#334155"}"/>`;
        }

        function node(x,y,w,h,label,value,color) {
            return `<g>
                <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="12" fill="#152b43" stroke="${color}"/>
                <text x="${x+w/2}" y="${y+24}" fill="#cbd5e1" font-size="12" text-anchor="middle">${esc(label)}</text>
                <text x="${x+w/2}" y="${y+49}" fill="${color}" font-size="19" font-weight="700" text-anchor="middle">${esc(value)}</text>
            </g>`;
        }

        function flow(r) {
            const batteryPower = r.charge_kw-r.discharge_kw;
            const gridPower = r.grid_import_kw-r.grid_export_kw;
            const served = Math.max(0,r.load_kw-r.unserved_kw-r.shed_noncritical_kw);

            return `<svg viewBox="0 0 700 350" role="img" aria-label="Hourly power exchange">
                ${wire("M160 65 H350 V145",r.pv_kw,"#fbbf24")}
                ${wire("M350 145 V65 H540",served,"#60a5fa")}
                ${wire("M350 175 V280",Math.abs(batteryPower),"#4ade80",batteryPower<0)}
                ${wire("M160 280 H230 V160 H320",Math.abs(gridPower),"#38bdf8",gridPower<0)}
                ${wire("M540 280 H470 V160 H380",r.dg_kw,"#fb923c")}
                <rect x="320" y="135" width="60" height="50" rx="10" fill="#334155"/>
                <text x="350" y="155" fill="white" font-size="11" text-anchor="middle">AC/DC</text>
                <text x="350" y="170" fill="white" font-size="11" text-anchor="middle">BUS</text>
                ${node(20,30,140,70,"SOLAR PV",fmt(r.pv_kw)+" kW","#fbbf24")}
                ${node(540,30,140,70,"SERVED LOAD",fmt(served)+" kW","#60a5fa")}
                ${node(20,245,140,70,gridPower>=0?"GRID IMPORT":"GRID EXPORT",fmt(Math.abs(gridPower))+" kW","#38bdf8")}
                ${node(280,245,140,85,"BATTERY SOC",fmt(r.soc_pct,1)+"%","#4ade80")}
                ${node(540,245,140,70,"DIESEL",fmt(r.dg_kw)+" kW","#fb923c")}
                <rect x="300" y="307" width="100" height="8" rx="4" fill="#334155"/>
                <rect x="300" y="307" width="${Math.max(0,Math.min(100,r.soc_pct))}" height="8" rx="4" fill="#4ade80"/>
                <text x="365" y="222" fill="#4ade80" font-size="13">
                    ${batteryPower>0.001?"Charge":batteryPower<-.001?"Discharge":"Idle"} ${fmt(Math.abs(batteryPower))} kW
                </text>
            </svg>`;
        }

        function chart(id,title,series,unit,fixedBounds=null) {
            const rows = data.hourly;
            const values = series.flatMap(s=>rows.map(r=>r[s.key]));
            const min = fixedBounds ? fixedBounds[0] : Math.min(0,...values);
            const max = fixedBounds ? fixedBounds[1] : Math.max(min+1,...values)*1.08;
            const x = i => 45+i*350/23;
            const y = v => 160-(v-min)/(max-min)*130;

            let svg = `<svg viewBox="0 0 410 190" role="img" aria-label="${esc(title)}">`;

            for(let i=0;i<=4;i++) {
                const value=min+(max-min)*i/4;
                svg+=`<line x1="45" x2="395" y1="${y(value)}" y2="${y(value)}" stroke="#e2e8f0"/>
                <text x="39" y="${y(value)+4}" font-size="10" text-anchor="end" fill="#64748b">${fmt(value,1)}</text>`;
            }

            for(const h of [0,6,12,18,23]) {
                svg+=`<text x="${x(h)}" y="179" font-size="10" text-anchor="middle" fill="#64748b">${String(h).padStart(2,"0")}:00</text>`;
            }

            series.forEach(s=>{
                const points=rows.map((r,i)=>`${x(i)},${y(r[s.key])}`).join(" ");
                svg+=`<polyline points="${points}" fill="none" stroke="${s.color}" stroke-width="2.5"/>
                <circle cx="${x(hour)}" cy="${y(rows[hour][s.key])}" r="4" fill="${s.color}"/>`;
            });

            svg+=`<line x1="${x(hour)}" x2="${x(hour)}" y1="30" y2="160" stroke="#f5a623" stroke-dasharray="4 4"/></svg>`;

            $(id).innerHTML=`<h3>${esc(title)} (${esc(unit)})</h3>${svg}
                <div class="tw-legend">${series.map(s=>
                    `<span style="color:${s.color}">● ${esc(s.label)}</span>`
                ).join("")}</div>`;
        }

        function render() {
            if (!data || disposed) return;
            const r=data.hourly[hour];
            const s=data.summary;
            const c=data.configuration;

            $("tw-context").textContent =
                `${titleCase(c.city)} | ${data.date} | ${batteries[c.battery_key]} | ${c.pv_kwp} kWp PV | ${c.batt_kwh} kWh battery`;

            $("tw-kpis").innerHTML=[
                kpi("Battery SOC",fmt(r.soc_pct,1)+"%"),
                kpi("Pack temperature",fmt(r.pack_temp_c,1)+" °C"),
                kpi("Solar generation",fmt(r.pv_kw)+" kW"),
                kpi("Site demand",fmt(r.load_kw)+" kW")
            ].join("");

            $("tw-clock").textContent=String(hour).padStart(2,"0")+":00 IST";
            $("tw-hour").value=hour;
            $("tw-flow").innerHTML=flow(r);
            $("tw-prev").disabled=hour===0;
            $("tw-next").disabled=hour===23;

            const flags=[
                [r.outage?"Grid outage":"Grid available",r.outage?"alert":"good"],
                [r.charge_kw>0.001?"Charging":r.discharge_kw>0.001?"Discharging":"Standby",""],
                [r.thermal_derate<0.999?"Thermal derating":"No thermal derating",r.thermal_derate<0.999?"alert":"good"],
                [r.thermal_guard_scale<0.999?"Thermal guard active":"Thermal guard inactive",r.thermal_guard_scale<0.999?"alert":""],
                [r.cold_charge_lockout?"Cold charging lockout":"No cold lockout",r.cold_charge_lockout?"alert":""]
            ];

            $("tw-flags").innerHTML=flags.map(([label,cls])=>
                `<span class="tw-flag ${cls}">${label}</span>`).join("");

            chart("tw-soc-chart","Battery state of charge",[
                {key:"soc_pct",label:"SOC",color:"#16a34a"}
            ],"%",[0,100]);

            chart("tw-temp-chart","Thermal response",[
                {key:"pack_temp_c",label:"Battery pack",color:"#dc2626"},
                {key:"ambient_c",label:"Ambient",color:"#2563eb"}
            ],"°C");

            chart("tw-power-chart","Generation and demand",[
                {key:"pv_kw",label:"Solar",color:"#d97706"},
                {key:"load_kw",label:"Demand",color:"#2563eb"},
                {key:"charge_kw",label:"Charge",color:"#16a34a"},
                {key:"discharge_kw",label:"Discharge",color:"#7c3aed"}
            ],"kW");

            chart("tw-grid-chart","Grid and backup",[
                {key:"grid_import_kw",label:"Import",color:"#2563eb"},
                {key:"grid_export_kw",label:"Export",color:"#16a34a"},
                {key:"dg_kw",label:"Diesel",color:"#ea580c"},
                {key:"unserved_kw",label:"Unserved critical load",color:"#dc2626"}
            ],"kW");

            $("tw-summary").innerHTML=[
                kpi("Solar generation",fmt(s.pv_kwh)+" kWh"),
                kpi("Site demand",fmt(s.load_kwh)+" kWh"),
                kpi("Battery charged",fmt(s.battery_charge_kwh)+" kWh"),
                kpi("Battery discharged",fmt(s.battery_discharge_kwh)+" kWh"),
                kpi("Grid import",fmt(s.grid_import_kwh)+" kWh"),
                kpi("Grid export",fmt(s.grid_export_kwh)+" kWh"),
                kpi("Peak pack temperature",fmt(s.peak_pack_temp_c,1)+" °C"),
                kpi("Outage duration",fmt(s.outage_hours,0)+" h"),
                kpi("Unserved critical load",fmt(s.unserved_critical_kwh)+" kWh")
            ].join("");
        }

        function play() {
            if (!data) return;
            if (timer) { stop(); return; }
            if (hour===23) hour=0;
            render();
            $("tw-play").textContent="Pause";
            timer=setInterval(()=>{
                if (hour>=23) { stop(); return; }
                hour++;
                render();
                if (hour===23) stop();
            },Number($("tw-speed").value));
        }

        function exportCSV() {
            if (!data) return;
            const keys=Object.keys(data.hourly[0]);
            const quote=v=>'"'+String(v??"").replace(/"/g,'""')+'"';
            const csv=[
                keys.map(quote).join(","),
                ...data.hourly.map(r=>keys.map(k=>quote(r[k])).join(","))
            ].join("\n");

            const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
            const a=document.createElement("a");
            a.href=url;
            a.download=`geosmart-${data.configuration.city}-${data.date}.csv`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(()=>URL.revokeObjectURL(url),1000);
        }

        form.addEventListener("submit",simulate);
        $("tw-play").addEventListener("click",play);
        $("tw-prev").addEventListener("click",()=>{stop();hour=Math.max(0,hour-1);render();});
        $("tw-next").addEventListener("click",()=>{stop();hour=Math.min(23,hour+1);render();});
        $("tw-reset").addEventListener("click",()=>{stop();hour=0;render();});
        $("tw-hour").addEventListener("input",e=>{stop();hour=Number(e.target.value);render();});
        $("tw-speed").addEventListener("change",()=>{if(timer){stop();play();}});
        $("tw-csv").addEventListener("click",exportCSV);
    }

    window.GeoSmartTwin = {mount,unmount};
})();
