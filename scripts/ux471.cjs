const {chromium}=require("playwright");
const fs=require("node:fs");
const phase=process.argv[2], before=phase==="before",out="reports/v4_7_1/";
(async()=>{
 const b=await chromium.launch(), measures=[];
 try{
 for(const width of [1440,375]){
  const p=await b.newPage({viewport:{width,height:900},reducedMotion:"reduce"});
  await p.route("**/*",r=>new URL(r.request().url()).pathname.startsWith("/campus/")?r.abort():r.continue());
  await p.goto("http://127.0.0.1:"+(before?8177:8179)+"/");
  async function capture(view){
    await p.evaluate(()=>window.scrollTo(0,0));
    await p.screenshot({path:out+phase+"-"+view+"-"+width+".jpg",quality:83});
    const m=await p.evaluate(()=>({
      controls:[...document.querySelectorAll('input,button,select,textarea,a[href],summary')].filter(el=>{
       const r=el.getBoundingClientRect();
       return el.checkVisibility()&&r.width&&r.height&&r.right>0&&r.left<innerWidth&&r.bottom>0&&r.top<innerHeight&&getComputedStyle(el).visibility==="visible";
      }).length,
      pageWidth:document.documentElement.scrollWidth,
      bytes:[...performance.getEntriesByType("navigation"),...performance.getEntriesByType("resource")].reduce((s,r)=>s+r.decodedBodySize,0)
    }));
    measures.push({width,view,...m});
  }
  await capture("overview");
  await p.evaluate(()=>GeoSmartV4.navigate("campus"));
  await p.locator(before?"#guide47 .stats":"#analyse471:enabled").first().waitFor();
  await capture("campus");
  if(!before){
    await p.click("#analyse471");await p.locator("#hour471").waitFor();
    await capture("flow");
    await p.click("#results471");await p.locator(".cards471").waitFor();await capture("strategy");
  }
  await p.close();
 }
 fs.writeFileSync(out+phase+".json",JSON.stringify(measures,null,2)+"\n");
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
