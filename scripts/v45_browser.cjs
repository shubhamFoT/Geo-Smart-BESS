const assert = require("node:assert/strict");
const engine = process.env.BROWSER || "chromium";
const root = process.env.LAB_URL || "http://127.0.0.1:8077/";
const shots = process.env.LAB_SHOTS;
const pages = {
  overview:"#gs-overview", planner:"#runBtn", climate:".gs-climate-chart",
  twin:"#tw-run", vpp:"#vpp-day", finance:".fl-heading", campus:"#ca-profile",
  rating:".gs-placeholder .gs-module-status", passport:".gs-placeholder .gs-module-status",
  bpcl:".gs-placeholder .gs-module-status", validation:".gs-placeholder .gs-module-status"
};
(async()=>{
  const browser = await require("playwright")[engine].launch({executablePath:process.env.LAB_EXECUTABLE});
  try {
    for (const width of [1366,1440,1024,820,768,390,375]) {
      const page = await browser.newPage({viewport:{width,height:900},colorScheme:"dark",reducedMotion:"reduce"});
      const errors = [];
      page.on("pageerror",e=>errors.push(e.message));
      page.setDefaultTimeout(30000);
      const inspect = async name=>{
        await page.waitForTimeout(150);
        const size = await page.evaluate(()=>document.documentElement.scrollWidth);
        if(shots && engine==="chromium")
          await page.screenshot({path:shots+"/"+name+"-"+width+".jpg",quality:78});
        if(size>width+1) errors.push(name+" overflow "+size);
      };
      await page.goto(root);
      for(const [id,selector] of Object.entries(pages)) {
        if(id!=="overview") {
          if(width<761) await page.locator("#gs-mobile-toggle").press("Enter");
          await page.locator('.gs-nav-button[data-gs-route="'+id+'"]').press("Enter");
          assert(await page.evaluate(()=>document.activeElement.id==="gs-page-title"));
        }
        if(id==="campus"){
          await page.locator("#analyse471").waitFor();
          await page.locator("#advanced471").press("Enter");
          await page.locator("#live471").press("Enter");
        }
        await page.locator(selector).first().waitFor();
        if (id==="finance") await page.locator(".fl-hero, .fl-status [role=alert]").first().waitFor({timeout:90000});
        if (id==="campus") assert.equal(await page.locator("#campus .lead").evaluate(e=>getComputedStyle(e).color),"rgb(15, 39, 64)");
        assert.equal(await page.locator("#gs-page-title").evaluate(e=>getComputedStyle(e).color),"rgb(255, 255, 255)");
        await inspect(id);
        if(id==="planner") {
          assert(await page.locator("#configPanel input:visible, #configPanel select:visible").evaluateAll(els=>els.every(el=>el.labels.length)));
          await page.fill("#monthly_kwh","520");
          assert.equal(await page.innerText("#outputArea"),"");
        }
        if(id==="twin" && width===1366) {
          await page.locator("#tw-run").press("Enter");
          await page.waitForSelector("#tw-results");
          await page.locator("#tw-form [name=monthly_kwh]").fill("520");
          assert(await page.locator("#tw-results").isHidden());
        }
      }
      const api=[];
      await page.route("**/*",route=>{
        const u = new URL(route.request().url());
        if(!u.pathname.startsWith("/plant/") && !u.pathname.startsWith("/css/")) {
          api.push(u.pathname);
          return route.abort();
        }
        return route.continue();
      });
      for(const site of ["iitgn","north","fot","twin","fleet"]) {
        const campus = !["twin","fleet"].includes(site);
        await page.goto(root+"plant/"+(campus?"?demo="+site:"replay.html?"+site));
        await page.waitForSelector("#stats b");
        assert.match(await page.innerText("#status"),/Precomputed demo/);
        await inspect(site==="twin"?"home":site);
        await page.locator("#hour").press("ArrowRight");
        assert.match(await page.innerText("#time"),/13:00/);
        await page.locator("#play").press("Enter");
        await page.waitForFunction(()=>document.querySelector("#hour").value!=="13");
        await page.locator("#play").press("Enter");
        if(campus) {
          await page.selectOption("#mode","A");
          assert.match(await page.innerText("#money"),/Selected case/);
          if (site!=="iitgn") continue;
          await page.fill("#date","2025-01-12");
          await page.locator("#date").press("Tab");
          await page.locator("#status").filter({hasText:/Fresh local/}).waitFor({timeout:120000});
        }
      }
      assert.deepEqual(api.filter(x=>x!=="/favicon.ico"),[]);
      console.log(engine,width,errors);
      assert.deepEqual(errors,[]);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
