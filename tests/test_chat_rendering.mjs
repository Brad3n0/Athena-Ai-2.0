import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
test('DOM list operations use the multi-element selector',()=>{
  assert.ok(app.includes("$$('.followups',thread).forEach"));
  assert.ok(app.includes("$$('#modeSwitch button').forEach"));
  assert.doesNotMatch(app,/(^|[^$])\$\([^\n]*?\)\.forEach\(/m);
});
test('stream rendering rebinds detached elements and flushes the final reply',()=>{
  const stream=app.slice(app.indexOf('async function generateReply('),app.indexOf('async function generateReply(')+16000);
  assert.ok(stream.includes('function liveElement()'));
  assert.ok(stream.includes('if (el?.isConnected) return el;'));
  assert.ok(stream.includes('const live=liveElement();'));
  const completion=stream.slice(stream.indexOf('} finally {'));
  assert.ok(completion.includes('reply.streaming = false;'));
  assert.ok(completion.includes('if(live) updateAssistantEl(live, reply);'));
  assert.ok(completion.indexOf('if(live) updateAssistantEl(live, reply);') < completion.indexOf('await saveChat(chat);'));
});

test('latest chat selection wins and a failed list refresh preserves chats',async()=>{
  const list=app.slice(app.indexOf('let chatListVersion='),app.indexOf('function toggleSidebar',app.indexOf('let chatListVersion=')));
  const open=app.slice(app.indexOf('async function openChat(id)'),app.indexOf('async function saveChat',app.indexOf('async function openChat(id)')));
  const run=new Function(`return (async()=>{
    const state={chat:{id:"old"},chats:[{id:"keep"}]};let chatLoadVersion=0;
    const pending=[];const api=()=>new Promise((resolve,reject)=>pending.push({resolve,reject}));
    const noop=()=>{};const stopGenerating=noop,rememberModeChat=noop,animateSwap=noop,setMode=noop,renderMessages=noop,renderSidebar=noop,syncCanvas=noop,renderWorkspaceChip=noop,isNarrow=()=>false,toggleSidebar=noop,toast=noop;
    ${list}\n${open}
    const first=openChat("first"),second=openChat("second");
    pending[1].resolve({id:"second"});await second;
    pending[0].resolve({id:"first"});await first;
    const refresh=loadChats();pending[2].reject(Error("offline"));await refresh;
    return {selected:state.chat.id,visible:state.chats[0].id};
  })();`);
  const result=await run();
  assert.equal(result.selected,'second');
  assert.equal(result.visible,'keep');
});
