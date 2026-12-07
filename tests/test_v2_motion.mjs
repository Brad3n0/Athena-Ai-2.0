import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const src=await readFile(new URL('../static/v2_motion.js',import.meta.url),'utf8');
const {nextReveal}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
const text='A'.repeat(1000);
let n=0,steps=0;
while(n<text.length){const next=nextReveal(text,n);assert.ok(next>n&&next<=text.length);n=next;if(++steps>30)throw Error('slow catch-up');}
assert.equal(nextReveal('hello',0,true),5);
assert.equal(nextReveal('new',50),3);
assert.equal(nextReveal('A'.repeat(11)+'😀Z',0),13);
assert.equal(nextReveal('',0),0);
console.log('Motion helper tests passed');
