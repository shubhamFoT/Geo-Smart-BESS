import {report47} from "./campus47.mjs";
self.onmessage=async ({data:{s,hw,geo}})=>{
  try{
    const response=await fetch("./solar47-"+s.climate+".json");
    if(!response.ok)throw Error("Weather cache unavailable");
    self.postMessage({result:report47(s,hw,await response.json(),geo,true)});
  }catch(error){self.postMessage({error:error.message});}
};
