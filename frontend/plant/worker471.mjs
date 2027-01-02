import {strategy} from "./strategy471.mjs";
self.onmessage=async({data:{s,hw,digest}})=>{
 try{
   const r=await fetch("./solar47-"+s.climate+".json");
   if(!r.ok)throw Error("Climate data unavailable");
   const w=await r.json();
   if(w.sha256!==digest)throw Error("Weather fingerprint mismatch");
   self.postMessage({result:strategy(s,hw,w)});
 }catch(e){self.postMessage({error:e.message});}
};
