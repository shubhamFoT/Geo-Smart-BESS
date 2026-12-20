// Real full-year V4.2 studies. Local-only fault injection never changes returned studies.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const engine=process.env.BROWSER||"chromium", live=!!process.env.LAB_URL;
const dir=process.env.LAB_SHOTS;
const start=Date.now();
let passed=0;
function check(value,label){assert.ok(value,label);console.log(++passed,label);}
async function verify(browser){
    const page=await browser.newPage({viewport:{width:1440,height:1080}});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    page.setDefaultTimeout(45000);
    const $=s=>page.locator(s);
    const box=$("[data-multi]");
    const field=k=>box.locator('[name="mo_'+k+'"]');
    const status=box.locator("[role=status]"),output=box.locator(".study-output");
    const nav=key=>$('.gs-nav-button[data-gs-route="'+key+'"]').click();
    const open=()=>box.locator(".study>summary").click();
    const run=()=>box.locator("form .primary").click();
    const layout=()=>output.evaluate(node=>{
        const rect=node.getBoundingClientRect();
        return document.documentElement.scrollWidth<=innerWidth+1 &&
            rect.left>=-1 && rect.right<=innerWidth+1 && node.scrollWidth<=node.clientWidth+1;
    });
    async function shot(name){
        if(!dir)return;
        fs.mkdirSync(dir,{recursive:true});
        await output.screenshot({path:dir+"/"+engine+"-v42-"+name+".png",animations:"disabled"});
    }
    async function submit(){
        const result=page.waitForResponse(r=>r.url().endsWith("/result") && r.request().method()==="GET",{timeout:255000});
        result.catch(()=>{});
        await run();
        await status.filter({hasText:/queued|running|completed|retry/i}).waitFor({timeout:200000});
        await status.filter({hasText:/completed|retry/i}).waitFor({timeout:250000});
        const message=await status.innerText();
        check(message.startsWith("completed"),"job "+message);
        const json=await (await result).json();
        await output.locator("[data-mo-csv]").waitFor();
        return json;
    }
    try{
        await page.goto(process.env.LAB_URL||"http://127.0.0.1:8077/");
        await nav("vpp");
        await open();
        if(!live){
            await page.route("**/jobs",r=>r.fulfill({status:429,json:{detail:"Queue full"}}),{times:1});
            await run();
            await status.filter({hasText:"Queue full"}).waitFor();
            check((await status.innerText()).includes("retry"),"actionable overload");
            let release;
            const pending=new Promise(done=>{release=done;});
            await page.route("**/jobs",async r=>{
                await pending;
                await r.fulfill({status:503,json:{detail:"Delayed"}}).catch(()=>{});
            },{times:1});
            await Promise.all([page.waitForRequest("**/jobs"),run()]);
            await box.locator("[data-stop]").click();
            release();
            await page.waitForTimeout(300);
            check(await status.innerText()==="Cancelled" && !(await output.innerText()),"cancel late response");
        }
        const {strategies:s}=await submit();
        const v=s.multi;
        console.log("Eligible MWh",v.service.eligible_mwh,"AC hours",v.ac.hours,"violations",v.ac.violation_hours);
        const content=await output.innerText();
        check(Math.abs(v.service.eligible_mwh-6639.391)<.01 &&
            content.includes(v.service.eligible_mwh.toLocaleString("en-IN",{maximumFractionDigits:3})),"delivered KPI");
        check(v.service.full===92 && content.includes("92/365") && s.predictive.service.full===74,"full events and comparison");
        check(v.ac.feasible && !s.predictive.ac.feasible && content.includes("Violation") &&
            content.includes(v.ac.min_pu.toFixed(4)),"annual AC evidence");
        check(await output.locator("polyline").count()===5,"five matched profiles");
        check(content.includes("Infeasible") && content.includes(Math.abs(v.npv.households).toLocaleString("en-IN",{maximumFractionDigits:0})),
            "household NPV and infeasible terms");
        const [file]=await Promise.all([page.waitForEvent("download"),output.locator("[data-mo-csv]").click()]);
        const csv=fs.readFileSync(await file.path(),"utf8");
        check(csv.includes('"strategies.multi.service.eligible_mwh","'+v.service.eligible_mwh+'"'),"full precision export");
        await shot("matched");
        await field("mode").selectOption("frontier");
        check(!(await output.innerText()),"input invalidation");
        const front=await submit();
        check(await output.locator("[data-point-name]").count()===Object.keys(front.points).length &&
            front.nondominated.includes("balanced") && !front.nondominated.includes("peak"),"sampled AC-filtered points");
        await page.setViewportSize({width:820,height:1100});
        check(await layout(),"tablet trade-off view");
        await shot("sample");
        await field("mode").selectOption("contracts");
        const trial=await submit();
        const trialText=await output.textContent();
        check(trial.development.length===4 && trial.held_out.year===2023 &&
            trial.supported_kw===null && trialText.includes("No validated candidate"),"no firm offer");
        check(trial.development[0].events===366 && trialText.includes(trial.development[0].full+"/366") && trialText.includes("Jan–Mar"),"seasonal results including leap day");
        await page.setViewportSize({width:390,height:844});
        await page.waitForFunction(()=>document.querySelector(".gs-sidebar").getBoundingClientRect().right<=1);
        check(await layout(),"mobile sizing view");
        await shot("contracts");
        await page.setViewportSize({width:1440,height:1080});
        await nav("finance");
        await $("#fl-npv").waitFor({timeout:160000});
        await $('[data-tab="4"]').click();
        await $('[name="terms.energy_inr_kwh"]').fill("1.6");
        await open();
        const finance=await submit();
        check(finance.strategies.multi.npv.investment===v.npv.investment &&
            (await output.innerText()).includes("Buy and join"),"Financial Lab shares dispatch inputs");
        await nav("twin");
        await $("#tw-run").waitFor();
        check(await box.count()===0,"unmount and Digital Twin navigation");
        assert.deepEqual(errors,[]);
        check(true,"no uncaught exceptions");
    }catch(e){console.error(await status.allTextContents(),errors);throw e;}
}
(async()=>{
    const browser=await require("playwright")[engine].launch({executablePath:process.env.LAB_EXECUTABLE});
    try{await verify(browser);}finally{await browser.close();}
    console.log(engine,passed,"passed in",(Date.now()-start)/1000,"seconds");
})().catch(e=>{console.error(e);process.exitCode=1;});
