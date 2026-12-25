// Run with node --test tools/check_folder_ui.js. Simulated DOM, coordinator and Excel.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {mount} = require("../pbip_assistant/excel_addin/large_flow.js");

class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.value = ""; }
  appendChild(child) { this.children.push(child); return child; }
  replaceChildren() { this.children = []; }
  addEventListener(event, callback) { this[event] = callback; }
  querySelector() { return null; }
  nodes() { return [this, ...this.children.flatMap(child => child.nodes())]; }
}

function fixture({rows = 9, failConfirm = false, failWrite = false, failMarker = false} = {}) {
  const panel = new Element("section"), calls = [], markers = [];
  const sheets = [{table:"orders", sheetName:"orders (2)", rows:5, marker:{value:"m"},label:"5 / 20"}];
  const examples = {sheetName:"examples (2)", rows, marker:{value:"e"}};
  const bridge = {
    browse: async () => ({entries:[]}),
    attach: async () => ({preparationId:"p", claimVersion:1}),
    probeDateSystem: async () => "1900",
    importTransfer: async (_, {onProgress}) => {
      calls.push("write");
      if (failWrite) throw Object.assign(Error("unknown"), {code:"DP_PARTIAL_UNKNOWN"});
      onProgress("writing");
      return {status:"verified"};
    }
  };
  const runtime = {applySampleMarkers:async (_, entries) => {
    markers.push(...entries.map(e => e.sheetName));
    if (failMarker) throw Error("marker failure");
  }};
  async function api(path, body) {
    const cmd = path.slice("/api/large/".length);
    calls.push(cmd);
    if (cmd === "sample/import") return {sheets, examples, transfer:{reviewHash:"review",packages:[{}]}};
    if (cmd === "sample/confirm") {
      calls.push(body.sheets);
      if (failConfirm) { failConfirm = false; throw Error("lost response"); }
      return {state:"written"};
    }
    if (cmd === "select") return {selectionId:"new", ready:true, files:[]};
    if (cmd === "sample/resample") { calls.push(body.key); return {jobId:"j"}; }
    if (cmd === "scan/status") return {state:"done"};
    if (cmd === "scan/result") return {scanId:"s", samplePlan:{key:"sku"}};
    throw Error(cmd);
  }
  const environment = {};
  const flow = mount({panel, document:{createElement:tag=>new Element(tag)}, bridge, runtime, api, environment});
  const state = flow.state();
  Object.assign(state, {step:4, maxStep:4, scanId:"s", scan:{}, sampleId:"id", sampleSheets:sheets});
  flow.render();
  const button = text => panel.nodes().find(e=>e.tag==="button" && e.textContent.includes(text));
  const click = async text => { const b=button(text); assert.ok(b && !b.disabled, text); await b.click(); };
  return {flow, state, panel, calls, markers, button, click, bridge, runtime, environment};
}

test("real preparation bridge and marker writer on simulated Excel", async()=>{
  const f=fixture();
  const commands=[], marks=[];
  let state={preparationId:"p",claimVersion:1,writeEnabled:true};
  const bridge=require("../pbip_assistant/excel_addin/preparation_bridge.js").create({
    environment:f.environment,backupEnabled:false,getState:()=>state,setState:s=>{ state=s; },
    runtime:{createMutationRuntime:env=>({
      captureAffectedScope:async()=>({sheets:[{sheetId:"original"}]}),
      importReviewedSources:async(attempt, packages, progress)=>{
        await env.consumeWritePermit({...attempt,currentFingerprint:"before"});
        progress({processed:1,total:1});
        assert.match(f.state.statusText,/1\/1/);
        return {phase:"verified",after:{fingerprint:"after",sheets:[]}};
      }
    })},
    post:async cmd=>{
      commands.push(cmd);
      return {approve:{grantId:"g"},"direct-begin":{attemptId:"a",writePermit:"w"},
        "direct-write-ready":{},"direct-complete":{status:"verified"}}[cmd];
    }
  });
  f.bridge.importTransfer=bridge.importTransfer;
  f.runtime.applySampleMarkers=require("../pbip_assistant/excel_addin/preparation_runtime.js").applySampleMarkers;
  const note={}, shifts=[];
  const header={rowIndex:0,columnIndex:0,load(){},insert:direction=>shifts.push(direction)};
  f.environment.Excel={InsertShiftDirection:{down:"down"},run:fn=>fn({sync:async()=>{},workbook:{worksheets:{
    load(){},items:[{name:"original"}],
    getItem:name=>({
      customProperties:{add:(key,value)=>marks.push([name,key,value])},
      tables:{getItemAt:()=>({getHeaderRowRange:()=>header})},
      getRangeByIndexes:(...indexes)=>{
        assert.deepEqual(indexes,[0,0,1,1]);
        return note;
      }
    })
  }}})};
  await f.click("Ghi mẫu vào workbook");
  assert.deepEqual(commands,["approve","direct-begin","direct-write-ready","direct-complete"]);
  assert.deepEqual(marks,[["orders (2)","LocalDataCopilotSample","m"],["examples (2)","LocalDataCopilotSample","e"]]);
  assert.deepEqual(shifts,["down"]);
  assert.deepEqual(note.values,[["5 / 20"]]);
  assert.equal(f.state.step,5);
});

