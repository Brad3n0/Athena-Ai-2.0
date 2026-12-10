import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Mic} from '../static/voice.js';
globalThis.MediaRecorder=class {
  static isTypeSupported(){return true;}
  constructor(){this.state='inactive';this.mimeType='audio/webm';}
  start(){this.state='recording';}
  stop(){this.state='inactive';this.ondataavailable?.({data:new Blob(['audio'])});this.onstop?.();}
};
const makeMic=()=>{const m=new Mic();m.stream={getAudioTracks:()=>[{readyState:'live'}]};m.level=()=>0.005;return m;};
test('quiet but nonzero microphone capture is not discarded',async()=>{
  const m=makeMic();
  const blob=await m.record({waitMs:450,maxMs:500});
  assert.ok(blob instanceof Blob);
});
test('aborted recordings never upload audio',async()=>{
  const m=makeMic(),abort=new AbortController();
  const p=m.record({signal:abort.signal});
  abort.abort();
  assert.equal(await p,null);
});
test('manual finish keeps a recorded utterance',async()=>{
  const m=makeMic();m.level=()=>0;
  const p=m.record();m.finish();
  assert.ok(await p instanceof Blob);
});
test('disconnected microphone gives a useful error',async()=>{
  const m=makeMic();m.stream=null;
  await assert.rejects(m.record(),/Microphone disconnected/);
});

test('fixed capture keeps audio independent of the browser level detector',async()=>{
  const m=makeMic();m.level=()=>0;
  const b=await m.record({fixed:true,maxMs:450});
  assert.ok(b instanceof Blob);
  assert.equal(m.lastCapture.peak,0);
  assert.ok(m.lastCapture.bytes>0);
});

test('brain-ready notification appears once for 2 seconds, including across page loads',async()=>{
  const {readFileSync}=await import('node:fs');
  const {runInNewContext}=await import('node:vm');
  const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
  const start=app.indexOf('function showBrainReadyOnce(){');
  const end=app.indexOf('\nfunction watchEngine(',start);
  assert.ok(start>=0&&end>start);
  const code=app.slice(start,end), calls=[], storage=new Map();
  const ctx=()=>({brainReadyShown:false,localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},toast:(...a)=>calls.push(a)});
  runInNewContext(code+'\nshowBrainReadyOnce();showBrainReadyOnce();',ctx());
  runInNewContext(code+'\nshowBrainReadyOnce();',ctx());
  assert.equal(calls.length,1);
  assert.equal(calls[0][2].ms,2000);
});
