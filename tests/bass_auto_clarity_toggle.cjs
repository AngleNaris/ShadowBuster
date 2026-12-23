// The workbench delegates always-on clarity to panel_params. Old saved toggles must not override it.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('ui/app.js', 'utf8');
const html = fs.readFileSync('ui/index.html', 'utf8');
assert.ok(!html.includes('opt-bass-clarity'));
const start = source.indexOf('  function collectParams()');
const end = source.indexOf('  async function startProcess()', start);
assert.ok(start > 0 && end > start);
const controls = {
  state: {eq: 'Neutral'}, activeBypassList: () => [], loadValue: () => '0',
  metalSwitch: {disabled: false}, deshimmer: 'mix6',
};
for (const name of ['Quality', 'Guidance', 'Sub', 'Sat', 'Punch', 'Trans', 'Space',
                    'Denoise', 'Guitar', 'Width', 'Vocal', 'Blend', 'Loudness', 'Density']) {
  controls['get' + name] = () => 0;
}
const collect = () => vm.runInNewContext(source.slice(start, end) + 'collectParams()', controls);
const params = collect();
assert.equal(Object.hasOwn(params, 'bass_auto_clarity'), false);
assert.equal(params.deshimmer, 'mix6');
controls.metalSwitch.disabled = true;
assert.equal(collect().deshimmer, 'off');
controls.metalSwitch.disabled = false;
assert.equal(collect().deshimmer, 'mix6');
console.log('Workbench delegates automatic bass clarity to the panel mapping');
