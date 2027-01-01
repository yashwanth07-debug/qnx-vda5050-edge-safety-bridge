// Executed against actual recorded evidence in the delivered dashboard HTML.
// Minimal DOM double, not an actual graphical browser or screenshot.
const fs=require("fs"),vm=require("vm"),assert=require("assert"),path=require("path");
const html=fs.readFileSync(process.argv[2]||path.join(__dirname,"../evidence/Dashboard-Recorded-Test.html"),"utf8");
const data=html.match(/<script id="offline-data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
class Element {constructor(){this.textContent="";this.className="";this.children=[];this.style={};this.listeners={};this.value=0;}append(...items){this.children.push(...items);}replaceChildren(...items){this.children=items;}addEventListener(k,f){this.listeners[k]=f;}}
const items=new Map(),doc={getElementById(id){if(!items.has(id))items.set(id,new Element());return items.get(id)},createElement(){return new Element()}};
const el=id=>doc.getElementById(id);
el("offline-data").textContent=data;
vm.runInNewContext(script,{document:doc,setInterval,clearInterval,Math,JSON,Number,String,console});
const record=JSON.parse(data);
const seek=i=>{el("seek").value=i+1;el("seek").listeners.input()};
const expectReason=(reason,state,decision)=>{
 const i=record.events.findIndex(e=>e.source==="bridge"&&e.reason_code===reason);
 assert(i>=0,reason+" missing"); seek(i);
 assert.equal(el("reason").textContent,reason,reason+" display");
 assert.equal(el("safetyState").textContent,state,reason+" lifecycle");
 assert.equal(el("decisionLabel").textContent,decision,reason+" outcome");
 assert(el("timeline").children.some(row=>row.children[5].textContent===reason),reason+" timeline");
};
expectReason("ORDER_ACCEPTED","MOVING","ACCEPT");
expectReason("UNSAFE_SPEED","HOLD","REJECT");
expectReason("RESTRICTED_ZONE","HOLD","REJECT");
expectReason("LATE_COMMAND","HOLD","REJECT");
expectReason("FLEET_TIMEOUT","SAFE_STOP","SAFE_STOP");
expectReason("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED","READY","HOLD");
expectReason("RECOVERY_REQUIRED","SAFE_STOP","REJECT");
expectReason("ROBOT_PROCESS_EXIT","FAULT","SAFE_STOP");
const crash=record.events.findIndex(e=>e.reason_code==="INJECTED_PROCESS_CRASH");
assert(crash>=0);seek(crash);assert(el("processIncident").textContent.includes("crashed"));
expectReason("ROBOT_HEARTBEAT_TIMEOUT","SAFE_STOP","SAFE_STOP");
const freeze=record.events.findIndex(e=>e.event==="process_unresponsive"&&e.reason_code==="HEARTBEAT_MISSED_OR_FROZEN");
assert(freeze>=0);seek(freeze);assert(el("processIncident").textContent.includes("freeze detected"));
assert(el("timeline").children.some(row=>row.children[5].textContent==="HEARTBEAT_MISSED_OR_FROZEN"));
seek(record.events.length-1);
assert.equal(el("scenarios").children.length,7);
assert(el("scenarios").children.every(x=>x.children[1].textContent==="PASS"));
assert(el("supplementalFreeze").textContent.includes("PASS"));
assert(el("restartProof").textContent.includes("Heartbeat verified"));
for(const [ui,key] of Object.entries({totalCommands:"total_commands",accepted:"accepted",rejected:"rejected",held:"held",safeStops:"safe_stops",restarts:"restarts",recoveries:"recoveries",failedRecoveries:"failed_recoveries"})){
 assert.equal(el(ui).textContent,String(record.summary[key]),key);
}
assert(["SAFE_STOP","FAULT"].includes(el("safetyState").textContent));
for(const id of ["valid_order","unsafe_speed","restricted_zone","late_order","disconnect_fleet","reconnect_fleet","recover","crash_robot","freeze_robot","reset_simulation"])assert(el(id).disabled,id);
console.log("PASS actual recorded evidence: A–G + supplemental H replay, native lifecycle/outcomes/reasons, distinct crash/freeze, timeline, 8 counters, restart verification, all 10 controls disabled offline.");