for (const rows of [0,9]) test("confirm final names, examples="+rows, async () => {
  const f=fixture({rows});
  await f.click("Ghi mẫu vào workbook");
  assert.equal(f.state.step,5);
  assert.deepEqual(f.markers, rows ? ["orders (2)","examples (2)"] : ["orders (2)"]);
  const expected=[{table:"orders",sheetName:"orders (2)",rowsWritten:5}];
  if (rows) expected.push({table:"examples",sheetName:"examples (2)",rowsWritten:9});
  assert.deepEqual(f.calls.at(-1),expected);
  await f.click("4. ");
  assert.ok(!f.button("Ghi mẫu vào workbook"));
});
test("retry confirmation without another write", async () => {
  const f=fixture({failConfirm:true});
  await f.click("Ghi mẫu vào workbook");
  await f.click("Xác nhận lại");
  assert.equal(f.state.step,5);
  assert.equal(f.calls.filter(x=>x==="write").length,1);
  assert.equal(f.markers.length,2);
});
for (const flag of ["failMarker","failWrite"]) test("block replay after "+flag,async()=>{
  const f=fixture({[flag]:true});
  await f.click("Ghi mẫu vào workbook");
  assert.ok(!f.button("Ghi mẫu vào workbook"));
  assert.ok(!f.calls.includes("sample/confirm"));
});
test("step 3 renders measured counts, composite keys and relationships",()=>{
  const f=fixture();
  Object.assign(f.state,{step:3,scan:{dataModel:{
    tables:[{tableId:"a",name:"Orders",rowCount:1250,grain:{keys:["sku","date"]}},
      {tableId:"b",name:"Products",rowCount:20,grain:{keys:["sku"]}}],
    relationships:[{fromTable:"a",toTable:"b",fromColumns:["sku"],toColumns:["sku"],matched:1200,total:1250}]
  },dataProfile:{findings:[{code:"DQ_MIXED_TYPE",tableName:"Orders",column:"qty"}]}}});
  f.flow.render();
  const texts=f.panel.nodes().map(n=>n.textContent);
  for (const value of ["1.250","sku, date","Orders.sku","Products.sku","1.200 / 1.250","Orders.qty — DQ_MIXED_TYPE"])
    assert.ok(texts.includes(value),value);
});
test("new selection invalidates old sample and cards",async()=>{
  const f=fixture();
  Object.assign(f.state,{step:1,maxStep:6,rootName:"folder",cardsLoaded:true,cards:[{}],sheetMeta:{old:{}}});
  f.state.checked.add("new.csv");
  f.flow.render();
  await f.click("file đã chọn");
  assert.equal(f.state.maxStep,2);
  assert.equal(f.state.scanId,null);
  assert.equal(f.state.sampleId,null);
  assert.deepEqual(f.state.sheetMeta,{});
  assert.ok(!f.state.cardsLoaded && !f.state.cards.length);
});
test("pending confirmation cannot be discarded by jumping to another step",async()=>{
  const f=fixture({failConfirm:true});
  await f.click("Ghi mẫu vào workbook");
  assert.ok(f.button("1. ").disabled);
});
test("a tab delimiter is a valid explicit answer",()=>{
  const f=fixture();
  Object.assign(f.state,{step:2,selection:{ready:false,questions:[
    {kind:"delimiter",questionId:"q",candidates:[";", "\t"]}
  ]}});
  f.flow.render();
  f.panel.nodes().filter(n=>n.type==="radio")[1].change();
  assert.equal(f.button("Gửi câu trả lời").disabled,false);
});
test("a failed folder picker stays visible after render",async()=>{
  const f=fixture();
  f.bridge.pickRoot=async()=>{ throw Error("picker failed"); };
  f.state.step=1;
  f.flow.render();
  await f.click("Đổi thư mục");
  assert.ok(f.panel.nodes().some(n=>n.textContent==="picker failed"));
});
test("step 5 requires a fresh choice before reopening later steps",async()=>{
  const f=fixture();
  Object.assign(f.state,{step:5,maxStep:8,cardsLoaded:true,
    cards:[{decision:"keep",recommended:"drop",options:[]}],cleanResult:{}});
  f.flow.render();
  assert.ok(!f.button("Dùng đề xuất"));
  await f.click("Lựa chọn khác");
  assert.ok(f.button("6. ").disabled);
  assert.equal(f.state.cleanResult,null);
});
test("opening a new folder clears a previous empty pass B",async()=>{
  const f=fixture();
  f.state.cardsLoaded=true;
  await f.flow.open({rootName:"second"});
  assert.equal(f.state.cardsLoaded,false);
});
test("resample submits on the first explicit run", async()=>{
  const f=fixture();
  Object.assign(f.state,{sampleSheets:null,sampleId:null});
  f.flow.render();
  await f.click("Lấy mẫu lại");
  f.panel.nodes().find(n=>n.tag==="input").value=" sku ";
  await f.click("Chạy lại lượt A");
  assert.ok(f.calls.includes("sku"));
  assert.equal(f.state.scan.samplePlan.key,"sku");
});
