// Run only with an isolated frozen Qt workbench, loopback debugging and an empty cache.
import assert from 'node:assert/strict';
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {setTimeout as pause} from 'node:timers/promises';

const [, , port, root, shots, clip] = process.argv;
async function until(probe, message, timeout = 15000) {
  const end = Date.now() + timeout;
  do {
    const result = await probe();
    if (result) return result;
    await pause(150);
  } while (Date.now() < end);
  throw new Error(message);
}
const target = await until(async () => {
  const pages = await fetch('http://127.0.0.1:' + port + '/json/list')
    .then(r => r.json()).catch(() => []);
  return pages.find(p => p.url.endsWith('/ui/index.html'));
}, 'Missing workbench');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(resolve => ws.onopen = resolve);
let id = 0;
function call(method, params) {
  return new Promise((resolve, reject) => {
    ws.onmessage = ({data}) => {
      const msg = JSON.parse(data);
      if (msg.id === id) msg.error ? reject(Error(msg.error.message)) : resolve(msg.result);
    };
    ws.send(JSON.stringify({id: ++id, method, params}));
  });
}
async function run(expression) {
  const r = await call('Runtime.evaluate', {expression, returnByValue:true});
  if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || expression);
  return r.result.value;
}
const ready = () => until(() => run('!!window.pyApi && !!window.__sbDropAt'), 'Missing Qt bridge');
const button = 'document.querySelector("#deshimmer")';
const slot = '.preset-pad[data-slot="1"]';
const click = s => run('document.querySelector(' + JSON.stringify(s) + ').click()');
async function check(on, disabled = false) {
  assert.deepEqual(await run('[' + button + '.ariaChecked,' + button + '.disabled]'), [String(on), disabled]);
}
async function shot(name) {
  await pause(500);
  const {data} = await call('Page.captureScreenshot', {format:'png'});
  writeFileSync(join(shots, name + '.png'), Buffer.from(data, 'base64'));
  console.log(name);
}
async function render(mode) {
  const dir = join(root, mode);
  mkdirSync(dir);
  await run('var box = document.querySelector("#output-card").getBoundingClientRect();' +
    'window.__sbDropAt([' + JSON.stringify(dir) + '],box.x+12,box.y+12)');
  assert.equal(await run('document.querySelector("#output-path").value'), dir);
  await click('#btn-process');
  await until(() => run('!document.querySelector("#btn-process").classList.contains("processing")'),
    'Export did not finish', 300000);
  const wav = join(dir, 'track2_shadowbuster.wav');
  const report = type => JSON.parse(readFileSync(wav + '.' + type + '.json', 'utf8'));
  const master = report('mastering');
  assert.equal(report('quality').processing.deshimmer, mode);
  assert.equal(master.deshimmer?.mode ?? 'off', mode);
  assert.ok(master.readback_verified && master.true_peak_dbtp <= -1);
  console.log(mode, master.true_peak_dbtp);
}
try {
  await ready();
  await pause(900);
  const width = await run('innerWidth');
  console.log(width, await run('innerHeight'), await run(button + '.getBoundingClientRect().toJSON()'));
  await check(true);
  if (!clip) {
    await run(button + '.scrollIntoView({block:"center"})');
    await pause(500);
    assert.ok(await run('var r = ' + button + '.getBoundingClientRect();' +
      'r.top >= 0 && r.bottom < innerHeight && ' + button +
      '.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2))'));
    await shot('compact');
  } else {
    assert.equal(await run('localStorage.getItem("sb_param_deshimmer")'), null);
    await shot('on');
    const {x,y} = await run(button + '.getBoundingClientRect().toJSON()');
    await call('Input.dispatchMouseEvent', {type:'mouseMoved', x:x+10, y:y+10});
    assert.ok(await run(button + '.matches(":hover")'));
    await shot('hover');
    await call('Input.dispatchMouseEvent', {type:'mouseMoved', x:1, y:1});
    await run(button + '.focus()');
    for (const type of ['keyDown','keyUp']) {
      await call('Input.dispatchKeyEvent', {type,key:' ',code:'Space',windowsVirtualKeyCode:32});
    }
    await check(false);
    await shot('off');
    await click('#bp-reshape');
    await check(false, true);
    await click('#bp-reshape');
    await check(false);
    await run(button + '.dispatchEvent(new MouseEvent("dblclick"))');
    await check(true);
    for (const stage of ['reshape', 'soren']) {
      await click('#bp-' + stage);
      await check(false, true);
      if (stage === 'reshape') await shot('bypass');
      await click('#bp-' + stage);
      await check(true);
    }
    await click('#bp-lew');
    await click('#bp-bass-drums');
    await run('window.__sbDropAt([' + JSON.stringify(clip) + '],0,0)');
    await until(() => run('!!document.querySelector(".file-item")'), 'Missing clip');
    await render('mix6');
    await click('#deshimmer');
    await check(false);
    await click(slot);
    await until(() => run('!!document.querySelector(".preset-pad.filled")'), 'Slot save failed');
    await click('#deshimmer');
    await check(true);
    await click(slot);
    await check(false);
    await call('Page.reload', {});
    await pause(1100);
    await ready();
    await check(false);
    assert.equal(await run('localStorage.getItem("sb_param_deshimmer")'), 'off');
    if (!await run('!!document.querySelector(".file-item")')) {
      await run('window.__sbDropAt([' + JSON.stringify(clip) + '],0,0)');
    }
    await render('off');
    assert.ok(!readFileSync(join(root,'mix6','track2_shadowbuster.wav')).equals(
      readFileSync(join(root,'off','track2_shadowbuster.wav'))));
    console.log('Desktop toggle, slot, persistence and exports passed');
  }
} finally { ws.close(); }
