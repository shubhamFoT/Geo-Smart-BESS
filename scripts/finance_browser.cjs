// npm install --no-save playwright@1.56.1 && npx playwright install chromium
const {chromium}=require("playwright");
const fs=require("node:fs");
const assert=require("node:assert/strict");
const url=process.env.LAB_URL||"http://127.0.0.1:8077/";
const dir=process.env.LAB_SHOTS;
const money=v=>(v<0?"−":"")+"₹"+Math.abs(v).toLocaleString("en-IN",{maximumFractionDigits:2});
const start=Date.now();
let passed=0;
function check(x,name){
    assert.ok(x,name);
    console.log(++passed,name);
}
async function test(browser){
    const page=await browser.newPage({viewport:{width:1480,height:1050}});
    page.setDefaultTimeout(35000);
    const errors=[];
    page.on("pageerror",e=>{errors.push(e.message);console.error(e.message);});
    page.on("console",m=>{
        if(m.type()==="error" && !m.text().includes("503") && !m.text().includes("422")){
            errors.push(m.text());console.error(m.text());
        }
    });
    const $=s=>page.locator(s), input=n=>$('[name="'+n+'"]');
    const tab=i=>$('[data-tab="'+i+'"]').click();
    const nav=id=>$('.gs-nav-button[data-gs-route="'+id+'"]').click();
    const output=()=>$("#fl-output").innerText();
    const shot=async name=>{
        if(dir){
            fs.mkdirSync(dir,{recursive:true});
            await page.screenshot({path:dir+"/"+name+".png",fullPage:true});
        }
    };
    const response=(path,action)=>Promise.all([page.waitForResponse(r=>r.url().endsWith("/finance/"+path)
        && r.request().method()!=="OPTIONS",{timeout:150000}),action()]).then(([r])=>r.json());
    const run=()=>$(".fl-primary").click();
    const loaded=()=>$("#fl-npv").waitFor({timeout:150000});
    try{
        await page.goto(url);
        const r=await response("evaluate",()=>nav("finance"));
        await loaded();
        const b=r.incremental_battery;
        check(b.npv_inr<0 && await $("#fl-npv").innerText()===money(b.npv_inr),"negative incremental KPI matches API");
        check((await output()).includes(money(r.solar_plus_battery.npv_inr)),"combined NPV matches");
        await shot("site");
        const [file]=await Promise.all([page.waitForEvent("download"),$('[data-export="flows"]').click()]);
        const [head,...rows]=fs.readFileSync(await file.path(),"utf8").split("\r\n");
        const col=head.split(",").indexOf("battery_cashflow_inr");
        check(rows.length===r.cashflows.length && rows.every((line,i)=>Number(line.split(",")[col])===r.cashflows[i].battery_cashflow_inr),"CSV precision and rows");
        await tab(1);
        check(await $(".fl svg path").count()===3,"three cash flow series");
        assert.deepEqual(await $("[data-replacement]").evaluateAll(nodes=>nodes.map(n=>+n.dataset.replacement)),b.replacement_years);
        check(b.replacement_count>0,"replacement markers");
        await input("flow").selectOption("0");
        await input("inspect").fill("3");
        check((await $("#fl-readout").innerText()).includes(money(r.cashflows[3].battery_cashflow_inr)),"year inspection");
        await shot("cash-flow");
        const limits=await response("break-even",()=>tab(2));
        await $(".fl-heat").waitFor();
        check((await output()).includes(limits.thresholds.additional_support_inr.value.toLocaleString("en-IN",{maximumFractionDigits:4})),"support threshold");
        const curve=await response("sensitivity",()=>input("axis").selectOption("discount_rate"));
        await $(".fl-heat").waitFor();
        check(curve.axes[0]==="discount_rate" && (await output()).includes(money(curve.points[2].npv_inr)),"sensitivity change");
        const grid=await response("surface",()=>input("surface").selectOption("B"));
        await $('[data-point="12"]').click();
        check(grid.axes[0]==="pack_mult" && (await $("#fl-point").innerText()).includes(money(grid.points[12].npv_inr)),"surface cell");
        await shot("sensitivity");
        await tab(3);
        await input("economics.loan_rate").fill("0");
        const loan=await response("evaluate",run);
        await input("project").waitFor();
        check((await output()).includes(money(loan.solar_plus_battery.monthly_emi_inr)),"zero-interest debt service");
        await tab(4);
        await input("terms.energy_inr_kwh").fill("1.6");
        const fleet=await response("vpp/economics",run);
        await $(".fl-stats").first().waitFor();
        const content=await output();
        check(["households","investment","aggregator","utility","consolidated"].every(k=>content.includes(money(fleet.npv[k]))),"all stakeholder NPVs");
        check(fleet.npv.households!==fleet.npv.investment && content.includes("No feasible payment"),"joining vs buying and infeasible split");
        await shot("fleet");
        await tab(0);
        await input("site.monthly_kwh").fill("-5");
        await run();
        check(await input("site.monthly_kwh").evaluate(e=>!e.validity.valid && e.validationMessage.length>0),"invalid load feedback");
        await input("site.monthly_kwh").fill("510");
        await input("site.batt_kwh").fill("0");
        await run();await loaded();
        check(await $("#fl-npv").innerText()==="₹0" && (await output()).includes("—"),"zero storage and undefined metrics");
        if(!process.env.LAB_URL){
            await page.route("**/finance/evaluate",route=>route.fulfill({status:503,json:{detail:"Test busy"}}),{times:1});
            await run();
            await $("[data-retry]").waitFor();
            check((await $(".fl-status").innerText()).includes("Test busy"),"server failure");
            await $("[data-retry]").click(); await loaded();
            check(await $("#fl-npv").innerText()==="₹0","retry");
            let release;
            const hold=new Promise(resolve=>{release=resolve;});
            await page.route("**/finance/evaluate",async route=>{
                await hold;
                await route.fulfill({json:r}).catch(()=>{});
            },{times:1});
            await input("site.batt_kwh").fill("5.12");
            await Promise.all([page.waitForRequest("**/finance/evaluate"),run()]);
            await input("site.batt_kwh").fill("0"); await run(); await loaded();
            release();
            await page.waitForTimeout(300);
            check(await $("#fl-npv").innerText()==="₹0","late response ignored");
        }
        await tab(5);
        check((await output()).includes("experimental calibration"),"limitations");
        await nav("climate");
        await $("#gs-climate-city").selectOption("leh");
        check(await $(".fl").count()===0 && await $("#gs-climate-city").inputValue()==="leh","unmounted and climate changed");
        await nav("twin");
        await $("#tw-run").click(); await $("#tw-results").waitFor({timeout:120000});
        check(true,"Digital Twin day");
        await nav("vpp");
        await $("#vpp-day").click(); await $("#vpp-results").waitFor({timeout:120000});
        check(true,"Grid & VPP day");
        await nav("planner");
        const rec=page.waitForResponse(r=>r.url().endsWith("/recommend") && r.request().method()==="POST",{timeout:120000});
        await $("#runBtn").click();
        check((await rec).ok(),"Geo-Planner recommendation");
        await nav("finance");await loaded();
        for(const width of [820,390]){
            await page.setViewportSize({width,height:844});
            check(await $(".fl").evaluate(el=>el.scrollWidth<=el.clientWidth+1),"layout "+width);
        }
        await page.waitForFunction(()=>document.querySelector(".gs-sidebar").getBoundingClientRect().right<=0);
        await $("#gs-mobile-toggle").click();
        await nav("finance");
        await loaded();
        await page.waitForFunction(()=>document.querySelector(".gs-sidebar").getBoundingClientRect().right<=0);
        await shot("mobile");
        await $("[data-edit]").click();
        await input("site.sector").selectOption("industry");
        await input("site.city").selectOption("mumbai");
        await input("site.year").selectOption("2024");
        await input("site.panel_key").selectOption("topcon_bifacial");
        await $("#fl-input summary").first().click();
        await input("site.seed").fill("77");
        const industrial=await response("evaluate",run);
        await loaded();
        check(industrial.incremental_battery.npv_inr>0 && await $("#fl-npv").innerText()===money(industrial.incremental_battery.npv_inr),"mobile industrial valuation");
        await tab(1);
        await input("flow").selectOption("1");
        check((await $(".fl svg").count())===1,"mobile chart controls");
        check(errors.length===0,"no unexpected console errors");
        console.log("Elapsed seconds",(Date.now()-start)/1000);
    }catch(e){
        console.error((await $("body").innerText()).slice(-900));
        await shot("failure");
        throw e;
    }
}
(async()=>{
    const browser=await chromium.launch();
    try{await test(browser);}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
