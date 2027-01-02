const assert=require("node:assert/strict");
const fs=require("node:fs");
const name=process.env.BROWSER||"chromium";
const root=process.env.LAB_URL||"http://127.0.0.1:8077/";
(async()=>{
  const browser=await require("playwright")[name].launch();
  try{
    for(const width of [1366,820,375]){
      const page=await browser.newPage({viewport:{width,height:900}});
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      await page.route("**/*",route=>/\/(campus|jobs|health|version|metrics)(\/|$)/.test(new URL(route.request().url()).pathname)?route.abort():route.continue());
      await page.goto(root);
      await page.evaluate(()=>GeoSmartV4.navigate("campus"));
      await page.locator("#advanced471").press("Enter");
      const $=selector=>page.locator("#guide47 "+selector);
      const step=async n=>$("nav button").nth(n).press("Enter");
      await $(".stats").first().waitFor();
      for(let i=0;i<8;i++){
        await step(i);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"overflow "+i);
        if(process.env.LAB_SHOTS&&name==="chromium"&&[0,4,6].includes(i)){
          await page.evaluate(()=>scrollTo(0,0));
          await page.screenshot({path:process.env.LAB_SHOTS+"/guide-"+width+"-"+i+".jpg"});
        }
      }
      assert.equal(await $("#exports47 button").count(),3);
      if(width===1366){
        const download=page.waitForEvent("download");
        await $("#exports47 button").first().click();
        const data=JSON.parse(fs.readFileSync(await (await download).path()));
        assert.equal(data.rows.H.peakReduction,0);
        assert.ok(data.citations.some(s=>s.id==="spel"));
      }
      await step(4);
      await $("select[data-field]").last().selectOption("90");
      assert.equal(await $("table").count(),0);
      await step(7);
      assert.equal(await $("#exports47 button").count(),0);
      if(width===820){
        await $("#site47").selectOption("building");
        await $(".stats").first().waitFor();
        await step(3);
        await $("#private47").setInputFiles({name:"zones.json",mimeType:"application/json",
          buffer:Buffer.from(JSON.stringify([{node:0,meter:Array(8760).fill(13.456789)}]))});
        await $("#status47").filter({hasText:"Private draft"}).waitFor();
        await $("#run47").click();
        await $("#status47").filter({hasText:"New browser simulation"}).waitFor({timeout:150000});
        await step(7);
        assert.equal(await $("#exports47 button").count(),0);
        assert.ok(await page.evaluate(()=>![localStorage,sessionStorage].some(x=>JSON.stringify(x).includes("13.456789"))));
      }
      assert.deepEqual(errors,[]);
      await page.close();
      console.log(name,width,"guide passed");
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
