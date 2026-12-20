import test from 'node:test';
import assert from 'node:assert/strict';
import {HUB_ITEMS,MAX_HUB_PINS,normalizeHubPins,filterHubItems,toggleHubPin} from '../static/athena_hub.mjs';

test('feature search matches titles, descriptions and related terms',()=>{
  assert.equal(filterHubItems('  ').length,HUB_ITEMS.length);
  assert.deepEqual(filterHubItems('multi agents').map(x=>x.id),['agents']);
  assert.ok(filterHubItems('powerpoint').some(x=>x.id==='studio'));
  assert.equal(filterHubItems('nonexistent').length,0);
});
test('pins are ordered, deduplicated, bounded and limited to known routes',()=>{
  assert.deepEqual(normalizeHubPins(['bogus','echo','echo','agents','studio','brain','guide']),['echo','agents','studio','brain']);
  assert.deepEqual(normalizeHubPins(null),[]);
  let pins=[];
  for(const item of HUB_ITEMS.slice(0,MAX_HUB_PINS))pins=toggleHubPin(pins,item.id).pins;
  const rejected=toggleHubPin(pins,'guide');
  assert.equal(rejected.full,true);
  assert.deepEqual(rejected.pins,pins);
  pins=toggleHubPin(pins,pins[0]).pins;
  assert.equal(pins.length,MAX_HUB_PINS-1);
  assert.ok(toggleHubPin(pins,'guide').changed);
  assert.equal(toggleHubPin(pins,'__proto__').changed,false);
});
