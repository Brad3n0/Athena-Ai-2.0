import {test} from 'node:test';
import assert from 'node:assert/strict';
import {buildDiagram} from '../static/diagram_studio.mjs';
test('valid diagrams are local, escaped and contain all nodes',()=>{
 const svg=buildDiagram('A & B',['First','<script>alert(1)</script>','Last'],'vertical');
 assert.match(svg,/A &amp; B/);assert.match(svg,/&lt;script&gt;/);
 assert.ok(!svg.includes('<script>'));assert.match(svg,/Last/);
 assert.equal((svg.match(/marker-end=/g)||[]).length,2);
});
test('horizontal diagram has a viewBox and connectors',()=>{
 const svg=buildDiagram('Steps',['Start','Finish'],'horizontal');
 assert.match(svg,/viewBox="0 0 640 230"/);assert.match(svg,/marker-end/);
});
test('invalid count or oversized labels are rejected',()=>{
 assert.throws(()=>buildDiagram('Title',['one']));
 assert.throws(()=>buildDiagram('Title',['one','a'.repeat(91)]));
});
