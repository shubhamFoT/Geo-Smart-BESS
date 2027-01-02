// Use the same verified summaries as the engineering audit. This is an
// exposure indicator. Only dispatch can estimate pack temperature and limits.
const cache=new Map();
export async function library(name){
 if(!cache.has(name)){
   const request=fetch(new URL(name+".json",import.meta.url)).then(response=>{
     if(!response.ok)throw Error("Unavailable "+name);
     return response.json();
   }).catch(e=>{cache.delete(name);throw e});
   cache.set(name,request);
 }
 return cache.get(name);
}
export function climateSummary(city,geo,hw,campus){
 const g=geo[city];
 if(!g)return "";
 const ghi=Math.round(g.months.reduce((s,m)=>s+m.ghiKWhM2,0));
 const peak=Math.max(...g.months.map(x=>x.maxC)),hot=g.months.reduce((s,m)=>s+m.hotHours,0);
 const name=city[0].toUpperCase()+city.slice(1);
 const link=city==="gandhinagar"?"#campus/iitgn/2":"#climate/"+city;
 return `<div class="climate471">
   <strong>${name} · 2025</strong> <span>${ghi.toLocaleString("en-IN")} kWh/m² sunlight</span>
   <span>${peak.toFixed(1)} °C maximum · ${hot} hours ≥40 °C</span>
   <a href="${link}">Climate details</a>
   <details><summary>How climate affects equipment</summary>
    <p>${g.source} · annual horizontal irradiation, simulated at ${g.lat}° N, ${g.lon}° E. This is a grid estimate. Tilt, shade and roof space affect real output.</p>
    <p>Power change per °C above 25 °C cell temperature · ${Object.values(hw.panels).map(x=>x.label+" "+(100*x.gamma_pdc_per_c).toFixed(2)+"%").join(", ")}. ${campus?"Physics simulation with zero rear gain. Institutional demand is outside the planner’s trained sectors.":"The site twin includes catalogue rear gain. Its machine-learning ranking covers residential and commercial profiles in the 11 climate zones."}</p>
    <p>Power derating begins at modelled pack temperatures, not outdoor readings. ${Object.values(hw.batteries).map(x=>x.label+" "+x.t_derate_start_c+" °C").join(" · ")}. Catalogue assumptions require field verification.</p>
    <a href="#evidence/2">Sources and limits</a>
   </details></div>`;
}
export async function plannerClimate(el,city){
 el.dataset.city=city;
 try{
   const [geo,hw]=await Promise.all([library("geography47"),library("hardware47")]);
   if(el.dataset.city===city)el.innerHTML=climateSummary(city,geo,hw,false);
 }catch{if(el.dataset.city===city)el.textContent="Climate summary unavailable. You can still configure the site."}
}
