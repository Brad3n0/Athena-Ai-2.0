import test from 'node:test';
import assert from 'node:assert/strict';
import {ACCENTS, applyAccent, palette} from '../static/palette.js';
import {readFileSync} from 'node:fs';

const css = readFileSync(new URL('../static/style.css', import.meta.url), 'utf8');
const tokens = new Map();
for (const [theme, selector] of [['dark', ':root {'], ['light', ':root[data-theme="light"] {'], ['black', ':root[data-skin="black"] {']]) {
  const body = css.split(selector)[1].split('}')[0];
  tokens.set(theme, Object.fromEntries([...body.matchAll(/(--[\w-]+):\s*(#[0-9a-f]{6})(?:;|\b)/gi)].map(m=>[m[1],m[2]])));
}
tokens.set('black', {...tokens.get('dark'),...tokens.get('black')});
const rgb=hex=>hex.slice(1).match(/../g).map(x=>parseInt(x,16));
const luminance=hex=>rgb(hex).map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((v,x,i)=>v+x*[.2126,.7152,.0722][i],0);
const contrast=(a,b)=>(Math.max(luminance(a),luminance(b))+.05)/(Math.min(luminance(a),luminance(b))+.05);
const mix=(a,b,amount)=>'#'+rgb(a).map((x,i)=>Math.round(x*amount+rgb(b)[i]*(1-amount)).toString(16).padStart(2,'0')).join('');

test('theme text has readable contrast over standard surfaces',()=>{
  for(const [theme,t] of tokens) {
    for(const surface of ['--bg','--bg-side','--bg-elev','--bg-input','--bg-hover','--bg-active','--bubble']) {
      for(const ink of ['--text','--text-2','--text-3']){
        assert.ok(contrast(t[ink],t[surface])>=4.5,`${theme} ${ink} on ${surface}`);
      }
    }
  }
  assert.equal(tokens.get('black')['--bg'],'#000000');
});
test('all eleven accents switch consistently and remain legible in every theme',()=>{
  const properties=new Map();
  globalThis.document={documentElement:{dataset:{},style:{setProperty:(key,value)=>properties.set(key,value)}}};
  try{
    assert.equal(Object.keys(ACCENTS).length,11);
    for(const [theme,t] of tokens) {
      document.documentElement.dataset.theme=theme==='light'?'light':'dark';
      for(const [name,a] of Object.entries(ACCENTS)){
        applyAccent(name);
        const ink=properties.get('--accent');
        assert.equal(ink,theme==='light'?a.deep:a.accent);
        assert.equal(properties.get('--accent-rgb'),rgb(ink).join(', '));
        assert.equal(palette(),a,'original visuals still use the shared palette');
        for(const surface of ['--bg','--bg-side','--bg-elev','--bg-input']) {
          assert.ok(contrast(ink,t[surface])>=4.5,`${theme} ${name} on ${surface}`);
        }
        assert.ok(contrast(ink,t['--accent-ink'])>=4.5,`${theme} ${name} button ink`);
        const selected=mix(ink,t['--bg-elev'],theme==='light'?.10:.12);
        assert.ok(contrast(ink,selected)>=4.5,`${theme} ${name} selected surface`);
      }
    }
    applyAccent('__proto__');
    assert.equal(document.documentElement.dataset.accent,'gold');
    assert.equal(palette(),ACCENTS.gold);
  }finally{delete globalThis.document;}
});
