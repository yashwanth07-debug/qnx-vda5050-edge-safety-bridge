// Tests the actual recorded dashboard JavaScript with a minimal DOM test double.
// Not a browser screenshot or layout test.
const fs=require("fs"),vm=require("vm"),assert=require("assert"),path=require("path");
const html=fs.readFileSync(path.join(__dirname,"../evidence/Dashboard-Recorded-Test.html"),"utf8");
const data=html.match(/<script id="offline-data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
class Element {constructor(){this.textContent="";this.className="";this.children=[];this.style={};this.listeners={};this.value=0;}append(...items){this.children.push(...items);}replaceChildren(...items){this.children=items;}addEventListener(k,f){this.listeners[k]=f;}}
const items=new Map();const doc={getElementById(id){if(!items.has(id))items.set(id,new Element());return items.get(id)},createElement(){return new Element()}};
doc.getElementById("offline-data").textContent=data;
vm.runInNewContext(script,{document:doc,setInterval,clearInterval,Math,JSON,Number,String,console});
assert.equal(doc.getElementById("viewMode").textContent,"RECORDED TEST EVIDENCE");
assert.equal(doc.getElementById("state").textContent,"SAFE_STOP");
assert.equal(doc.getElementById("scenarios").children.length,7);
assert(doc.getElementById("scenarios").children.every(x=>x.children[1].textContent==="PASS"));
const record=JSON.parse(data);
const pass=record.events.findIndex(x=>x.reason==="ORDER_ACCEPTED");
doc.getElementById("seek").value=pass+1;doc.getElementById("seek").listeners.input();
assert.equal(doc.getElementById("state").textContent,"PASS");
const reject=record.events.findIndex(x=>x.reason==="UNSAFE_SPEED");
doc.getElementById("seek").value=reject+1;doc.getElementById("seek").listeners.input();
assert.equal(doc.getElementById("state").textContent,"REJECT");
console.log("PASS recorded dashboard: final SAFE_STOP; all 7 scenario badges; replay PASS and REJECT.");
