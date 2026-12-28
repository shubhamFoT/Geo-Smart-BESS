(() => {
    "use strict";
    const base = (location.hostname.endsWith("github.io") ? "https://geo-smart-bess.onrender.com" : "") + "/jobs";
    const fmt = (x, digits=3) => x==null?"—":x.toLocaleString("en-IN",{maximumFractionDigits:digits});
    const table = (headers,rows) => `<div class="study-scroll" tabindex="0"><table><thead><tr>${headers.map(h=>`<th>${h}</th>`).join("")}</tr></thead>
        <tbody>${rows.map(row=>`<tr>${row.map(x=>`<td>${x}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    const number = (name,label,value,min,max,step=1) => `<label>${label}<input name="${name}" type="number" value="${value}" min="${min}" max="${max}" step="${step}" required></label>`;
    const select = (name,label,values) => `<label>${label}<select name="${name}">${values.map(([v,k])=>`<option value="${v}">${k}</option>`).join("")}</select></label>`;

    function study(host,title,operation,controls,build,render){
        host.innerHTML=`<details class="study"><summary>${title}</summary><form>
            <div class="study-fields">${controls}</div>
            <button class="vpp-btn primary">Run study</button>
            <button class="vpp-btn" type="button" data-stop hidden>Cancel</button>
            <span role="status" aria-live="polite"></span></form><div class="study-output"></div></details>`;
        const form=host.querySelector("form"), out=host.querySelector(".study-output");
        const stop=form.querySelector("[data-stop]"), status=form.querySelector("[role=status]");
        let active;
        const cancel=()=>{
            const current=active;
            active=null;
            if(current){
                current.abort();
                if(current.id) fetch(base+"/"+current.id,{method:"DELETE"}).catch(()=>{});
            }
            stop.hidden=true;
            status.textContent="";
            out.replaceChildren();
        };
        stop.onclick=()=>{cancel();status.textContent="Cancelled";};
        form.oninput=cancel;
        form.onsubmit=async e=>{
            e.preventDefault();
            if(active) return;
            cancel();
            const request=active=new AbortController();
            const timer=setTimeout(()=>request.abort(),250000);
            const get=async (path,opts={})=>{
                const r=await fetch(base+path,{...opts,signal:request.signal,cache:"no-store"});
                if(r.status===404) throw Error("Job expired or server restarted");
                if(r.status===429) throw Error("Queue full. Retry after "+(r.headers.get("Retry-After")||10)+" s");
                if(!r.ok) throw Error((await r.json().catch(()=>({}))).detail || "Server unavailable");
                return r.json();
            };
            try{
                stop.hidden=false;
                status.textContent="Submitting · server startup may take a minute";
                const inputs=build(Object.fromEntries(new FormData(form)));
                const job=await get("",{method:"POST",headers:{"Content-Type":"application/json"},
                    body:JSON.stringify({operation:typeof operation==="function"?operation(form):operation,inputs,timeout_s:220})});
                if(request!==active) return;
                request.id=job.job_id;
                while(true){
                    const state=await get("/"+request.id);
                    if(request!==active) return;
                    status.textContent=[...new Set([state.status,state.stage]),fmt(state.elapsed_s,2)+" s"].join(" · ");
                    if(state.status==="completed") break;
                    if(!["running","queued"].includes(state.status)) throw Error(state.error||state.status);
                    await new Promise(resolve=>setTimeout(resolve,950));
                }
                const data=await get("/"+request.id+"/result");
                if(request===active) render(out,data);
            }catch(error){
                if(request===active) status.textContent=(request.signal.aborted?"Timed out":error.message)+" · Check inputs and retry.";
            }finally{
                clearTimeout(timer);
                if(request===active){stop.hidden=true;active=null;}
            }
        };
        return cancel;
    }

    const modeNames={grid:"Grid only",solar:"Solar",independent:"Independent",coordinated:"Coordinated"};
    function network(out,data){
        const coords=[[45,112],[174,112],[330,50],[526,50],[330,174],[526,174]];
        const options=Object.entries(modeNames);
        out.innerHTML=`<p>${data.basis}. Fixed power-factor loads. PV and storage operate at unity power factor.
            Feeder loads add commercial, industrial and evening EV demand to the residential simulation. This synthetic topology is for screening only.</p>
            <div class="study-fields">${select("snapshot","Inspect hour",data.rows.map((r,i)=>[i,r.time]))}
            ${select("strategy","Operation",options)}${select("bus","Bus",data.buses.map((k,i)=>[i,k]))}</div>
            <div class="study-map"></div><div class="study-values"></div>`;
        const field=k=>out.querySelector("[name="+k+"]");
        field("strategy").value="coordinated";
        field("bus").value="3";
        function draw(){
            const row=data.rows[+field("snapshot").value], bus=+field("bus").value, mode=field("strategy").value;
            const v=row.scenarios[mode];
            const links=data.branches.map(({parent,child})=>{
                const [x,y]=coords[parent],[a,b]=coords[child];
                return `<line x1="${x}" y1="${y}" x2="${a}" y2="${b}" stroke="${v.overloads?.includes(child)?"#ba3a27":"#86a3bf"}" stroke-width="4"/>`;
            }).join("");
            const nodes=data.buses.map((name,i)=>{
                const [x,y]=coords[i];
                return `<g data-node="${i}" style="cursor:pointer" text-anchor="middle" transform="translate(${x} ${y})">
                    <circle r="15" fill="${v.voltage_violations?.includes(i)?"#ba3a27":i===bus?"#1465bb":"#103a54"}"/>
                    <text fill="white" y="5">${i}</text><text y="-23">${name}</text><text y="32">${fmt(v.voltage_pu?.[i],4)} pu</text></g>`;
            }).join("");
            const map=out.querySelector(".study-map");
            map.innerHTML=`<div class="study-scroll"><svg viewBox="0 0 610 225" role="img" aria-label="Synthetic radial topology, select a bus using the bus selector">${links+nodes}</svg></div>`;
            map.onclick=e=>{
                const node=e.target.closest("[data-node]");
                if(node){field("bus").value=node.dataset.node;draw();}
            };
            const trace=data.rows.map(r=>r.scenarios[mode].voltage_pu?.[bus]);
            const levels=trace.filter(Number.isFinite).concat([data.inputs.low_pu,data.inputs.high_pu]);
            const min=Math.min(...levels), max=Math.max(...levels);
            const y=n=>120-(n-min)*96/(max-min);
            const chart=trace.map((n,i)=>n==null?"":`<circle cx="${60+520*i/Math.max(1,trace.length-1)}" cy="${y(n)}" r="${i===+field("snapshot").value?6:3}" fill="#1961a5"><title>${data.rows[i].time} · ${fmt(n,5)} pu</title></circle>`).join("");
            const limits=[data.inputs.low_pu,data.inputs.high_pu].map(n=>`<path d="M55 ${y(n)}H592" stroke="#a53d25" stroke-dasharray="4 3"/><text x="5" y="${y(n)+4}">${n}</text>`).join("");
            out.querySelector(".study-values").innerHTML=`<h4>${data.buses[bus]} · voltage by hour (pu)</h4>
                <div class="study-scroll"><svg viewBox="0 0 610 150" role="img" aria-label="Bus voltage with reference limits">${limits+chart}<text x="55" y="144">${data.rows[0].time}</text><text x="590" y="144" text-anchor="end">${data.rows.at(-1).time}</text></svg></div>
                <details><summary>Hourly voltages</summary>${table(["IST","pu"],trace.map((n,i)=>[data.rows[i].time,fmt(n,6)]))}</details>
                ${table(["Dispatch","Grid MW","MVAr","Loss kW","Reverse","Voltage violations","Overloads"],options.map(([key,label])=>{
                    const r=row.scenarios[key];
                    return r.converged?[label,fmt(r.grid_mw),fmt(r.grid_mvar),fmt(1000*r.loss_mw),r.reverse?"Yes":"No",r.voltage_violations.join(", ")||"None",r.overloads.join(", ")||"None"]:[label,r.reason];
                }))}
                ${v.converged?`<p>Converged in ${v.iterations} sweeps · residual ${v.residual_mva.toExponential(2)} MVA. Red indicates a reference limit violation.</p>
                    ${table(["Branch","MW","MVAr","Loading %","Loss kW"],v.flows.map((f,i)=>[i?"Line "+(i+1):"Transformer 1",fmt(f.mw),fmt(f.mvar),fmt(f.loading_pct,1),fmt(f.loss_mw*1000)]))}`:"Power flow did not converge."}`;
        }
        out.onchange=draw;
        draw();
    }

    function strategy(host,source,financial=false){
        const terms=financial?"":number("start","Call from · IST",20,0,23)+number("end","Until · IST",22,1,24)+
            number("power","Call · kW",10000,1,1000000)+number("fee","Hypothetical ₹/kWh",1.6,0,1000,.01);
        return study(host,"Predictive dispatch & contract sizing","predictive",
            select("forecast","Imperfect inputs",[["combined","Demand + solar"],["demand","Demand"],["solar","Solar"],["perfect","None · oracle"]])+
            number("seed","Forecast seed",23,0,2147483647)+number("target","Target · %",95,50,100,.1)+terms,
            p=>{
                const input=source();
                return {...input,forecast:p.forecast,forecast_seed:+p.seed,reliability:+p.target/100,
                    ...(financial?{}:{event:{start:+p.start,end:+p.end,contracted_kw:+p.power},terms:{energy_inr_kwh:+p.fee}})};
            },
            (out,r)=>{
                const pair=[r.original,r.optimized], labels=["Peak shaving","Service LP"];
                const metric=(label,fn)=>[label,...pair.map(fn)];
                out.innerHTML=`<p>Annual comparison · ${r.inputs.fleet.year} · ${r.inputs.forecast} forecast · ${fmt(r.inputs.event.contracted_kw)} kW request.
                    Forecast net demand error (MAE) ${fmt(r.forecast_mae_kw,1)} kW. Mean energy available at planning ${fmt(r.opening_mean_kwh,1)} kWh.</p>
                    ${table(["Cyclic year",...labels],[
                        metric("Peak MW",a=>fmt(a.comparison.coordinated.peak_import_mw)),
                        metric("Eligible MWh",a=>fmt(a.service.eligible_kwh/1000)),
                        metric("Delivery %",a=>fmt(a.service.performance*100,2)),
                        metric("Full calls",a=>a.service.full_delivery_events+" / "+a.service.event_count),
                        metric("Shortfall MWh",a=>fmt(a.service.shortfall_kwh/1000)),
                        metric("Shortfall charge ₹",a=>fmt(a.annual.penalty,0)),
                        metric("Rebound cost ₹",a=>fmt(a.annual.rebound_cost,0)),
                        ...[["Existing homes","households"],["Buy & join","investment"],["Aggregator","aggregator"],["Utility","utility"],["Consolidated","consolidated"]]
                            .map(([label,k])=>metric(label+" NPV ₹",a=>fmt(a.npv[k],0))),
                        metric("Join feasibility",a=>a.limits.status),
                        metric("Gross interval ₹/yr",a=>a.limits.interval?.map(x=>fmt(x,0)).join(" – ")||"—")
                    ])}
                    <h4>Historical delivery screen · ${fmt(100*r.inputs.reliability)}% target</h4>
                    ${table(["Duration","Screened kW","Mean minimum kW","Full delivery by tested request"],r.optimized.ratings.map(a=>[
                        a.hours+" h",fmt(a.reliable_kw,1),fmt(a.nonfirm_mean_kw,1),a.tested.map(p=>fmt(p.kw,0)+" kW · "+fmt(p.fraction*100,1)+"%").join(" / ")]))}
                    <p>Screening uses the initial-state replay. A dash means no positive rating. This is a historical capacity estimate, never a guaranteed firm offer. Daily optimization prioritizes contracted hours and may increase peak demand. Only combined forecasts with both inputs lagged avoid oracle weather or demand. Financial terms are hypothetical. Network checks are separate from dispatch.</p>`;
            });
    }


    function grid(host,source){
        host.innerHTML='<div data-grid></div><div data-plan></div><div data-multi></div>';
        const cancel=study(host.querySelector("[data-grid]"),"Distribution Grid · balanced AC","distribution",
            number("start","Start hour · IST",0,0,23)+number("hours","Hours",24,1,72)+
            number("low","Minimum pu",.95,.8,.999,.001)+number("high","Maximum pu",1.05,1.001,1.2,.001)+
            number("commercial","Commercial kW",1500,0,5000)+number("industry","Industry kW",2300,0,10000)+number("ev","EV kW",700,0,5000),
            p=>{
                const {day,...fleet}=source();
                return {fleet,day,start_hour:+p.start,hours:+p.hours,low_pu:+p.low,high_pu:+p.high,
                    commercial_kw:+p.commercial,industry_kw:+p.industry,ev_kw:+p.ev};
            },network);
        const cancelPlan=strategy(host.querySelector("[data-plan]"),()=>{
            const {day,...fleet}=source();
            return {fleet};
        });
        const stopMulti=window.GeoMulti(host.querySelector("[data-multi]"),source,false,{study,number,select,table,fmt});
        return ()=>{cancel(); cancelPlan();stopMulti();};
    }
    function commercial(host,source){
        host.innerHTML='<div data-plan></div><div data-stress></div><div data-multi></div>';
        const cancelPlan=strategy(host.querySelector("[data-plan]"),source,true);
        const cancelStress=study(host.querySelector("[data-stress]"),"Battery uncertainty · scenario ranges","uncertainty",
            number("scale","Stress intensity · %",100,1,100)+
            "<p>At 100%, ambient shifts ±2 °C, internal and thermal resistance ±20%, calendar fade ±25%, rated cycles ∓20%, depth of discharge ∓6% and round-trip efficiency ∓3 percentage points.</p>",
            p=>({...source(),severity:+p.scale/100}),
            (out,r)=>{
                const cases=["milder","nominal","harsher"].map(k=>r.cases[k]);
                const row=(name,read,digits=2)=>[name,...cases.map(c=>fmt(read(c),digits))];
                out.innerHTML=`<p>${r.basis}</p>${table(["Metric","Milder","Catalogue","Harsher"],[
                    row("Peak module heat W",c=>c.max_heat_w_per_module),
                    row("Peak pack °C",c=>c.peak_c),row("Mean pack life yr",c=>c.life_yr),
                    row("Eligible MWh",c=>c.eligible_kwh/1000),row("Delivery %",c=>100*c.delivered_fraction),
                    row("Existing owners NPV ₹",c=>c.npv.households,0),row("Buy & join NPV ₹",c=>c.npv.investment,0)
                ])}<p>Each case changes both independent and coordinated operation. Higher additional delivery can coincide with a shorter modelled lifetime. Fleet NPVs use the selected hypothetical terms.</p>`;
            });
        const stopMulti=window.GeoMulti(host.querySelector("[data-multi]"),source,true,{study,number,select,table,fmt});
        return ()=>{cancelPlan(); cancelStress();stopMulti();};
    }

    window.GeoStudies={grid,commercial};
})();
