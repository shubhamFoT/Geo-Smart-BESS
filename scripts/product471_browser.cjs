const assert=require("node:assert/strict");
const engine=process.env.BROWSER||"chromium";
const root=process.env.LAB_URL||"http://127.0.0.1:8077/";
(async()=>{
 const b=await require("playwright")[engine].launch();
 try{
  for(const width of [375,390,768,1024,1440]){
    const p=await b.newPage({viewport:{width,height:900},reducedMotion:"reduce"});
    const errors=[];
    p.on("pageerror",e=>errors.push(e.message));
    p.setDefaultTimeout(18000);
    const $=s=>p.locator(s);
    let checks=0,online=false;
    await p.route("**/health",r=>{
      checks++;
      return online?r.fulfill({json:{status:"ok"}}):r.fulfill({status:503});
    });
    await p.route("**/version",r=>r.fulfill({json:{api_version:"4",model_version:"controlled"}}));
    const check=async view=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),width+" · "+view);
    await p.goto(root);
    await check("overview");
    await $(".gs-api").press("Enter");
    await $("#cloud471 progress").waitFor();
    await $(".demo471").nth(1).press("Enter");
    await $("#hour471").waitFor();
    await $("#hour471").press("ArrowRight");
    assert.equal(await $("#time471").innerText(),"13:00");
    await check("cold flow");
    await $("#cloud471 [data-cancel]").press("Enter");
    assert.equal(await $(".gs-api").innerText(),"Not checked");
    await $("#results471").press("Enter");
    await $(".cards471").waitFor();
    assert.equal(await $(".measure471").count(),4);
    await check("strategy");
    const route=p.url(),result=await $(".cards471").innerText();
    online=true;
    await $(".gs-api").press("Enter");
    await $('.gs-api[data-state=connected]').waitFor();
    assert.equal(p.url(),route);assert.equal(await $(".cards471").innerText(),result);
    await $("#edit471").press("Enter");await $("#analyse471").waitFor();
    await check("describe");
    await $("#site471").selectOption("building");
    await p.waitForURL("**/#campus/building/describe");
    await $('#site471 option[value="building"]:checked').waitFor({state:"attached"});
    const area=$("input[placeholder=Unknown]").first();
    await area.fill("300");
    await $("#analyse471").click();
    await $("#cancel471").waitFor();
    if(width===390){
      await $("#hour471").waitFor({timeout:120000});
      await $("#results471").click();
      await $(".cards471").waitFor();
      assert.match(await $("#status471").innerText(),/Browser-local/);
      await p.reload();await $("#analyse471").waitFor();
      assert.equal(await $(".cards471").count(),0);
    }else{
      await $("#cancel471").click();
      await $("#status471").filter({hasText:"cancelled"}).waitFor();
      assert.equal(await area.inputValue(),"300");
    }
    await $("#advanced471").press("Enter");
    await $("#guide47 nav").waitFor();
    await check("engineering");
    assert.ok(checks>=2);
    assert.deepEqual(errors,[]);
    await p.close();console.log(engine,width,"passed");
  }
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
