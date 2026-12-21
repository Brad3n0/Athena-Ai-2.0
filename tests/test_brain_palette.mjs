import assert from 'node:assert/strict';
import test from 'node:test';
import { THEMES, build } from '../static/brain.js';
import { col3 } from '../static/brain_colors.mjs';
import { ColorManagement, SRGBColorSpace } from '../static/vendor/three/three.module.min.js';

const palette = THEMES.athena;

test('neural map background is deep charcoal navy in display and linear light', () => {
  assert.equal(ColorManagement.enabled, true);
  for (const rgb of palette.backdrop) {
    const c = col3(rgb);
    assert.ok(Math.max(c.r,c.g,c.b) < .026, 'near-black shades must not enter renderer as bright radiance');
    const display = c.getRGB({}, SRGBColorSpace);
    for (const [i,k] of ['r','g','b'].entries()) assert.ok(Math.abs(display[k]*255-rgb[i]) < .1);
  }
  assert.ok(palette.backdrop[0][2] > palette.backdrop[2][2]);
  assert.equal(palette.stars, false, 'no extra fake stars in the default view');
});

test('core remains luminous saturated gold and real neural clusters remain distinct', () => {
  const main=col3(palette.core[1]), hot=col3(palette.core[3]);
  assert.equal(main.r,1);
  assert.ok(main.g>.3 && main.g<.6 && main.b<.03, 'warm recognizable gold');
  assert.ok(hot.g>main.g && hot.b<.2, 'bright gold center instead of white');
  assert.equal(new Set(Object.values(palette.clusters).map(rgb=>rgb.join(','))).size,5);
  const map=build({memories:[{id:'a',text:'Example memory',created:'2026-12-21'}]},palette);
  assert.equal(map.nodes.length,1);
  assert.deepEqual(map.nodes[0].color,palette.clusters.about);
  assert.equal(Object.keys(map.hubs).length,5);
});
