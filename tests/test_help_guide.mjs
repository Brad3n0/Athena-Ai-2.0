import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { groups, searchGroups } from '../static/help_guide.mjs';

const html=readFileSync(new URL('../static/index.html',import.meta.url),'utf8');
const all=groups.flatMap(g=>g.items);
test('help contains unique features and search handles several words',()=>{
  assert.ok(all.length>=40);
  assert.equal(new Set(all.map(f=>f.title)).size,all.length);
  assert.ok(searchGroups('  POWERPOINT  theme ').flatMap(g=>g.items).some(f=>f.format==='pptx'));
  assert.deepEqual(searchGroups('not-a-real-capability'),[]);
  assert.equal(searchGroups('').flatMap(g=>g.items).length,all.length);
});
test('every navigation destination and entry point exists',()=>{
  for(const f of all){
    const attr=f.kind==='settings'?'data-panel':f.kind==='mode'?'data-mode':'id';
    assert.ok(html.includes(attr+'="'+f.target+'"'),f.title+' missing destination');
  }
  for(const id of ['helpGuide','helpSearch','helpResults','helpCount','helpClear','helpClose','topHelp','settingsHelp','openGuide']){
    assert.equal(html.split('id="'+id+'"').length-1,1,id);
  }
});

test('voice guide covers popup and microphone troubleshooting',()=>{
  assert.ok(searchGroups('voice sphere').flatMap(g=>g.items).some(f=>f.title==='Voice sphere troubleshooting'));
  assert.ok(searchGroups('Discord').flatMap(g=>g.items).some(f=>f.title==='Hey Athena & hotkeys'));
  assert.match(html,/class="help-guide" id="helpGuide"/);
});
