import {cases47} from "./campus47.mjs";

export function document47(result,origin,refs,hw){
  if(!result?.inputs||result.inputs.private||result.inputs.campus.nodes.some(n=>n.meter))
    throw Error("Private study export disabled");
  return {version:result.version,origin,institution:result.inputs.id,
    method:"2025 IST. kW per hourly interval, annual kWh, real INR. Each account clears separately. AC screening only. A includes natural sharing.",
    constraints:"Gross demand. No utility banking beyond monthly base offsets. No contractual eligibility inferred. Synthetic controls and costs. Annual repeat, no output degradation in DCF. No physical control.",
    emissions:"CEA FY23–24 average grid imports only. No marginal or credit claim.",
    implementation:"Verify boundaries, survey roofs, measure idle service, shadow-test schedules, obtain quotations and permission.",
    reproduction:"node scripts/study47.mjs for public defaults. For custom runs replay report47(inputs,hardware,weather,geo,true) with matching solar47 city file.",
    cases47, ...result, hardware:hw,citations:refs};
}
function entries(obj,prefix=""){
  return Object.entries(obj).flatMap(([key,v])=>{
    const path=prefix?prefix+"."+key:key;
    return v!==null&&typeof v==="object"?entries(v,path):[[path,v]];
  });
}
export function csv47(doc){
  return [["variable","value"],...entries(doc)].map(row=>row.map(v=>{
    const value=typeof v==="string"&&/^[=+@-]/.test(v)?"'"+v:String(v??"");
    return '"'+value.replaceAll('"','""')+'"';
  }).join(",")).join("\r\n");
}
export function attach(el,doc){
  for(const type of ["JSON","CSV","Print / PDF"]){
    const button=document.createElement("button");
    button.textContent=type;
    el.append(button);
    button.onclick=()=>{
      if(type.startsWith("Print")){
        const page=window.open("","_blank");
        if(!page){el.append(" Allow the print window and retry.");return;}
        const out=page.document;
        out.title="Campus research "+doc.version;
        const style=out.createElement("style");
        style.textContent="body{font:11pt system-ui;color:#102d47;margin:2em} h2{border-bottom:2px solid #edaa34;break-after:avoid} p{overflow-wrap:anywhere} @page{margin:14mm}";
        out.head.append(style);
        function add(tag,text){const n=out.createElement(tag);n.textContent=text;out.body.append(n);}
        add("h1",out.title+" · "+doc.institution);
        for(const key of ["origin","method","constraints","emissions","implementation","reproduction"])add("p",doc[key]);
        for(const [id,r] of Object.entries(doc.rows)){
          add("h2",id+" · "+cases47[id]);
          add("p",Object.entries(r).filter(([,v])=>typeof v==="number").map(([k,v])=>k+" "+Number(v.toFixed(3))).join("  ·  "));
          add("p","Discounted INR by year "+r.discounted.map(Math.round).join(", "));
          if(r.diagnosis)add("p",r.diagnosis);
        }
        for(const [name,value] of Object.entries({inputs:doc.inputs,weather:doc.geo,roofs:doc.rows.E.roofs,panels:doc.panels,chemistry:doc.chemistry,sensitivity:doc.sensitivity,citations:doc.citations})){
          add("h2",name);
          for(const [k,v] of Object.entries(value))add("p",k+" · "+JSON.stringify(v));
        }
        page.focus();page.print();return;
      }
      const a=document.createElement("a");
      a.download="campus-47-"+doc.institution+"."+type.toLowerCase();
      a.href=URL.createObjectURL(new Blob([type==="CSV"?csv47(doc):JSON.stringify(doc,null,2)],{type:type==="CSV"?"text/csv":"application/json"}));
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
    };
  }
}
