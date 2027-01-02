
(() => {
    "use strict";

    const modules = [
        {
            id: "overview",
            icon: "◫",
            name: "Overview",
            desc: "Platform overview and research highlights.",
            ready: true
        },
        {
            id: "planner",
            icon: "⌖",
            name: "Geo-Planner",
            desc: "Climate-specific sizing, hardware selection and site economics.",
            ready: true
        },
        {
            id: "climate",
            ready: true,
            icon: "◎",
            name: "Climate Intelligence",
            desc: "Explore eleven Indian climate anchor cities, weather and regional risks."
        },
        {
            id: "twin",
            ready: true,
            icon: "ϟ",
            name: "Digital Twin",
            desc: "Hourly solar, load, SOC, battery temperature and energy dispatch."
        },
        {
            id: "vpp",
            ready: true,
            icon: "⌘",
            name: "Grid & VPP",
            desc: "Coordinated battery fleets, evening peak relief and feeder resilience."
        },
        {
            id: "finance",
            ready: true,
            icon: "₹",
            name: "Financial Lab",
            desc: "Battery-only economics, policy sensitivity and investment viability."
        },
        {
            id: "campus", icon: "▥", name: "Campus Intelligence", ready: true,
            desc: "Compare schedules, solar and storage across a campus."
        },
        {
            id: "rating",
            icon: "◇",
            name: "Geo-Rating",
            desc: "Explainable climate suitability and battery performance scoring."
        },
        {
            id: "passport",
            icon: "▣",
            name: "Battery Passport",
            desc: "Battery lifecycle records, health and dispatch telemetry."
        },
        {
            id: "bpcl",
            icon: "↯",
            name: "EV Energy Hub",
            desc: "Solar-storage optimization for commercial sites and EV charging."
        },
        {
            id: "evidence", icon: "§", name: "Research & Evidence", ready:true, desc:"Trace assumptions, sources and reproducible results."
        },
        {
            id: "validation",
            icon: "✓",
            name: "Model Validation",
            desc: "Physics assumptions, surrogate fidelity and experimental validation."
        }
    ];

    modules.push({id:"documentation",name:"Documentation",icon:"≡",ready:true});
    function initDashboard() {
        if (document.getElementById("gs-v4-root")) return;

        const originalNodes = Array.from(document.body.childNodes)
            .filter(node => !(
                node.nodeType === 1 &&
                ["SCRIPT", "STYLE", "LINK"].includes(node.tagName)
            ));

        const legacy = document.createElement("div");
        legacy.id = "gs-legacy-workspace";

        originalNodes.forEach(node => legacy.appendChild(node));

        const root = document.createElement("div");
        root.id = "gs-v4-root";

        root.innerHTML = `
            <aside class="gs-sidebar" id="gs-sidebar">
                <div class="gs-brand">GEO-SMART <span>BESS</span></div>
                <nav aria-label="Dashboard navigation">
                  ${Object.entries({
                    Workspace:["overview","planner","campus"],
                    "Engineering tools":["climate","twin","vpp","finance"],
                    Research:["evidence","documentation","validation"],
                    "Additional tools · roadmap":["rating","passport","bpcl"]
                  }).map(([group,ids])=>`<div class="gs-nav-label">${group}</div>
                    ${ids.map(id=>modules.find(m=>m.id===id)).map(m=>`
                      <button class="gs-nav-button" data-gs-route="${m.id}">
                        <span aria-hidden="true" class="gs-nav-icon">${m.icon}</span>${m.name}
                      </button>`).join("")}`).join("")}
                </nav>
                <div class="gs-sidebar-footer">
                    Developed by Team Strategos<br>Shubham · Devansh Parashar
                </div>
            </aside>

            <main class="gs-workspace">
                <header class="gs-topbar">
                    <button type="button"
                        class="gs-mobile-toggle"
                        id="gs-mobile-toggle"
                        aria-label="Toggle navigation" aria-controls="gs-sidebar"
                        aria-expanded="false">☰</button>

                    <div class="gs-topbar-title"
                        id="gs-page-title" tabindex="-1" role="heading" aria-level="1">Overview</div>

                    <button type="button" class="gs-api" aria-live="polite" title="Check live API availability">Check API</button>
                    <button hidden type="button" id="metric-source" aria-haspopup="dialog">Sources</button>
                </header>
                <section class="gs-page" id="gs-overview">
                  <div class="welcome471">
                    <h1>Find the right energy solution for your location.</h1>
                    <p>Compare local climate, electricity demand and solar technologies to see when battery storage pays off over the system’s lifetime.</p>
                    <div class="actions471">
                      <button class="primary471" data-gs-route="planner">Plan a solar and battery system</button>
                      <button data-gs-route="campus">Optimise campus energy consumption</button>
                    </div>
                  </div>
                  <h2>Explore a demonstration</h2>
                  <p>Saved simulations · Each chart shows a day of grid purchases on its own scale.</p>
                  <div class="demos471"><a class="demo471" href="#campus/iitgn/flow"><strong>IIT Gandhinagar</strong><span>Shared campus grid</span>
   <svg viewBox="0 0 230 60" role="img" aria-label="Simulated grid imports on 10 January 2025. Daily maximum 2,439 kilowatts"><polygon points="0,60 0,40.8 10,40.7 20,40.7 30,40.4 40,40.4 50,40.6 60,36.9 70,37.0 80,29.5 90,26.0 100,26.6 110,25.9 120,24.8 130,16.2 140,14.9 150,15.7 160,13.9 170,5.0 180,14.2 190,32.2 200,33.9 210,35.8 220,40.8 230,39.5 230,60" fill="#e4f3f0"/><polyline points="0,40.8 10,40.7 20,40.7 30,40.4 40,40.4 50,40.6 60,36.9 70,37.0 80,29.5 90,26.0 100,26.6 110,25.9 120,24.8 130,16.2 140,14.9 150,15.7 160,13.9 170,5.0 180,14.2 190,32.2 200,33.9 210,35.8 220,40.8 230,39.5" stroke="#067568" stroke-width="2" fill="none"/></svg>
   <span>View energy flow →</span></a><a class="demo471" href="#campus/north/flow"><strong>DU North Campus</strong><span>Nine separate accounts</span>
   <svg viewBox="0 0 230 60" role="img" aria-label="Simulated grid imports on 10 January 2025. Daily maximum 1,315 kilowatts"><polygon points="0,60 0,38.3 10,38.2 20,38.1 30,38.0 40,38.0 50,38.0 60,31.6 70,31.5 80,9.6 90,6.3 100,10.7 110,16.5 120,18.7 130,18.7 140,18.0 150,16.5 160,14.4 170,5.0 180,17.0 190,28.4 200,27.6 210,31.0 220,38.4 230,37.1 230,60" fill="#e4f3f0"/><polyline points="0,38.3 10,38.2 20,38.1 30,38.0 40,38.0 50,38.0 60,31.6 70,31.5 80,9.6 90,6.3 100,10.7 110,16.5 120,18.7 130,18.7 140,18.0 150,16.5 160,14.4 170,5.0 180,17.0 190,28.4 200,27.6 210,31.0 220,38.4 230,37.1" stroke="#067568" stroke-width="2" fill="none"/></svg>
   <span>View energy flow →</span></a><a class="demo471" href="#campus/building/flow"><strong>Faculty of Technology, DU</strong><span>Single-building pilot</span>
   <svg viewBox="0 0 230 60" role="img" aria-label="Simulated grid imports on 10 January 2025. Daily maximum 109 kilowatts"><polygon points="0,60 0,45.8 10,45.8 20,45.8 30,45.8 40,45.7 50,45.7 60,45.7 70,45.7 80,20.5 90,5.0 100,7.4 110,10.7 120,11.9 130,11.9 140,11.9 150,11.9 160,11.9 170,9.5 180,18.6 190,35.8 200,34.3 210,45.8 220,45.8 230,45.8 230,60" fill="#e4f3f0"/><polyline points="0,45.8 10,45.8 20,45.8 30,45.8 40,45.7 50,45.7 60,45.7 70,45.7 80,20.5 90,5.0 100,7.4 110,10.7 120,11.9 130,11.9 140,11.9 150,11.9 160,11.9 170,9.5 180,18.6 190,35.8 200,34.3 210,45.8 220,45.8 230,45.8" stroke="#067568" stroke-width="2" fill="none"/></svg>
   <span>View energy flow →</span></a></div>
                  <details class="archive471"><summary>Demonstration archive</summary>
                    <div class="gs-links"><a href="./plant/?demo=iitgn">IITGN</a><a href="./plant/?demo=north">DU North</a><a href="./plant/?demo=fot">Legacy Delhi</a><a href="./plant/replay.html">Residential Twin</a><a href="./plant/replay.html?fleet">Residential VPP</a></div>
                  </details>
                </section>
                <section class="gs-page gs-placeholder"
                    id="gs-module-page" hidden></section>

                <div id="gs-planner-container"></div>
            </main>
        `;

        document.body.prepend(root);

        document.getElementById("gs-planner-container")
            .appendChild(legacy);

        const check = root.querySelector(".gs-api");
        check.onclick = async () => {
            check.disabled = true;
            check.textContent = "Checking…";
            try {
                const response = await apiFetch("/health", {}, 1);
                if (!response.ok || (await response.json()).status !== "ok") throw Error();
                check.textContent = "API online";
            } catch {
                check.textContent = "Retry API";
            } finally {
                check.disabled = false;
                check.title = "Last check " + new Date().toLocaleTimeString() + " · Check again";
            }
        };

        const sidebar = document.getElementById("gs-sidebar");
        const overview = document.getElementById("gs-overview");
        const modulePage = document.getElementById("gs-module-page");
        const mobileToggle = document.getElementById("gs-mobile-toggle");

        const narrow = matchMedia("(max-width: 760px)");
        function menu(open) {
            sidebar.classList.toggle("gs-open", open);
            sidebar.inert = narrow.matches && !open;
            mobileToggle.setAttribute("aria-expanded", String(open));
        }
        function syncMenu() {
            if (narrow.matches && sidebar.contains(document.activeElement)) mobileToggle.focus();
            menu(false);
        }
        narrow.addEventListener("change", syncMenu);
        syncMenu();

        const assets = {
            evidence: ["evidence"],
            climate: ["climate-v4"], twin: ["twin-v4"], campus: ["campus"],
            finance: ["multi-v42", "studies-v41", "finance-v4"],
            vpp: ["multi-v42", "studies-v41", "vpp-v4"]
        };
        const scripts = new Map();
        function load(name) {
            if (!scripts.has(name)) scripts.set(name, new Promise((resolve,reject) => {
                const script = document.createElement("script");
                script.src = "./js/" + name + ".js?v=471";
                script.onload = resolve;
                script.onerror = () => { scripts.delete(name); script.remove(); reject(); };
                document.head.append(script);
            }));
            return scripts.get(name);
        }
        let revision = 0, internalRoute;
        async function navigate(id, focus = true, historyMode = "push") {
            if (!modules.some(m=>m.id===id)) id="overview";
            if(historyMode==="push" && location.hash!=="#"+id)
                { internalRoute="#"+id; location.hash=id; }
            const module = modules.find(m => m.id === id);
            if (!module) return;

            overview.hidden = id !== "overview";
            legacy.hidden = id !== "planner";
            modulePage.hidden = ["overview", "planner"].includes(id);

            document.getElementById("gs-page-title").textContent =
                module.name;

            root.querySelectorAll(".gs-nav-button").forEach(btn => {
                const active = btn.dataset.gsRoute === id;
                btn.classList.toggle("active", active);

                if (active) {
                    btn.setAttribute("aria-current", "page");
                } else {
                    btn.removeAttribute("aria-current");
                }
            });

            modulePage._climateToken = null;
            window.GeoSmartCampus?.unmount();
            window.GeoSmartFinance?.unmount();
            if (window.GeoSmartTwin) {
                window.GeoSmartTwin.unmount();
            }



            if (window.GeoSmartVPP) {
                window.GeoSmartVPP.unmount();
            }

            menu(false);
            if (focus) document.getElementById("gs-page-title").focus({preventScroll:true});

            window.scrollTo(0, 0);

            const current = ++revision;
            const action=document.getElementById("metric-source");
            action.hidden=!["planner","climate","twin","finance","vpp","campus"].includes(id);
            action.onclick=async()=>{
                try {await load("evidence"); if(revision===current) window.Evidence.panel(id);}
                catch {action.textContent="Retry evidence";}
            };
            if (assets[id]) {
                modulePage.innerHTML = '<p role="status">Loading workspace…</p>';
                try {
                    await Promise.all(assets[id].map(load));
                } catch {
                    if (current === revision)
                        modulePage.innerHTML = `<p role="alert">Workspace unavailable. Check your connection.</p><button data-gs-route="${id}">Retry</button>`;
                    return;
                }
                if (current !== revision) return;
            }
            if(id==="documentation"){
              modulePage.innerHTML=`<section class="sheet471"><h2>Documentation</h2>
              <p>Methods, model boundaries and reproducible studies.</p>
              <div class="gs-links">${Object.entries({"METHODOLOGY.md":"Methods","docs/EQUATIONS.md":"Twin equations","docs/FINANCE.md":"Financial assumptions","reports/v4_7/README.md":"Campus study","VALIDATION.md":"Validation","REPRODUCIBILITY.md":"Reproduction"}).map(([path,name])=>`<a href="https://github.com/shubhamFoT/Geo-Smart-BESS/blob/main/${path}">${name}</a>`).join("")}</div></section>`;
            } else if (id === "evidence") { window.Evidence.mount(modulePage); } else if (id === "campus") {
                window.GeoSmartCampus.mount(modulePage);
            } else if (id === "finance" && window.GeoSmartFinance) {
                window.GeoSmartFinance.mount(modulePage);
            } else if (id === "vpp" && window.GeoSmartVPP) {
                window.GeoSmartVPP.mount(modulePage);
            } else if (id === "twin" && window.GeoSmartTwin) {
                window.GeoSmartTwin.mount(modulePage);
            } else if (id === "climate" && window.GeoSmartClimate) {
                window.GeoSmartClimate.mount(modulePage);
            } else if (!modulePage.hidden) {
                modulePage.innerHTML = `
                    <div class="gs-card">
                        <div class="gs-module-icon">${module.icon}</div>
                        <h2>${module.name}</h2>
                        <p>${module.desc}</p>
                        <div class="gs-module-status">
                            Future concept
                        </div>
                        <p>
                            This workspace is reserved for the next
                            implementation phase. No operational data
                            or validated results are claimed here.
                        </p>
                        <button type="button"
                            class="gs-primary"
                            data-gs-route="evidence">
                            Open Research &amp; Evidence
                        </button>
                    </div>
                `;
            }

            if (id === "planner") {
                openPlanner();
                requestAnimationFrame(() => {
                    window.dispatchEvent(new Event("resize"));
                });
            }
        }

        root.addEventListener("click", event => {
            const btn = event.target.closest("[data-gs-route]");
            if (btn) navigate(btn.dataset.gsRoute);
        });

        mobileToggle.addEventListener("click", () => {
            const open = !sidebar.classList.contains("gs-open");
            menu(open);
            if (open) sidebar.querySelector('[aria-current="page"]').focus();
        });
        root.addEventListener("keydown", event => {
            if (event.key === "Escape" && sidebar.classList.contains("gs-open")) {
                menu(false);
                mobileToggle.focus();
            }
        });
        root.addEventListener("focusin", event => {
            if (narrow.matches && !sidebar.contains(event.target) && event.target !== mobileToggle) menu(false);
        });
        root.addEventListener("pointerdown", event => {
            if (!sidebar.contains(event.target) && event.target !== mobileToggle) menu(false);
        });

        window.GeoSmartV4 = { navigate, modules };

        function restore(focus) {
            const path=location.hash.slice(1)||new URLSearchParams(location.search).get("workspace")||"overview";
            const [id, ...parts]=path.split("/");
            const valid=modules.some(m=>m.id===id) && (!parts.length ||
              (id==="campus" && /^(iitgn|north|building|pune|mumbai|kochi|jaipur)(\/([1-8]|flow|strategy|describe|live))?$/.test(parts.join("/"))) ||
              (id==="climate" && parts.length===1 && Object.hasOwn(ZONES_BY_CITY,parts[0])) ||
              (id==="finance" && /^[0-5]$/.test(parts.join("/"))) ||
              (id==="evidence" && /^[0-4]$/.test(parts.join("/"))));
            if(!valid || !location.hash) history.replaceState(null,"","#"+(valid?path:"overview"));
            navigate(valid?id:"overview",focus,"restore");
        }
        window.addEventListener("hashchange",()=>{
            const handled=location.hash===internalRoute;
            internalRoute=null;
            if(!handled) restore(true);
        });
        restore(false);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initDashboard);
    } else {
        initDashboard();
    }
})();
