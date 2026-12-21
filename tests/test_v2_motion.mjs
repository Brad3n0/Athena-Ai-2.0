import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const src=await readFile(new URL('../static/v2_motion.js',import.meta.url),'utf8');
const {nextReveal,readChatEvents,coalesceUpdates}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
const text='A'.repeat(1000);
let n=0,steps=0;
while(n<text.length){
  const next=nextReveal(text,n,false,32);
  assert.ok(next>n&&next<=text.length);
  assert.ok(next-n<=769);
  if(text.length-n<=320)assert.ok(next-n<=13);
  n=next;
  assert.ok(++steps<1100);
}
assert.ok(steps>25&&steps<100,'a whole response should never appear in one frame');
assert.equal(nextReveal('hello',0,false,32),1);
assert.equal(nextReveal('hello',0,true),5);
assert.equal(nextReveal('new',50),3);
assert.equal(nextReveal('😀Z',0,false,32),2);
assert.equal(nextReveal('',0),0);
const wire=new TextEncoder().encode('{"type":"token","content":"😀"}\n{"type":"done"}');
const body=new ReadableStream({start(c){for(const b of wire)c.enqueue(Uint8Array.of(b));c.close();}});
const events=[];
for await(const event of readChatEvents(body))events.push(event);
assert.deepEqual(events,[{type:'token',content:'😀'},{type:'done'}]);
assert.equal(body.locked,false);
console.log('Motion and fragmented UTF-8 stream tests passed');

let large=0, largeFrames=0;
const burst='Z'.repeat(10000);
while(large<burst.length){large=nextReveal(burst,large,false,32);assert.ok(++largeFrames<150);}
assert.equal(large,burst.length);


// Fifty cursor/frame events per lane share one paint while storing each
// lane's latest observation independently. A cancelled timer can't repaint.
const lanes=new Map(), jobs=new Map();let jobId=0, paints=0, observed;
const coalescer=coalesceUpdates(()=>{paints++;observed=new Map(lanes)},()=>32,
 (fn,ms)=>{assert.equal(ms,32);jobs.set(++jobId,fn);return jobId},id=>jobs.delete(id));
for(let frame=0;frame<50;frame++)for(let lane=1;lane<=4;lane++){
  lanes.set(lane,frame);coalescer.schedule();
}
assert.equal(jobs.size,1);
const flush=()=>{const callbacks=[...jobs.values()];jobs.clear();callbacks.forEach(fn=>fn());};
flush();assert.equal(paints,1);assert.deepEqual([...observed.values()],[49,49,49,49]);
coalescer.schedule();coalescer.cancel();flush();assert.equal(paints,1);
coalescer.schedule();flush();assert.equal(paints,2);
