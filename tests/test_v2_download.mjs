import test from 'node:test';
import assert from 'node:assert/strict';
import {saveStudioFile} from '../static/v2_download.mjs';
const id='a'.repeat(32), job={id,download:'/api/v2/files/'+id};
test('confirmed local copy does not trigger a second download',async()=>{
 let calls=0;
 assert.equal(await saveStudioFile(job,async(p,m,d)=>{assert.equal(p,'v2/files/'+id+'/save-downloads');assert.equal(m,'POST');return {saved_to:'Downloads/test.pptx',message:'Saved'}},()=>calls++),'Saved');
 assert.equal(calls,0);
});
test('old server 405 or 404 falls back to existing browser download',async()=>{
 for(const status of [405,404]){
  let url;
  const text=await saveStudioFile(job,async()=>{throw Object.assign(new Error('unsupported'),{status})},p=>url=p);
  assert.equal(url,job.download);assert.match(text,/Browser download requested/);assert.doesNotMatch(text,/Saved to/);
 }
});
test('permission errors and unconfirmed saves are not called success',async()=>{
 for(const status of [400,401,403,500]){
  await assert.rejects(saveStudioFile(job,async()=>{throw Object.assign(new Error('failure'),{status})},()=>assert.fail('unexpected download')),/failure/);
 }
 await assert.rejects(saveStudioFile(job,async()=>({message:'done'}),()=>assert.fail('unexpected download')),/did not confirm/);
 await assert.rejects(saveStudioFile({...job,download:'/bad'},async()=>assert.fail('unexpected API'),()=>assert.fail('unexpected download')),/No verified/);
});
