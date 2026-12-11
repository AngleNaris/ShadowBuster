const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync("ui/app.js", "utf8");
const noop = () => {};
const state = {files:["song.wav"], output:"old", fileStatuses:["done"], selectedFile:"song.wav"};
const errors = [], requests = [];
let failed;
const c = vm.createContext({
  state, draft:{busy:false}, transport:{file:"song.wav", versions:[]},
  api:{process:async () => false, failed:{connect:fn => {failed=fn;}},
       previewLoadOutput:path=>requests.push(path)},
  $:noop, stemOf:()=>"song", clearNeed:noop, renderFileList:noop, collectParams:()=>({}),
  document:{querySelector:noop,querySelectorAll:()=>[]}, fx:{setActive:noop},
  showErrorModal:(...args)=>errors.push(args), announce:noop, failStages:noop,
  setProcessing:()=>{state.processing=true;}, finishProcessing:()=>{state.processing=false;},
  setFileStatus:(i,status)=>{state.fileStatuses[i]=status;}, renderPlayerSources:noop,
});
function section(from, to) {
  const a=source.indexOf(from), b=source.indexOf(to,a);
  assert.ok(a>=0 && b>a,from);
  vm.runInContext(source.slice(a,b), c);
}
section("async function startProcess()", "/* ─── 参数说明");
section("api.failed.connect(", "// OS 文件拖入");
vm.runInContext(source.match(/function normPath\(p\) [^\n]+/)[0], c);

section("const specCache =", "const SPEC_STOPS");
section("async function refreshPreviewOutputs()", "function draftKey()");

(async()=>{
  await c.startProcess();
  assert.equal(state.processing,false);
  assert.deepEqual(state.fileStatuses,["done"]);
  assert.match(errors[0][1],/正忙/);
  c.api.process=async()=>{throw new Error("bridge lost");};
  await c.startProcess();
  assert.equal(state.processing,false);
  assert.equal(errors[1][1],"bridge lost");
  c.api.process=async()=>true;
  await c.startProcess();
  assert.equal(state.processing,true);
  state.currentFileIndex=0;
  state.fileStatuses[0]="processing";
  failed("用户取消");
  assert.equal(state.processing,false);
  assert.equal(state.fileStatuses[0],"pending");
  assert.equal(errors.length,2);

  assert.equal(c.fileUrl("D:\\中文 #1%.wav"),"file:///D:/%E4%B8%AD%E6%96%87%20%231%25.wav");
  assert.equal(c.fileUrl("/tmp/a?b.wav"),"file:///tmp/a%3Fb.wav");
  assert.equal(c.fileUrl("\\\\server\\share\\a.wav"),"file://server/share/a.wav");
  c.ensureSpec("song.wav");c.ensureSpec("song.wav");
  c.onPreviewOutputPeaks(JSON.stringify({path:"song.wav",error:"missing"}));
  c.ensureSpec("song.wav");
  assert.deepEqual(requests,["song.wav","song.wav"]);

  let resolve;
  c.api.listOutputs=()=>new Promise(done=>{resolve=done;});
  const pending=c.refreshPreviewOutputs();
  state.output="new";
  resolve(JSON.stringify({outputs:[{path:"old/output.wav"}]}));
  await pending;
  assert.deepEqual(c.transport.versions,[]);
  console.log("Bridge rejection, cancellation, local URLs, spectrum retry and stale output checks passed");
})().catch(e=>{console.error(e);process.exitCode=1;});
