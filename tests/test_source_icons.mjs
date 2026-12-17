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
test('offline evidence links are labeled as saved, not live retrieved',()=>{
  const s=sourcesFromTools([], {sources:[{n:1,kind:'saved',url:'https://example.com/cached',title:'Cached note'},{n:2,kind:'document',title:'notes.pdf'}]});
  assert.equal(s.length,1);assert.equal(s[0].read,false);assert.equal(sourceKind(s[0]),'Saved source (not live-verified)');
});
test('research panel distinguishes fallback and local evidence',()=>{
  const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
  const code=app.slice(app.indexOf('function researchEvent('),app.indexOf('function setResearch('));
  const {researchEvent,researchHtml}=new Function('escapeHtml','host','renderMarkdown',code+';return {researchEvent,researchHtml};')(String,String,String);
  const r={steps:[]};
  researchEvent(r,{step:'mode',mode:'online'});
  researchEvent(r,{step:'mode',mode:'offline',reason:'The web search provider is unavailable.'});
  researchEvent(r,{step:'sources',sources:[{n:1,kind:'document',title:'notes.pdf',date:'2026-12-17'}]});
  researchEvent(r,{step:'write'});
  const result=researchHtml({research:r,streaming:false},{querySelector:()=>null});
  assert.match(result,/Offline research · 1 local source/);
  assert.match(result,/The web search provider is unavailable/);
  assert.match(result,/Indexed document/);
  assert.match(result,/2026-12-17/);
});
test('local brand icons and unknown-domain fallback',()=>{
  assert.equal(sourceIcon('docs.github.com'),'source-icons/github.svg');
  assert.equal(sourceIcon('github.com.evil.example'),'');
  assert.equal(sourceIcon('unknown.example'),'');
  assert.equal(uniqueSourceHosts([{host:'a'},{host:'a'},{host:'b'},{host:'c'},{host:'d'}]).length,3);
});
test('quick lookup rotates actual search domains while waiting, then uses finalized evidence',()=>{
  const research={mode:'online',quick:true,steps:[{kind:'search',status:'done',results:[
    {url:'https://pokemon.com/',title:'Pokémon'},{url:'https://example.org/pokemon',title:'History'}
  ]}]};
  assert.equal(uniqueSourceHosts(sourcesFromTools([],research)).length,2);
  research.sources=[{url:'https://pokemon.com/',kind:'search',title:'Pokémon',icon:'data:image/png;base64,AAAA'}];
  const sources=sourcesFromTools([],research);
  assert.equal(sources.length,1);
  assert.equal(sourceKind(sources[0]),'Search result');
  assert.equal(sources[0].icon,'data:image/png;base64,AAAA');
  research.sources[0].icon='javascript:alert(1)';
  assert.equal(sourcesFromTools([],research)[0].icon,undefined);
});

test('sidebar tools precede the chat history and Echo connection controls exist',()=>{
 const html=readFileSync(new URL('../static/index.html',import.meta.url),'utf8');
 assert.ok(html.indexOf('id="openBrain"')<html.indexOf('id="chatList"'));
 assert.ok(html.indexOf('id="openSettings"')<html.indexOf('id="chatList"'));
 assert.match(html,/id="echoGmailPassword"[^>]*|type="password" id="echoGmailPassword"/);
 assert.match(html,/id="echoAllAccounts"/);
});
