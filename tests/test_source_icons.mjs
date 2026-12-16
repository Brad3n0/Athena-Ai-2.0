import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const js=readFileSync(new URL('../static/v2_chat.js',import.meta.url),'utf8');
const {sourcesFromTools,sourceIcon,uniqueSourceHosts,sourceKind}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('real sources only, deduplicated, retrieved pages prioritized',()=>{
  const s=sourcesFromTools([
    {name:'web_search',result:{results:[{url:'https://github.com/a#anchor',title:'Search'},{url:'javascript:alert(1)'},{url:'https://example.com/b'}]}},
    {name:'read_webpage',result:{url:'https://github.com/a',title:'Read'}},
    {name:'search_atlas',result:{results:[{url:'https://python.org/',title:'Python'}]}},
    {name:'web_search',result:{error:'failed',results:[{url:'https://bad.example'}]}}
  ]);
  assert.equal(s.length,3);assert.equal(s[0].title,'Read');assert.equal(sourceKind(s[0]),'Page retrieved');
  assert.equal(sourceKind(s.find(x=>x.host==='python.org')),'Atlas reference');
});
test('deep research includes completed evidence only',()=>{
  const s=sourcesFromTools([], {steps:[{kind:'read',status:'skip',url:'https://example.com/skip'},{kind:'read',status:'done',n:1,url:'https://example.com/ok'}]});
  assert.equal(s.length,1);assert.equal(s[0].read,true);assert.deepEqual(sourcesFromTools([]),[]);
});
test('local brand icons and unknown-domain fallback',()=>{
  assert.equal(sourceIcon('docs.github.com'),'source-icons/github.svg');
  assert.equal(sourceIcon('github.com.evil.example'),'');
  assert.equal(sourceIcon('unknown.example'),'');
  assert.equal(uniqueSourceHosts([{host:'a'},{host:'a'},{host:'b'},{host:'c'},{host:'d'}]).length,3);
});
