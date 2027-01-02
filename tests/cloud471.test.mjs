import {test} from "node:test";
import assert from "node:assert/strict";
import create from "../docs/js/cloud471.js";

const ok=data=>new Response(JSON.stringify(data));
const success=url=>url==="/health"?ok({status:"ok",model_version:"v"}):
  url==="/version"?ok({api_version:"4",model_version:"v"}):ok({computed:true});
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function clock(t){
 t.mock.timers.enable({apis:["setTimeout","setInterval","Date"]});
 t.mock.method(performance,"now",()=>Date.now());
}
for(const ms of [0,30000,60000,120000])test("one readiness check for two operations · "+ms+" ms",async t=>{
 clock(t);
 const calls=[],states=[];
 const client=create("",async url=>{
   calls.push(url);
   if(ms&&url==="/health")await new Promise(r=>setTimeout(r,ms));
   return success(url);
 },x=>states.push(x));
 const tasks=["/simulate/day","/finance/config"].map(url=>client.request(url));
 if(ms){
   t.mock.timers.tick(ms);
   assert.equal(states.at(-1).state,"starting");
   assert.equal(states.at(-1).elapsed,ms/1000);
 }
 await Promise.all(tasks);
 assert.deepEqual(calls,["/health","/version","/simulate/day","/finance/config"]);
 t.mock.timers.tick(500000);
 assert.equal(calls.length,4);
 assert.equal(client.state,"connected");
});
test("cancel one caller, interrupt after connection and manually recover",async t=>{
 clock(t);
 const states=[],calls=[];
 const cloud=create("",async(url,{signal})=>{
   calls.push(url);
   if(url==="/lost")throw Error("offline");
   signal.throwIfAborted();
   return success(url);
 },x=>states.push(x.state));
 const c=new AbortController();
 const a=cloud.request("/cancel",{signal:c.signal}),b=cloud.request("/keep");
 c.abort();
 await assert.rejects(a);
 await b;
 assert.deepEqual(calls,["/health","/version","/keep"]);
 await assert.rejects(cloud.request("/lost"));
 assert.equal(cloud.state,"interrupted");
 await cloud.ready();
 assert.ok(states.includes("reconnecting"));
 assert.equal(cloud.state,"connected");
});
test("bounded unavailable response and no keepalive",async t=>{
 clock(t);
 let tries=0;
 const c=create("",async()=>{tries++;return ok({status:"wrong"})},()=>{});
 const check=assert.rejects(c.request("/calculate"));
 for(const seconds of [2,4,8,16,20,20,20,20]){
   await flush();t.mock.timers.tick(seconds*1000);
 }
 await check;
 assert.equal(tries,9);assert.equal(c.state,"unavailable");
 t.mock.timers.tick(500000);assert.equal(tries,9);
});
test("cancel pending startup without posting; deadline stops an unresponsive host",async t=>{
 clock(t);
 const calls=[];
 const c=create("",(url,{signal})=>new Promise((resolve,reject)=>{
  calls.push(url);
  signal.addEventListener("abort",()=>reject(signal.reason),{once:true});
 }),()=>{});
 const cancelled=assert.rejects(c.request("/submit"),/cancelled/);
 c.cancel();await cancelled;
 assert.equal(c.state,"idle");
 const timed=assert.rejects(c.request("/submit"),/timed out/);
 t.mock.timers.tick(150000);await timed;
 assert.deepEqual(calls,["/health","/health"]);
 assert.equal(c.state,"unavailable");
});
