(() => {
    "use strict";
    const base = (location.hostname.endsWith("github.io") ? "https://geo-smart-bess.onrender.com" : "") + "/finance/";
    const tabs = ["Site economics", "Lifetime cash flow", "Sensitivity", "Financing", "VPP economics", "Assumptions"];
    const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
    const text = s => s === "ci_bpcl_ev_hub" ? "EV charging hub" : s.replaceAll("_"," ").replace(/^./, c => c.toUpperCase());
    const fmt = (v, d=2) => v == null ? "—" : v.toLocaleString("en-IN",{maximumFractionDigits:d});
    const money = (v, d=0) => v == null ? "—" : (v < 0 ? "−" : "") + "₹" + fmt(Math.abs(v),d);
    const percent = v => v == null ? "—" : fmt(100*v)+"%";
    const signed = v => `<b class="${v < 0 ? "fl-loss" : v > 0 ? "fl-gain" : ""}">${money(v,2)}</b>`;
    const panel = (title,content) => `<section class="fl-panel"><h3>${title}</h3>${content}</section>`;
    const stats = items => `<div class="fl-stats">${items.map(([k,v])=>`<div>${k}<strong>${v}</strong></div>`).join("")}</div>`;
    const table = (heads, rows, cls="") => `<div class="fl-scroll" tabindex="0"><table class="${cls}">
        <thead><tr>${heads.map(h=>`<th scope="col">${h}</th>`).join("")}</tr></thead>
        <tbody>${rows.map(([k,...cells])=>`<tr><th scope="row">${k}</th>${cells.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</tbody>
        </table></div>`;
    const options = (values, current) => Object.entries(values).map(([k,v])=>
        `<option value="${esc(k)}" ${String(current)===k?"selected":""}>${esc(v)}</option>`).join("");
    const list = a => Object.fromEntries(a.map(k=>[k,text(String(k))]));
    const dropdown = (name,label,items,value) => `<label>${label}<select name="${name}">${options(items,value)}</select></label>`;
    const fields = {
        city:"Climate anchor", year:"Weather year", sector:"Sector", archetype:"Load profile",
        monthly_kwh:"Demand · kWh/month", contract_kva:"Contract · kVA", panel_key:"PV technology",
        pv_kwp:"PV · kWp", battery_key:"Battery technology", batt_kwh:"Battery · kWh",
        policy_regime:"Tariff", policy:"Retail tariff", reserve_pct:"SOC floor · %", critical_load_pct:"Critical load · %",
        dispatch_start_hr:"Start · h IST", ev_daily_kwh:"EV · kWh/day", seed:"Random seed",
        horizon_yr:"Horizon · yr", discount_rate:"Discount · %", tariff_escalation:"Tariff rise · %",
        maintenance_escalation:"O&M rise · %", battery_benefit_degradation:"Battery fade · %",
        pv_degradation:"PV fade · %", replacement_cost_decline:"Pack decline · %",
        loan_rate:"Interest · %", loan_ltv:"Financed · %", loan_yr:"Loan term · yr",
        pack_mult:"Pack cost ×", replacement_mult:"Next pack ×", pv_mult:"PV cost ×",
        import_mult:"Import rate ×", export_mult:"Export rate ×", demand_mult:"Demand rate ×",
        diesel_inr_kwh:"Diesel · ₹/kWh", pack_subsidy:"Pack grant · %", dispatch_inr_kwh:"Dispatch · ₹/kWh",
        eligible_fraction:"Eligible · %", battery_om_inr_yr:"Battery O&M · ₹/yr", pv_om_inr_yr:"PV O&M · ₹/yr",
        assume_standard_pv_subsidy:"Assume eligibility for standard PV grant",
        households:"Total homes", solar_households:"Solar homes", battery_households:"Battery homes",
        fixed_population:"Keep population fixed across adoption levels", cohorts:"Cohorts",
        initial_soc_pct:"Initial SOC · %", independent_start:"Independent · h", coordinated_start:"Coordinated · h",
        dispatch_end:"Stop · h", start:"Call from · h", end:"Until · h", contracted_kw:"Requested · kW",
        cap_kw:"Cap · kW", availability:"Availability · %", minimum_performance:"Minimum · %",
        exports:"Count additional exports", penalty_inr_kwh:"Shortfall · ₹/kWh", energy_inr_kwh:"Delivery · ₹/kWh",
        share:"Home share · %", procurement_inr_kwh:"Avoided · ₹/kWh", rebound_inr_kwh:"Rebound · ₹/kWh",
        maintenance_per_home:"O&M · ₹/home/yr", fixed_per_home:"Fixed · ₹/home/yr",
        infrastructure:"Setup · ₹", platform:"Platform · ₹/yr", communication:"Comms · ₹/yr",
        administration:"Admin · ₹/yr", programme:"Utility · ₹/yr", capacity_inr_kw_year:"Peak · ₹/kW/yr",
        event_inr:"₹/passed event", availability_inr_kw_month:"₹/kW/month", allow_stacking:"Combine payment types",
        performance_adjusted:"Scale energy and event fees by delivery"
    };
    const rates = new Set(("discount_rate tariff_escalation maintenance_escalation battery_benefit_degradation "+
        "pv_degradation replacement_cost_decline loan_rate loan_ltv pack_subsidy eligible_fraction share availability minimum_performance").split(" "));
    const policies = {net_billing:"Net billing",net_metering:"Net metering",tod_only:"Time of day"};
    const modes = ["Solar only","Solar + BESS","Battery delta"];
    const prefixes = ["pv","combined","battery"];
    const colors = ["#8b5bc2","#1761bf","#007c73"];
    const csv = (name,rows) => {
        const keys = [...new Set(rows.flatMap(Object.keys))];
        const lines = [keys.join(","),...rows.map(r=>keys.map(k=>r[k] ?? "").join(","))];
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([lines.join("\r\n")],{type:"text/csv"}));
        a.download = "geosmart-"+name+".csv";
        a.click();
        setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };

    function plot(labels,series,events=[],payback=null) {
        const values = series.flatMap(s=>s.values).filter(Number.isFinite);
        const bottom = Math.min(0,...values), top = Math.max(0,...values);
        const x = i => 85+590*i/(labels.length-1);
        const y = v => 210-178*(v-bottom)/(top-bottom || 1);
        const line = (x1,y1,x2,y2,c,d="")=>`<line x1="${x1}" x2="${x2}" y1="${y1}" y2="${y2}" stroke="${c}" stroke-dasharray="${d}"/>`;
        const label = (a,b,v,anchor="middle")=>`<text x="${a}" y="${b}" text-anchor="${anchor}">${v}</text>`;
        let svg = "";
        for(let i=0;i<=(bottom===top?0:4);i++){
            const v=bottom+(top-bottom)*i/4;
            svg+=line(85,y(v),675,y(v),"#dce5ed")+label(76,y(v)+4,new Intl.NumberFormat("en-IN",{notation:"compact",maximumFractionDigits:1}).format(v),"end");
        }
        svg+=line(85,y(0),675,y(0),"#74889c");
        labels.forEach((v,i)=>{
            if(i%Math.ceil(labels.length/10)===0 || i===labels.length-1) svg+=label(x(i),233,fmt(v,3));
        });
        for(const year of events) svg+=`<g data-replacement="${year}">${line(x(year),26,x(year),210,"#bc6400","4 3")}${label(x(year),17,"R"+year)}</g>`;
        if(payback!=null) svg+=`<g data-payback="${payback}">${line(x(payback),28,x(payback),210,"#087867","2 2")}</g>`;
        for(const s of series){
            let path="", dots="", pen=false;
            s.values.forEach((v,i)=>{
                if(v==null){pen=false;return;}
                path+=(pen?"L":"M")+x(i)+" "+y(v);
                dots+=`<circle cx="${x(i)}" cy="${y(v)}" r="3" fill="${s.color}"><title>${s.name} · ${labels[i]} · ${money(v,2)}</title></circle>`;
                pen=true;
            });
            svg+=`<path d="${path}" fill="none" stroke="${s.color}" stroke-width="2.6"/>${dots}`;
        }
        return `<div class="fl-key">${series.map(s=>`<span style="color:${s.color}">● ${s.name}</span>`).join("")}</div>
            <div class="fl-scroll"><svg viewBox="0 0 700 248" role="img" aria-label="INR by period. Values in accompanying table.">${svg}</svg></div>`;
    }

    function siteView(r){
        const b=r.incremental_battery, a=r.annual, cf=r.cashflows[1];
        const cases=[r.grid_only,r.solar_only,r.solar_plus_battery,b];
        const metric=(title,key,format)=>[title,...cases.map(v=>v[key]==null?"—":format(v[key]))];
        const rows=[
            metric("Net investment","initial_investment_inr",v=>money(v)),
            ["Year 1 bill",money(a.grid_bill),money(a.solar_bill),money(a.combined_bill),"—"],
            ["Year 1 net savings",money(0),money(cf.pv_cashflow_inr),money(cf.combined_cashflow_inr),money(cf.battery_cashflow_inr)],
            metric("NPV","npv_inr",signed),metric("IRR","irr_pct",v=>fmt(v)+"%"),
            metric("Sustained · yr","payback_yr",v=>fmt(v)),metric("Discounted · yr","discounted_payback_yr",v=>fmt(v))
        ];
        return `<div class="fl-hero">
            <div><span>Incremental battery NPV</span><strong id="fl-npv" class="${b.npv_inr<0?"negative":"positive"}">${money(b.npv_inr,2)}</strong>
            ${!r.metadata.inputs.site.batt_kwh?"No battery installed":b.npv_inr<0?"Adding storage lowers project value":b.npv_inr>0?"Adding storage increases project value":"At break-even"}</div>
            <div><span>Solar + BESS NPV</span><strong>${money(r.solar_plus_battery.npv_inr,2)}</strong>
            ${r.assumptions.horizon_yr} years · ${percent(r.assumptions.discount_rate)} discount</div></div>
            ${panel("Matched investments",table(["INR","Grid",...modes],rows,"fl-cases")+`<p>Battery delta compares storage with the same solar array. Bills include applicable diesel and demand charges. Net savings include maintenance and subscription. A dash means unavailable or inapplicable.</p>`)}
            ${panel("Storage operation",stats([["Model life · yr",fmt(r.metadata.battery_life_yr)],["Replacements",b.replacement_count],
                ["LCOS · ₹/kWh",fmt(b.lcos_inr_kwh)],["Delivered · kWh/yr",fmt(b.discharge_kwh,0)]])+
                `<p>Year 1 includes ${money(a.subscription)} subscription and ${money(a.dispatch)} hypothetical dispatch income. Estimated life requires hardware calibration.</p>`)}
            ${panel("Where the savings come from",table(["Year 1","INR"],[["Solar bill less combined bill",money(cf.battery_saving_inr,2)],
                ["Of which diesel",money(a.diesel_saving,2)],["Of which demand",money(a.demand_saving,2)],
                ["Export opportunity cost · LCOS only",money(cf.charging_opportunity_cost_inr,2)],["Upfront pack grant",money(r.capital.pack_subsidy_inr)],
                ["Upfront solar grant",money(r.metadata.prices.pv_subsidy_inr)]]))}`;
    }

    function flowView(r,mode,year){
        const keys = p=>[p+"_cashflow_inr",p+"_discounted_inr","cumulative_"+p+"_cashflow_inr",p+"_cumulative_discounted_inr"][mode];
        const series = prefixes.map((p,i)=>({name:modes[i],color:colors[i],values:r.cashflows.map(row=>row[keys(p)])}));
        const b=r.incremental_battery, pb=mode%2?b.discounted_payback_yr:b.payback_yr;
        return panel("Project cash flows · INR",
            dropdown("flow","Series",["Annual","Discounted annual","Cumulative","Cumulative discounted"],mode)+
            plot(r.cashflows.map(row=>row.year),series,b.replacement_years,pb)+
            `<p>R marks a pack replacement. ${pb==null?"No sustained battery payback in this series.":"Green dotted line marks sustained battery payback at "+fmt(pb)+" years."}</p>
            <label>Inspect year <output>${year}</output><input type="range" name="inspect" min="0" max="${r.cashflows.length-1}" value="${year}"></label>
            <div id="fl-readout">${stats(series.map(s=>[s.name,money(s.values[year],2)]))}</div>`+
            table(["Year",...modes,"Replacement"],r.cashflows.map((row,i)=>[i,...series.map(s=>money(s.values[i],2)),
                b.replacement_years.includes(i)?money(row.replacement_cost_inr):"—"])));
    }

    function loanView(r,index){
        const v=[r.solar_only,r.solar_plus_battery,r.incremental_battery][index], p=prefixes[index];
        return panel("Illustrative financing",dropdown("project","Finance",modes,index)+
            stats([["Principal",money(v.loan_principal_inr)],["Down payment",money(v.down_payment_inr)],
            ["Monthly EMI",money(v.monthly_emi_inr,2)],["Year 1 service",money(r.cashflows[1][p+"_debt_service_inr"],2)]])+
            `<p>${percent(r.assumptions.loan_rate)} nominal annual interest for ${r.assumptions.loan_yr} years. Change loan terms in the scenario. Project NPV excludes financing. No loan offer is assumed.
            ${r.assumptions.loan_yr>r.assumptions.horizon_yr?"Debt continues beyond the displayed horizon.":""}</p>`+
            table(["Year","Project","Debt service","Customer"],r.cashflows.map(row=>[row.year,money(row[p+"_cashflow_inr"],2),
                money(row[p+"_debt_service_inr"],2),signed(row[p+"_customer_inr"])])));
    }

    const scales = {
        pack_subsidy:[0,1],import_mult:[.5,1.5],pack_mult:[.5,1.5],export_mult:[0,2],
        discount_rate:[0,.2],battery_benefit_degradation:[0,.1],dispatch_inr_kwh:[0,4],
        horizon_yr:[5,35],loan_yr:[5,35],diesel_inr_kwh:[0,45],eligible_fraction:[0,1],
        battery_om_inr_yr:[0,3000],pv_om_inr_yr:[0,5000]
    };
    function range(k){
        const [lo,hi]=scales[k] || (rates.has(k)?[0,.3]:[0,2]);
        return Array.from({length:7},(_,i)=>Number((lo+(hi-lo)*i/6).toFixed(6)));
    }
    const axisValue = (key,v)=>rates.has(key)?v*100:v;

    function analysisView(config,axis,kind,{policies:byPolicy,thresholds:t,curve,grid}){
        const thresholds = {additional_support_inr:"Additional upfront support · ₹",dispatch_inr_kwh:"Total peak payment · ₹/kWh",
            pack_subsidy:"Total pack subsidy · %",pack_price_inr_kwh:"Pack price · ₹/kWh",installed_reduction_inr:"Installed reduction · ₹",
            import_mult:"Import tariff ×",export_mult:"Export tariff ×"};
        const axes = config.axes.filter(k=>!k.startsWith("loan_") &&
            (curve.metadata.inputs.site.sector==="industry" || !["demand_mult","diesel_inr_kwh"].includes(k)));
        const [a,b]=grid.axes, x=range(a), y=range(b);
        const at=(i,j)=>grid.points[i*y.length+j]?.npv_inr;
        const heat = table([fields[b]+" ↓",...x.map(v=>fmt(axisValue(a,v)))],
            y.map((v,j)=>[fmt(axisValue(b,v)),...x.map((u,i)=>{
                const n=at(i,j);
                const boundary=(other)=>other!=null && n!=null && (other<0)!==(n<0);
                return `<button type="button" data-point="${i*y.length+j}" class="${n==null?"":n<0?"loss":"gain"} ${i&&boundary(at(i-1,j))?"left":""} ${j&&boundary(at(i,j-1))?"top":""}">${money(n)}</button>`;
            })]),"fl-heat");
        const labels=curve.points.map(p=>axisValue(axis,p.coordinates[0]));
        return panel("Break-even for storage",table(["Change one assumption","Threshold","Outcome"],
            Object.entries(thresholds).map(([k,name])=>[name,t[k].value!=null?fmt(axisValue(k,t[k].value),4):"—", text(t[k].status)]))+
            `<p>Each threshold targets zero battery NPV with other assumptions fixed. Support is hypothetical. A dash indicates no finite threshold.</p>`)+
            panel("Tariffs on identical dispatch",table(["Policy","Battery NPV","Year 1 before extra O&M"],Object.entries(byPolicy).map(([k,v])=>[policies[k]||"Industrial ToD",signed(v.npv_inr),money(v.annual_saving_inr)])))+
            panel("Sensitivity · NPV", dropdown("axis","Horizontal axis",Object.fromEntries(axes.map(k=>[k,fields[k]])),axis)+
            plot(labels,[{name:"Battery delta",values:curve.points.map(p=>p.npv_inr),color:colors[2]},
                {name:"Solar + BESS",values:curve.points.map(p=>p.combined_npv_inr),color:colors[1]}])+
            table([fields[axis],"Battery","Combined"],curve.points.map((p,i)=>[fmt(labels[i]),signed(p.npv_inr),signed(p.combined_npv_inr)])))+
            panel("Decision surface · battery NPV",dropdown("surface","Horizontal × vertical",
                Object.fromEntries(Object.entries(config.surfaces).map(([k,[h,v]])=>[k,fields[h]+" / "+fields[v]])),kind)+
            `<p>${fields[a]} → &nbsp; · &nbsp; Red losses, green nonnegative NPV. Dark edges bracket a sign change between samples. Select a cell for details.</p>${heat}
            <p id="fl-point" aria-live="polite"></p><button data-export="grid">Surface CSV</button>`);
    }

    function fleetView(r){
        const s=r.service, n=r.npv, a=r.annual, l=r.limits;
        const mwh=v=>fmt(v/1000);
        return panel("Additional flexibility · coordinated vs independent",
            stats([["Eligible · MWh",mwh(s.eligible_kwh)],["Requested · MWh",mwh(s.requested_kwh)],["Delivered",percent(s.performance)],
                ["Full calls",s.full_delivery_events+" / "+s.event_count]])+
            table(["Annual service","Value"],[["Gross positive",mwh(s.positive_kwh)+" MWh"],["Negative",mwh(s.negative_kwh)+" MWh"],
                ["Signed shift",mwh(s.signed_kwh)+" MWh"],["Outside-call rebound peak",fmt(s.rebound_peak_kw)+" kW"],
                ["Shortfall",mwh(s.shortfall_kwh)+" MWh"],["Shortfall charge",money(a.penalty)],["Rebound cost",money(a.rebound_cost)],
                ["Gross payment",money(a.gross_revenue)],["Participant pool",money(a.participant_payment)]])+
            "<p>Shifting energy can increase annual imports. Eligibility and full delivery are separate tests. Past simulated delivery provides no firm capacity guarantee.</p>")+
            panel("Stakeholder value · fleet totals",table(["Decision or account","NPV"],[
                ["Join with existing storage",signed(n.households)],["Buy and join vs solar only",signed(n.investment)],
                ["Buy without joining vs solar only",signed(n.independent_investment)],["Aggregator",signed(n.aggregator)],
                ["Utility",signed(n.utility)],["Consolidated participation",signed(n.consolidated)]])+
            "<p>Purchase includes independent battery costs and savings. Consolidation combines existing-owner participation, utility and aggregator only. Internal transfers cancel.</p>")+
            panel("Can all three parties participate?",`<h4>${l.interval?money(l.interval[0],2)+" to "+money(l.interval[1],2)+" gross per year":l.status==="no_participants"?"No participants":"No feasible payment at this share"}</h4>
            <p>This range varies annual gross compensation at the selected split for existing batteries. The current offer must also fall within it. The additional annual transfer needed for new purchases is ${money(l.investment_additional_beyond_current,2)}.</p>
            <p>All terms are hypothetical. Coordination uses historical perfect foresight on an aggregate feeder. Electrical network constraints and real-time availability remain unverified.</p>`);
    }

    const assumptions = r=>panel("How to interpret these results",`
        <h4>Simulation basis</h4><p>Open-Meteo archived weather, hourly IST, with seeded synthetic demand. Sites include simulated outages. Matched grid, PV and storage use identical demand and weather. The year repeats until battery inventory and temperature close. A seasonal minimum SOC reserves 15% of usable capacity above the chemistry floor in monsoon. The site SOC setting can raise the grid-connected floor. Outages can draw down to the chemistry floor.</p>
        <h4>Prices and eligibility</h4><p>Tariffs are illustrative. Verify the applicable local order. The optional standard residential PV grant assumes eligibility, compliant panels and approval. Battery grants apply once to the initial pack. Dispatch income applies only to eligible grid-connected peak discharge. Fleet contracts are separate hypothetical scenarios.</p>
        <h4>Valuation</h4><p>Project NPV discounts year-end cash flows after net upfront cost. Pack purchases recur at rounded-up life intervals before the final year. No tax or salvage. Bill savings already reflect exports. LCOS adds export opportunity cost once to discounted net pack and installation, maintenance and replacement costs per discounted kWh delivered. IRR needs a unique conventional sign change. Payback must persist through the horizon.</p>
        <h4>Validation scope</h4><p>Software identities and historical regression studies only. Dispatch repeats despite financial fade. Thermal and life estimates need experimental calibration. No hardware certification, live BMS, utility agreement or guaranteed return. Fleet coordination uses perfect forecasts and aggregate flows without network power flow.</p>
        <details><summary>Current site inputs, prices and boundary residuals</summary><pre>${esc(JSON.stringify(r.metadata,null,2))}</pre></details>`);

    let cleanup;
    function unmount(){ cleanup?.(); cleanup=null; }

    function mount(page){
        unmount();
        page.innerHTML='<div class="fl"><div class="fl-status" role="status"></div></div>';
        const root=page.firstElementChild, $=q=>root.querySelector(q);
        let config, site, fleet, valuation, analysis, settlement, tab=Number(location.hash.match(/^#finance\/([0-5])$/)?.[1]||0), mode=3, year=1, project=1;
        let axis="pack_mult", kind="A", request, revision=0, retry, disposed=false;
        let stopStudy;
        function cancel(){
            stopStudy?.();
            revision++;
            request?.abort();
            request=null;
        }
        cleanup=()=>{disposed=true;cancel();root.remove();};

        async function run(work,message){
            cancel();
            const version=revision, controller=request=new AbortController();
            const status=$(".fl-status");
            status.innerHTML=`<div class="fl-wait">${message}…</div>`;
            const timer=setTimeout(()=>controller.abort(),config?300000:30000);
            async function call(path,body){
                const res=await Cloud471.request(base+path,{signal:controller.signal,...(body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{})});
                if(!res.ok){
                    const problem=await res.json().catch(()=>({}));
                    throw Error(problem.detail || "API returned HTTP "+res.status);
                }
                return res.json();
            }
            try{
                const publish=await work(call);
                if(!disposed && version===revision){
                    status.innerHTML="";
                    request=null;
                    publish();
                }
            }catch(e){
                if(disposed || version!==revision) return;
                request=null;retry=()=>run(work,message);
                status.innerHTML=`<div role="alert">${esc(controller.signal.aborted?"Request timed out":e.message)} <button data-retry>Retry</button></div>`;
            }finally{clearTimeout(timer);}
        }

        function controls(){
            const commercial=tab===4, s=commercial?fleet.fleet:site.site;
            const industry=s.sector==="industry";
            const names = {city:Object.fromEntries(Object.entries(config.cities).map(([k,c])=>[k,c.name])),
                year:list(config.years),sector:list(["residential","industry"]),archetype:list(config.archetypes[s.sector]||[]),
                panel_key:Object.fromEntries(Object.entries(config.catalog.panels).map(([k,c])=>[k,c.label])),
                battery_key:Object.fromEntries(Object.entries(config.catalog.batteries).map(([k,c])=>[k,c.label])),
                policy:policies,policy_regime:industry?{ci_tod_kva:"Industrial ToD + kVA"}:policies};
            const schemas={site:"Site",economics:"Economics",fleet:"FleetSite",event:"Call",terms:"Payments",commercial:"Commercial"};
            function group(section,keys){
                const values=section==="commercial"?fleet:(commercial?fleet:site)[section];
                return `<div class="fl-fields">${keys.split(" ").filter(Boolean).map(k=>{
                    const id=section+"."+k, value=values[k], label=fields[k];
                    if(names[k]) return dropdown(id,label,names[k],value);
                    if(typeof value==="boolean") return `<label class="fl-check"><input type="checkbox" name="${id}" ${value?"checked":""}>${label}</label>`;
                    const schema=config.limits[schemas[section]][k], spec=schema.anyOf?.[0]||schema;
                    const factor=rates.has(k)?100:1;
                    const min=spec.minimum??(spec.exclusiveMinimum??0);
                    const max=spec.maximum??spec.exclusiveMaximum;
                    return `<label>${label}<input name="${id}" type="number" min="${min*factor}" max="${max*factor}" step="${spec.type==="integer"?1:"any"}"
                        ${schema.anyOf?'placeholder="Default"':"required"} value="${value==null?"":Number((value*factor).toPrecision(12))}"></label>`;
                }).join("")}</div>`;
            }
            const details=(name,body,open=false)=>`<details ${open?"open":""}><summary>${name}</summary>${body}</details>`;
            return `<form class="fl-panel" id="fl-input"><h3>${commercial?"Fleet scenario":"Site scenario"}</h3>`+
                (commercial?
                    group("fleet","city year households solar_households battery_households reserve_pct")+
                    group("commercial","fixed_population policy")+
                    details("Equipment & dispatch",group("fleet","monthly_kwh pv_kwp batt_kwh battery_key panel_key cohorts seed initial_soc_pct independent_start coordinated_start dispatch_end"))+
                    details("Daily call · IST",group("event","start end contracted_kw cap_kw availability minimum_performance penalty_inr_kwh exports"),true)+
                    details("Hypothetical settlement",group("terms","energy_inr_kwh share procurement_inr_kwh rebound_inr_kwh fixed_per_home maintenance_per_home availability_inr_kw_month event_inr performance_adjusted allow_stacking"),true)+
                    details("Programme & investment",group("terms","infrastructure platform administration communication programme capacity_inr_kw_year")+
                        group("commercial","horizon_yr discount_rate tariff_escalation maintenance_escalation replacement_cost_decline pack_mult pack_subsidy battery_om_inr_yr")):
                    group("site","city year sector archetype policy_regime monthly_kwh pv_kwp batt_kwh panel_key battery_key")+
                    group("economics","horizon_yr discount_rate")+
                    details("Dispatch & demand",group("site","reserve_pct critical_load_pct contract_kva seed"+(industry?"":" dispatch_start_hr ev_daily_kwh")))+
                    details("Prices & support",group("economics","pack_mult pv_mult import_mult export_mult pack_subsidy dispatch_inr_kwh eligible_fraction "+
                        (industry?"demand_mult diesel_inr_kwh":"assume_standard_pv_subsidy"))+"<p>Grants and payments are hypothetical. Multipliers scale reference prices.</p>")+
                    details("Lifetime costs",group("economics","tariff_escalation maintenance_escalation pv_degradation battery_benefit_degradation replacement_mult replacement_cost_decline battery_om_inr_yr pv_om_inr_yr")+
                        "<p>Blank fields use catalogue PV fade and the initial pack multiplier for future packs.</p>")+
                    details("Loan terms",group("economics","loan_ltv loan_rate loan_yr"),tab===3))+
                `<button class="fl-primary">Run ${commercial?"fleet":"valuation"}</button></form>`;
        }

        function render(){
            if(!config) return;
            stopStudy?.();
            const commercial=tab===4;
            const s=commercial?fleet.fleet:site.site;
            const expanded=commercial?!settlement:tab===3;
            root.innerHTML=`<div class="fl-heading"><div><h2>${esc(config.cities[s.city].name)} · ${s.year}</h2>
                <small>${commercial?"Residential fleet · daily service":"Matched site · "+text(s.policy_regime)} &nbsp; / &nbsp; Historical simulation</small></div>
                ${(commercial?settlement:valuation)?'<button data-export="flows">Cash flow CSV ↓</button>':""}</div>
                <nav aria-label="Financial views">${tabs.map((t,i)=>`<button data-tab="${i}" aria-pressed="${tab===i}">${t}</button>`).join("")}</nav>
                <div class="fl-layout"><div class="fl-editor"><button data-edit aria-expanded="${expanded}" aria-controls="fl-input">Configure ${commercial?"fleet":"site"} scenario</button>${controls()}</div><div class="fl-results"><div class="fl-status" role="status"></div><div id="fl-study"></div><div id="fl-output"></div></div></div>
                <p>Illustrative tariffs and support · Synthetic loads · Hardware calibration pending · Returns are uncertain</p>`;
            if(commercial) stopStudy=window.GeoStudies.commercial($("#fl-study"),()=>{
                if(!$("#fl-input").reportValidity()) throw Error("Check fleet inputs");
                return fleet;
            });
            display();
        }

        function display(){
            const out=$("#fl-output");
            if(tab===4){
                out.innerHTML=settlement?fleetView(settlement):panel("Commercial scenario","Set a daily call and hypothetical payment terms, then run the fleet. This separate simulation can take over 20 seconds.");
            }else if(!valuation){
                out.innerHTML="";
            }else if(tab===2){
                out.innerHTML=analysis?analysisView(config,axis,kind,analysis):"";
            }else{
                out.innerHTML=tab===0?siteView(valuation):tab===1?flowView(valuation,mode,year):
                    tab===3?loanView(valuation,project):assumptions(valuation);
            }
        }

        function loadAnalysis(){
            const [a,b]=config.surfaces[kind];
            analysis=null;
            $("#fl-output").innerHTML="";
            run(async call=>{
                const {policies}=await call("compare",site);
                const {thresholds}=await call("break-even",site);
                const curve=await call("sensitivity",{...site,parameter:axis,values:range(axis)});
                const grid=await call("surface",{...site,kind,x:range(a),y:range(b)});
                return ()=>{analysis={policies,thresholds,curve,grid};display();};
            },"Repricing matched dispatch");
        }

        function calculate(){
            const commercial=tab===4;
            run(async call=>{
                const data=await call(commercial?"vpp/economics":"evaluate",commercial?fleet:site);
                return ()=>{
                    if(commercial) settlement=data;
                    else {valuation=data;year=Math.min(year,data.assumptions.horizon_yr);}
                    render();
                    if(tab===2) loadAnalysis();
                    if(matchMedia("(max-width: 980px)").matches && commercial) $(".fl-results").scrollIntoView();
                };
            },commercial?"Simulating annual fleet operation":"Matching hourly scenarios");
        }

        root.addEventListener("click",event=>{
            const btn=event.target.closest("button");
            if(!btn) return;
            const d=btn.dataset;
            if("edit" in d) btn.setAttribute("aria-expanded", String(btn.getAttribute("aria-expanded")!=="true"));
            if("retry" in d && !request) retry();
            if("tab" in d){
                cancel();
                tab=Number(d.tab);
                history.replaceState(null,"","#finance/"+tab);
                render();
                if(tab!==4 && !valuation) calculate();
                else if(tab===2 && !analysis) loadAnalysis();
            }
            if("point" in d){
                const p=analysis.grid.points[Number(d.point)];
                $("#fl-point").textContent=analysis.grid.axes.map((k,i)=>fields[k]+" "+fmt(axisValue(k,p.coordinates[i]),4)).join(" · ")+
                    " → "+(p.reason||money(p.npv_inr,2));
            }
            if(d.export==="flows") csv(tab===4?"fleet":"site",(tab===4?settlement:valuation).cashflows);
            if(d.export==="grid"){
                const {axes,points}=analysis.grid;
                csv("surface",points.map(p=>({[axes[0]]:p.coordinates[0],[axes[1]]:p.coordinates[1],npv_inr:p.npv_inr,combined_npv_inr:p.combined_npv_inr})));
            }
        });
        root.addEventListener("input",event=>{
            const el=event.target;
            if(el.name==="inspect"){
                year=Number(el.value);
                const temp=document.createElement("div");
                temp.innerHTML=flowView(valuation,mode,year);
                $("output").textContent=year;
                $("#fl-readout").innerHTML=temp.querySelector("#fl-readout").innerHTML;
                return;
            }
            if(!el.closest("#fl-input")) return;
            cancel();
            const [section,k]=el.name.split(".");
            const obj=section==="commercial"?fleet:(tab===4?fleet:site)[section];
            obj[k]=el.type==="checkbox"?el.checked:
                el.type==="number"||k==="year"?(el.value===""?null:Number(el.value)/(rates.has(k)?100:1)):el.value;
            if(tab===4) settlement=null;
            else {
                valuation=analysis=null;
                site.site.has_ev=site.site.ev_daily_kwh>0;
                if(k==="sector"){
                    const industry=el.value==="industry";
                    Object.assign(site.site,{policy_regime:industry?"ci_tod_kva":"net_billing",archetype:industry?"ci_bpcl_ev_hub":"home_a",
                        has_ev:false,ev_daily_kwh:0,monthly_kwh:industry?25000:510,pv_kwp:industry?100:3,batt_kwh:industry?102.4:5.12,contract_kva:industry?120:5});
                    Object.assign(site.economics,{assume_standard_pv_subsidy:false,diesel_inr_kwh:null,demand_mult:1});
                    axis="pack_mult";
                    render();
                    $("[data-edit]").setAttribute("aria-expanded","true");
                }
            }
            $('[data-export="flows"]')?.remove();
            $("#fl-output").innerHTML="";
            $(".fl-status").textContent="Inputs changed. Run the scenario to update results.";
        });
        root.addEventListener("change",({target:el})=>{
            if(el.name==="flow"){mode=Number(el.value);display();}
            if(el.name==="project"){project=Number(el.value);display();}
            if(el.name==="axis"){axis=el.value;loadAnalysis();}
            if(el.name==="surface"){kind=el.value;loadAnalysis();}
        });
        root.addEventListener("submit",event=>{
            if(event.target.id!=="fl-input") return;
            event.preventDefault();
            if(request)return;
            if(tab===4) settlement=null;
            else valuation=analysis=null;
            $("#fl-output").innerHTML="";
            $('[data-export="flows"]')?.remove();
            calculate();
        });
        run(async call=>{
            const data=await call("config");
            return ()=>{
                config=data;
                site=structuredClone(data.site);
                fleet=structuredClone(data.commercial);
                render();
                calculate();
            };
        },"Loading Financial Lab");
    }
    window.GeoSmartFinance={mount,unmount};
})();
