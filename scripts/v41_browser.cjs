// Real API checks. Only the local error and delay scenarios intercept requests.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const engine=process.env.BROWSER||"chromium";
const url=process.env.LAB_URL||"http://127.0.0.1:8077/";
const dir=process.env.LAB_SHOTS;
const start=Date.now();
let passed=0;
function check(value,name){
    assert.ok(value,name);
    console.log(++passed,name);
}

async function test(browser){
    const page=await browser.newPage({viewport:{width:1440,height:1024}});
    page.setDefaultTimeout(30000);
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    const $=s=>page.locator(s);
    const nav=id=>$('.gs-nav-button[data-gs-route="'+id+'"]').click();
    const run=key=>$(key+" .primary").click();
    const status=key=>$(key+" [role=status]");
    const open=key=>$(key+" .study>summary").click();
    const layout=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1);
    const shot=async(name,box)=>{
        if(!dir)return;
        fs.mkdirSync(dir,{recursive:true});
        await page.waitForFunction(()=>innerWidth>760 || document.querySelector(".gs-sidebar").getBoundingClientRect().right<=1);
        await $(box).screenshot({animations:"disabled",path:dir+"/"+engine+"-"+name+".png"});
    };
    async function study(key){
        const response=page.waitForResponse(r=>/\/jobs\/[^/]+\/result$/.test(r.url()),{timeout:250000});
        await run(key);
        await status(key).filter({hasText:/completed|running|queued|retry/i}).waitFor({timeout:100000});
        await status(key).filter({hasText:/completed|retry/i}).waitFor({timeout:240000});
        const info=await status(key).innerText();
        check(info.startsWith("completed"),key+" progress "+info);
        const data=await (await response).json();
        await $(key+" .study-output table").first().waitFor({state:"attached"});
        return data;
    }
    try{
        await page.goto(url);
        await nav("vpp");
        await open("[data-grid]");
        const grid="[data-grid]";
        if(!process.env.LAB_URL){
            await page.route("**/jobs",route=>route.fulfill({status:503,json:{detail:"Test busy"}}),{times:1});
            await run(grid);
            await status(grid).filter({hasText:"Test busy"}).waitFor();
            check((await status(grid).innerText()).includes("retry"),"recoverable busy message");
            let release;
            const delay=new Promise(done=>{release=done;});
            await page.route("**/jobs",async route=>{
                await delay;
                await route.fulfill({status:503,json:{detail:"Stale response"}}).catch(()=>{});
            },{times:1});
            await Promise.all([page.waitForRequest("**/jobs"),run(grid)]);
            await $(grid+" [data-stop]").click();
            release();
            await page.waitForTimeout(300);
            check(await status(grid).innerText()==="Cancelled","late response after cancellation ignored");
        }
        const result=await study(grid);
        check(result.rows.length===24 && result.rows.every(r=>Object.values(r.scenarios).length===4 &&
            Object.values(r.scenarios).every(s=>s.converged && s.residual_mva<1e-6)),"96 balanced snapshots");
        await $('[name="snapshot"]').selectOption("20");
        await $('[data-node="4"]').click();
        const sample=result.rows[20].scenarios.coordinated;
        check(await $('[name="bus"]').inputValue()==="4" && await $(".study-values circle").count()===24,"interactive bus and hourly chart");
        check((await $(".study-values").innerText()).includes(sample.grid_mw.toLocaleString("en-IN",{maximumFractionDigits:3})),"grid MW matches selected hour");
        await shot("network",grid);
        await page.setViewportSize({width:820,height:1060});
        check(await layout(),"tablet grid fits");
        await page.setViewportSize({width:390,height:844});
        check(await layout(),"mobile grid fits");
        await shot("mobile",grid);
        await page.setViewportSize({width:1440,height:1024});
        await nav("finance");
        await $("#fl-npv").waitFor({timeout:150000});
        const [file]=await Promise.all([page.waitForEvent("download"),$('[data-export="flows"]').click()]);
        check(fs.readFileSync(await file.path(),"utf8").includes("battery_cashflow_inr"),"cash flow export");
        await $('[data-tab="4"]').click();
        await $('[name="terms.energy_inr_kwh"]').fill("1.6");
        const plan="[data-plan]", stress="[data-stress]";
        await open(plan);
        const data=await study(plan);
        const {original:a,optimized:b}=data;
        console.log("MWh",a.service.eligible_kwh/1000,b.service.eligible_kwh/1000,"NPV",b.npv.households);
        check(Math.abs(a.service.eligible_kwh-2826591.1863)<.1 && Math.abs(b.service.eligible_kwh/1000-6628.08)<.01,
            "historical and combined forecast deliveries");
        check((await $(plan).innerText()).includes(b.npv.households.toLocaleString("en-IN",{maximumFractionDigits:0})) &&
            b.ratings.length===2 && b.npv.investment!==b.npv.households,"optimized customer settlement and ratings");
        await shot("service",plan);
        await open(stress);
        const stressData=await study(stress);
        const c=stressData.cases;
        check(c.milder.life_yr>c.nominal.life_yr && c.nominal.life_yr>c.harsher.life_yr &&
            (await $(stress).innerText()).includes(c.harsher.life_yr.toFixed(2)),"uncertainty life estimates match API");
        await page.setViewportSize({width:390,height:844});
        check(await layout(),"mobile financial studies fit");
        await shot("stress",stress);
        await $('[name="scale"]').fill("80");
        check(await $(stress+" table").count()===0,"invalidate changed assumptions");
        assert.deepEqual(errors,[]);
        check(true,"no uncaught page exceptions");
    }catch(e){
        console.error(await $(".study [role=status]").allTextContents(),errors);
        throw e;
    }
}
(async()=>{
    const browser=await require("playwright")[engine].launch({executablePath:process.env.LAB_EXECUTABLE});
    try{await test(browser);}finally{await browser.close();}
    console.log(engine,passed,"passed in",(Date.now()-start)/1000,"s");
})().catch(e=>{console.error(e);process.exitCode=1;});
