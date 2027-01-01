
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
                <div class="gs-brand-sub">
                    Climate-Aware Energy Intelligence
                </div>
                <div class="gs-version">V4.7 · RESEARCH</div>

                <div class="gs-nav-label">WORKSPACE</div>

                <nav aria-label="Dashboard navigation">
                    ${[...modules.filter(m=>m.ready),...modules.filter(m=>!m.ready)].map(m => `
                        ${m.id==="rating"?'<div class="gs-nav-label">ROADMAP</div>':""}
                        <button type="button"
                            class="gs-nav-button"
                            data-gs-route="${m.id}">
                            <span class="gs-nav-icon">${m.icon}</span>
                            ${m.name}
                        </button>
                    `).join("")}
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
                    <div class="gs-model-label">
                        Research prototype · Bench pending
                    </div>
                </header>
                <button hidden type="button" class="ev-action" id="metric-source" aria-haspopup="dialog">Metric evidence</button>

                <section class="gs-page" id="gs-overview">
                    <div class="gs-hero">
                        <div class="gs-eyebrow">
                            Climate-aware energy storage
                        </div>
                        <h1>
                            Rooftops power the noon.<br>
                            Who powers the evening?
                        </h1>
                        <p>
                            An independent climate-aware energy intelligence and battery storage decision-support platform.
                        </p>
                        <button type="button"
                            class="gs-primary"
                            data-gs-route="campus">
                            Explore Campus Intelligence →
                        </button>
                    </div>

                    <section class="gs-card" style="margin:16px 0">
                        <h2>Precomputed demonstrations</h2>
                        <p>Explore simulated results without a live API connection.</p>
                        <div class="gs-links"><a href="./plant/?demo=iitgn">IIT Gandhinagar</a><a href="./plant/?demo=north">DU North Campus</a><a href="./plant/?demo=fot">Legacy Delhi demo</a><a href="./plant/replay.html">Residential Twin</a><a href="./plant/replay.html?fleet">Residential VPP</a></div>
                    </section>
                    <div class="gs-kpi-grid">
                        ${[
                            ["Climate anchor cities", "11",
                             "Indian regional configurations"],
                            ["Dataset scenarios", "5,600",
                             "Simulated physics-twin scenarios"],
                            ["Historical weather", "3 years",
                             "Open-Meteo archive, 2023–2025"],
                            ["Load archetypes", "8",
                             "Residential and commercial profiles"]
                        ].map(k => `
                            <div class="gs-card">
                                <div class="gs-kpi-label">${k[0]}</div>
                                <div class="gs-kpi-value">${k[1]}</div>
                                <div class="gs-kpi-note">${k[2]}</div>
                            </div>
                        `).join("")}
                    </div>

                    <div class="gs-section-heading">
                        Energy intelligence modules
                    </div>

                    <div class="gs-module-grid">
                        ${modules.filter(m => m.ready && m.id !== "overview").map(m => `
                            <button type="button"
                                class="gs-card gs-module-card"
                                data-gs-route="${m.id}">
                                <div class="gs-module-icon">${m.icon}</div>
                                <h3>${m.name}</h3>
                                <p>${m.desc}</p>
                                <div class="gs-module-status">
                                    ${m.ready ? "Available" : "Future concept"}
                                </div>
                            </button>
                        `).join("")}
                    </div>

                    <div class="gs-disclaimer">
                        Research prototype. Model predictions are not
                        experimentally certified battery performance.
                        Proposed incentives and dispatch compensation
                        are scenario assumptions, not guaranteed benefits.
                    </div>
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
                script.src = "./js/" + name + ".js?v=470";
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
            if (id === "evidence") { window.Evidence.mount(modulePage); } else if (id === "campus") {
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
              (id==="campus" && /^(iitgn|north|building|pune|mumbai|kochi|jaipur)(\/[1-8])?$/.test(parts.join("/"))) ||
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
