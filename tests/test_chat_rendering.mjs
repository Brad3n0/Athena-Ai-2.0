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
