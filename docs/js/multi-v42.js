"use strict";
// Shared VPP and Financial Lab study. Every reported point comes from a managed job.
window.GeoMulti = function(host,source,financial,{study,number,select,table,fmt}){
    const names={baseline:"PV · no storage",independent:"Independent",original:"Peak shaving",
        predictive:"V4.1 predictive",multi:"Multi-objective",selected:"Your priorities",
        balanced:"Balanced",delivery:"Delivery",customer:"Household",peak:"Grid peak",longevity:"Longevity"};
    const colors=["#8d9ab1","#634a99","#c47518","#1574ba","#00816e"];
    const priorities={service:35,peak:30,customer:20,wear:5,rebound:10};
    const limits={low_pu:.95,high_pu:1.05,line_pct:100,transformer_pct:100,import_mw:63,export_mw:63,margin_pct:5};
    const fields=(defaults,labels,ranges)=>Object.entries(defaults).map(([k,v],i)=>
        number("mo_"+k,labels[i],v,...(ranges?.[i]||[0,100]))).join("");
    const controls=`<p>Use the fleet above. Run a full-year comparison, explore dispatch priorities or resize a separate call. Larger studies can take several minutes.</p>
        ${select("mo_mode","Study",[["multi","Strategy comparison"],["frontier","Trade-off explorer"],["contracts","Contract sizing"]])}
        ${select("mo_forecast","Forecast errors",[["combined","Demand + solar"],["demand","Demand only"],["solar","Solar only"],["perfect","None · oracle"]])}
        ${number("mo_seed","Forecast seed",23,0,2147483647)}
        ${number("mo_scale","Error multiplier",1,0,3,.1)}
        ${financial?"":fields({start:20,end:22,kw:10000,fee:1.6,share:75,penalty:0},
            ["Call start IST","End IST","Request kW","Payment ₹/kWh","Home share %","Shortfall ₹/kWh"],
            [[0,23],[1,24],[0,1e6],[0,1000,.01],[0,100,.1],[0,1000,.01]])}
        <div class="mo-wide mo-options" data-trials hidden>
            <p>Re-optimize the two candidate sizes at the selected duration using combined forecasts. Screen 2024 and 2025, then test one capacity on 2023. The original commitment remains a separate comparison.</p>
            <div class="study-fields">${number("mo_a","Candidate A · kW",1000,1,1e6)}${number("mo_b","Candidate B · kW",3000,1,1e6)}
            ${number("mo_target","Full calls target %",95,50,100,.1)}</div>
        </div>
        <details class="mo-wide" open><summary>Objective priorities · relative weights</summary>
            <div class="study-fields">${fields(priorities,["Service","Grid peak","Household","Wear","Rebound & ramp"])}</div></details>
        <details class="mo-wide"><summary>Network and solver limits</summary>
            <div class="study-fields">${fields(limits,["Low pu","High pu","Line %","Transformer %","Grid import MW","Grid export MW","Planning margin %"],
                [[.8,.999,.001],[1.001,1.2,.001],[1,100],[1,100],[.1,1000,.1],[0,1000,.1],[0,15,.1]])}
            ${number("mo_iterations","LP iteration limit",200,50,500)}</div></details>
        <p>Daily linear dispatch with normalized priorities and approximate network bounds. Only combined forecasts lag both inputs. The thermal replay corrects schedules before hourly AC checks. Synthetic balanced feeder, hypothetical payments and uncalibrated wear. No firm capacity or returns guaranteed.</p>`;
    const mode=form=>form.elements.mo_mode.value;
    function build(p){
        const values=obj=>Object.fromEntries(Object.keys(obj).map(k=>[k,+p["mo_"+k]]));
        const raw=source();
        const {day,...fleet}=raw;
        const inputs=financial?raw:{fleet,inspect_day:1+(Date.parse(day)-Date.parse(day.slice(0,4)+"-01-01"))/86400000,
            event:{start:+p.mo_start,end:+p.mo_end,contracted_kw:+p.mo_kw,penalty_inr_kwh:+p.mo_penalty},
            terms:{energy_inr_kwh:+p.mo_fee,share:+p.mo_share/100}};
        const sizing=p.mo_mode==="contracts";
        return {...inputs,weights:values(priorities),limits:values(limits),max_iterations:+p.mo_iterations,
            forecast:sizing?"combined":p.mo_forecast,forecast_seed:+p.mo_seed,error_scale:+p.mo_scale,
            ...(sizing?{capacities_kw:[+p.mo_a,+p.mo_b],reliability:+p.mo_target/100}:{})};
    }

    const pct=x=>x==null?"—":fmt(x*100,2)+"%";
    const money=x=>x==null?"—":(x<0?"−":"")+"₹"+fmt(Math.abs(x),0);
    const flag=ac=>`<strong class="${ac.feasible?"mo-good":"mo-bad"}">${ac.feasible?"Pass":ac.failed_solves?"Solver failure":"Violation"}</strong>`;
    function csv(out,data){
        const rows=[];
        function flatten(x,key){
            if(x!==null && typeof x==="object") Object.entries(x).forEach(([k,v])=>flatten(v,key?key+"."+k:k));
            else rows.push([key,x??""]);
        }
        flatten(data,"");
        out.querySelector("[data-mo-csv]").onclick=()=>{
            const body=[["field","value"],...rows].map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(",")).join("\r\n");
            const url=URL.createObjectURL(new Blob([body],{type:"text/csv"}));
            const a=document.createElement("a");
            a.href=url;a.download="vpp-study.csv";a.click();
            setTimeout(()=>URL.revokeObjectURL(url),1500);
        };
    }

    function plot(rows,front){
        const series=Object.entries(rows);
        const values=series.flatMap(([,v])=>front?[v.peak_mw]:v.feeder_mw);
        const high=Math.max(...values)+1,low=Math.min(0,...values);
        const y=n=>205-165*(n-low)/(high-low);
        const x=i=>65+554*(front?i/100:i/23);
        const ticks=front?[0,25,50,75,100]:[0,4,8,12,16,20,23];
        const label=front?"Energy delivered (%)":"Hour (IST)";
        const legend=[];
        const shapes=series.map(([key,v],i)=>{
            if(front){
                const ok=front.includes(key), col=!v.ac.feasible?"#b54030":ok?"#00816e":"#65758a";
                const cx=x(100*(v.service.energy_fraction??0)),cy=y(v.peak_mw);
                const title=names[key]+" · "+pct(v.service.energy_fraction)+" · "+fmt(v.peak_mw)+" MW";
                return `<g data-point-name="${key}"><circle cx="${cx}" cy="${cy}" r="${key==="selected"?10:6}" fill="${key==="selected"?"none":col}" stroke="${col}" stroke-width="2"><title>${title}</title></circle></g>`;
            }
            legend.push(`<span style="color:${colors[i]}">● ${names[key]}</span>`);
            return `<polyline fill="none" stroke="${colors[i]}" stroke-width="2.7" points="${v.feeder_mw.map((p,h)=>x(h)+","+y(p)).join(" ")}"><title>${names[key]}</title></polyline>`;
        }).join("");
        return `<div class="mo-key">${front?"Green · nondominated / Grey · dominated / Red · AC violation / Ring · your priorities":legend.join("")}</div>
            <div class="study-scroll"><svg viewBox="0 0 675 258" role="img" aria-label="Feeder MW versus ${label}">
            <text x="13" y="20">Feeder MW</text>
            ${[0,.25,.5,.75,1].map(t=>{const v=low+t*(high-low);return `<line x1="65" x2="625" y1="${y(v)}" y2="${y(v)}" stroke="#d5e1eb"/><text x="10" y="${y(v)+4}">${fmt(v,1)}</text>`;}).join("")}
            ${ticks.map(i=>`<text x="${x(i)}" y="225" text-anchor="middle">${i}</text>`).join("")}
            <text x="340" y="247" text-anchor="middle">${label}</text>${shapes}</svg></div>`;
    }

    function compare(r){
        const rows=r.points||r.strategies, entries=Object.entries(rows);
        const all={...r.references,...rows};
        const mesh=Object.entries(all);
        const front=r.nondominated;
        const first=entries[0][1];
        const headers=["Measure",...entries.map(([k])=>names[k])];
        const metric=(label,fn)=>[label,...entries.map(([,v])=>fn(v))];
        const winner=front?.length?front.map(k=>names[k]).join(", "):"No AC-feasible sample";
        return `<h4>${front?"Sampled trade-offs":"Residential feeder · "+first.day}</h4>
            ${front?`<p>AC-feasible nondominated points · ${winner}. Excludes failed schedules. Coincident settings may overlap. Dominance uses eight metrics including losses, ramp and household NPV. This sample cannot establish a global frontier.</p>`:""}
            ${front && !r.inputs.event.contracted_kw?"<p>No commitment. Energy performance is undefined.</p>":plot(all,front)}
            ${table(["Controller","Eligible MWh","Delivered %","Full calls","Shortfall MWh","Peak MW","AC"],entries.map(([k,v])=>[
                names[k],fmt(v.service.eligible_mwh),pct(v.service.energy_fraction),v.service.full_fraction==null?"—":v.service.full+"/"+v.service.events+" · "+pct(v.service.full_fraction),
                fmt(v.service.shortfall_mwh),fmt(v.peak_mw),flag(v.ac)]))}
            ${r.strategies?`<details><summary>Hourly feeder MW, SOC % and peak pack °C</summary>
                ${table(["IST",...mesh.map(([k])=>names[k])],first.feeder_mw.map((_,h)=>[h,...mesh.map(([,v])=>
                    [fmt(v.feeder_mw[h]),fmt(v.soc_pct?.[h],1),fmt(v.pack_c?.[h],1)].join(" / "))]))}</details>`:""}
            <h4>Annual AC verification · ${first.ac.hours} hours</h4>
            <p>Fixed commercial, industrial and EV loads from the synthetic benchmark. Grid MW includes these loads and losses. Hour counts may overlap. Reverse flow is permitted up to the configured limit.</p>
            ${table(["Strategy","Grid peak MW","Min / max pu","Line %","Transformer %","V / line / transformer h","Reverse h","Import / export violations h","Failed solves","Loss MWh"],mesh.map(([k,{ac:a}])=>[
                names[k],fmt(a.max_grid_mw),fmt(a.min_pu,4)+" / "+fmt(a.max_pu,4),fmt(a.max_line_pct,1),fmt(a.max_transformer_pct,1),
                [a.voltage_hours,a.line_hours,a.transformer_hours].join(" / "),a.reverse_hours,a.import_limit_hours+" / "+a.export_limit_hours,a.failed_solves,fmt(a.losses_mwh)]))}
            <h4>Household and stakeholder economics · fleet totals</h4>
            ${table(headers,[
                metric("Annual bill saving vs independent",v=>money(v.annual.coordinated_bill_change)),
                metric("Annual participant payment",v=>money(v.annual.participant_payment)),
                metric("Shortfall charge",v=>money(v.annual.penalty)),
                ...Object.entries({households:"Existing owners",investment:"Buy and join",aggregator:"Aggregator",utility:"Utility",consolidated:"Consolidated"})
                    .map(([k,n])=>metric(n+" NPV",v=>money(v.npv[k]))),
                metric("All three nonnegative at terms",v=>v.agreement_at_terms?"Yes":"No"),
                metric("Feasible gross payment / yr",v=>v.limits.interval?.map(money).join(" – ")||"Infeasible")
            ])}
            <p>The payment interval holds dispatch fixed. Buying adds the independent battery investment. A feasible interval does not imply that the specified payment falls inside it.</p>
            <details open><summary>Dispatch, wear and solver diagnostics</summary>
            ${table(headers,[
                metric("Throughput MWh",v=>fmt(v.throughput_mwh)),
                metric("Modelled life yr",v=>fmt(v.coordinated.life_yr,2)),
                metric("Peak pack °C",v=>fmt(v.peak_c,2)),
                metric("Maximum ramp MW/h",v=>fmt(v.ramp_mw_h)),
                metric("Negative flexibility magnitude MWh",v=>fmt(v.rebound_mwh)),
                metric("AC vs linear max error pu",v=>fmt(v.ac.linear_voltage_error_pu,5)),
                metric("New LP status",v=>v.solver?.status||"Reference"),
                metric("Forecast bounds relaxed · days",v=>fmt(v.solver?.relaxed_days)),
                metric("Forecast delivery MWh",v=>fmt(v.solver?.forecast_delivery_mwh)),
                metric("Replay corrections · hours",v=>fmt(v.solver?.corrected_hours)),
                metric("Absolute revisions MWh",v=>fmt(v.solver?.absolute_revision_mwh))
            ])}</details>`;
    }

    function sizes(r){
        const cases=[...r.development,r.held_out];
        const name=v=>v.year+" · "+fmt(v.kw)+" kW";
        return `<h4>Historical screen · ${pct(r.inputs.reliability)} full calls</h4>
            <p class="${r.supported_kw?"mo-good":"mo-bad"}">${r.supported_kw?"Passed at "+fmt(r.supported_kw)+" kW":"No validated candidate"}</p>
            <p>${r.selected_kw?"Development selection · "+fmt(r.selected_kw)+" kW.":"No size passed both development years. The smallest is replayed for diagnosis only."}
            The final row is the 2023 retrospective check. Each test requires the target in every tested year and no AC violations throughout that year. No guaranteed firm capacity.</p>
            ${table(["Year · candidate","Energy %","Full calls","Event reliability","AC violation h","Joint test"],cases.map(v=>[
                name(v),pct(v.energy_fraction),v.full+"/"+v.events,pct(v.full_fraction),v.ac.violation_hours,v.passes?"Pass":"Fail"]))}
            <h4>Shortfalls per call · kWh</h4>
            ${table(["Year · candidate","Mean","p95","Worst","Minimum kW","Minimum kWh"],cases.map(v=>[
                name(v),...[v.mean_shortfall_kwh,v.p95_shortfall_kwh,v.worst_shortfall_kwh,v.minimum_hour_kw,v.minimum_event_kwh].map(x=>fmt(x,2))]))}
            <h4>Full delivery frequency by calendar quarter</h4>
            ${table(["Year · candidate","Jan–Mar","Apr–Jun","Jul–Sep","Oct–Dec"],cases.map(v=>[
                name(v),...v.quarters.map(q=>pct(q.fraction)+" · "+q.full+"/"+q.events)]))}`;
    }

    const cancel=study(host,"Multi-objective optimization · network & contracts",mode,controls,build,(out,r)=>{
        const e=r.inputs.event;
        out.innerHTML=`<div class="mo-toolbar"><strong>${fmt(e.contracted_kw)} kW reference · ${e.start}–${e.end} IST</strong>
            <button type="button" class="vpp-btn" data-mo-csv>Export study CSV</button></div>
            ${r.status==="no_participants"?"<p>No storage participants. Choose a positive battery population to compare controllers.</p>":r.development?sizes(r):compare(r)}
            <p>${r.basis}</p>`;
        csv(out,r);
    });
    const form=host.querySelector("form");
    function sync(){
        const sizing=mode(form)==="contracts";
        form.querySelector("[data-trials]").hidden=!sizing;
        form.querySelectorAll("[data-trials] input").forEach(el=>el.disabled=!sizing);
        form.elements.mo_forecast.disabled=sizing;
    }
    form.elements.mo_mode.addEventListener("change",sync);
    sync();
    return cancel;
};
