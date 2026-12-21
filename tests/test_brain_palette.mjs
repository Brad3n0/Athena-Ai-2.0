import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { THEMES, build } from '../static/brain.js';
import { col3 } from '../static/brain_colors.mjs';
import { ColorManagement, SRGBColorSpace } from '../static/vendor/three/three.module.min.js';

const palette = THEMES.athena;

test('neural map background is deep charcoal navy in display and linear light', () => {
  assert.equal(ColorManagement.enabled, true);
  const rgb=palette.backdrop;
  const c=col3(rgb);
  assert.ok(Math.max(c.r,c.g,c.b)<.026,'near-black shades must not enter renderer as bright radiance');
  const display=c.getRGB({},SRGBColorSpace);
  for (const [i,k] of ['r','g','b'].entries()) assert.ok(Math.abs(display[k]*255-rgb[i])<.1);
  assert.equal(palette.stars,true,'preserve original fallback design');
});

test('original core palette and normal neural clusters are preserved', () => {
  assert.deepEqual(palette.core,[[240,160,40],[255,205,90],[255,140,90],[255,250,230]]);
  assert.deepEqual(palette.hud,[245,197,66]);
  assert.equal(new Set(Object.values(palette.clusters).map(rgb=>rgb.join(','))).size,5);
  const map=build({memories:[{id:'a',text:'Example memory',created:'2026-12-21'}]},palette);
  assert.equal(map.nodes.length,1);
  assert.deepEqual(map.nodes[0].color,palette.clusters.about);
  assert.equal(Object.keys(map.hubs).length,5);
});

// Lock the original sphere, plasma, wire/ring construction, glow and Canvas core
// to the version before the color correction. A future palette edit must not
// accidentally redesign the visualization itself.
test('original core drawing and bloom code match the pre-redesign versions',()=>{
  const check=(file,start,end,expected)=>{
    const src=readFileSync(new URL('../static/'+file,import.meta.url),'utf8').replaceAll('\r\n','\n');
    const a=src.indexOf(start), b=src.indexOf(end,a);
    assert.ok(a>=0&&b>a);
    assert.equal(createHash('sha256').update(src.slice(a,b)).digest('hex'),expected);
  };
  check('brain3d.js','    // her core:','    // style extras','2228369110d4816fe2160775f78a056659637c0590e3037c3a52e014a036118d');
  check('brain3d.js',"  // Athena's core:",'  // Jarvis:','24565a7592d30732a144c15d896ceb6478cc8474f80df0ad24283326b0942e81');
  check('brain3d.js','    bloom.strength =','    world.traverse','1d203221d55c0a6c47991e6ab4db1e2e26f0bcfac49d64b0824f7a1e4e342300');
  check('brain.js','    // ---- her core:','    // hover tooltip','43b8b45ac0139b51183eea97dc4395d1097dd029aee58843d75eb7b2b0bdfc73');
});
