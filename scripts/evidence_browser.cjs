const assert=require("node:assert/strict");
const fs=require("node:fs");
const engine=process.env.BROWSER||"chromium";
const root=process.env.LAB_URL||"http://127.0.0.1:8077/";
(async()=>{
  const browser=await require("playwright")[engine].launch();
  try {
    for(const width of [1366,375]){
      const p=await browser.newPage({viewport:{width,height:900}});
      const errors=[];
      p.on("pageerror",e=>errors.push(e.message));
      p.setDefaultTimeout(30000);
      await p.route("**/*",r=>new URL(r.request().url()).origin===new URL(root).origin?r.continue():r.abort());
      await p.goto(root);
      const go=async id=>{
        if(width===375) await p.locator("#gs-mobile-toggle").press("Enter");
        await p.locator('.gs-nav-button[data-gs-route="'+id+'"]').press("Enter");
      };
      await go("evidence");
      await p.getByText("IIT Gandhinagar",{exact:true}).filter({visible:true}).first().waitFor();
      if(process.env.LAB_SHOTS && width===1366) await p.screenshot({path:process.env.LAB_SHOTS+"/research.png"});
      for(let i=0;i<5;i++){
        const tab=p.locator("#ev-tab-"+i);
        await tab.press("Enter");
        if(i===2){
          await p.locator("#ev-body input").fill("nirf");
          assert(await p.locator(".results a").count()>0);
          await p.locator("#ev-body a[download]").first().click();
        }
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"overflow "+i);
      }
      await go("planner");
      await p.locator("#metric-source").press("Enter");
      await p.locator("dialog article").first().waitFor();
      await p.keyboard.press("Escape");
      assert.equal(await p.locator("dialog").count(),0);
      await p.goto(root+"plant/?demo=iitgn");
      await p.locator("#source46").waitFor();
      await p.locator("#source46").press("Enter");
      await p.locator("dialog article").waitFor();
      await p.keyboard.press("Escape");
      async function download(id){
        const [file]=await Promise.all([p.waitForEvent("download"),p.locator("#"+id).click()]);
        return fs.readFileSync(await file.path(),"utf8");
      }
      const record=JSON.parse(await download("json46"));
      const csv=await download("csv46");
      assert.equal(Object.keys(record.annual).length,10);
      assert(csv.includes(record.scenario) && csv.includes(String(record.annual.D.npv)));
      await p.evaluate(()=>{window.print=()=>{
        window.printCopy=document.querySelector("#printStudy").cloneNode(true);
      };});
      await p.locator("#print46").click();
      await p.waitForFunction(()=>window.printCopy);
      assert(await p.evaluate(id=>window.printCopy.textContent.includes(id),record.scenario));
      if(engine==="chromium" && width===1366){
        await p.evaluate(()=>document.body.append(window.printCopy));
        await p.emulateMedia({media:"print"});
        const pdf=await p.pdf({format:"A4",margin:{top:"12mm",bottom:"12mm",left:"12mm",right:"12mm"}});
        assert(pdf.length>10000);
        if(process.env.LAB_SHOTS)fs.writeFileSync(process.env.LAB_SHOTS+"/annual.pdf",pdf);
        await p.emulateMedia({media:"screen"});
      }
      await p.goto(root+"plant/?demo=building");
      await p.locator("#stats b").first().waitFor({timeout:120000});
      const building=JSON.parse(await download("json46"));
      assert.equal(building.inputs.nodes.length,3);
      assert(!building.inputs.nodes.some(n=>n.kind==="Hostels"));
      assert.deepEqual(errors,[]);
      console.log(engine,width,"passed");
      await p.close();
    }
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
