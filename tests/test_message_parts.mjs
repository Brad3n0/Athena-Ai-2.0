import test from 'node:test';
import assert from 'node:assert/strict';
import {updateMessageParts,toolOutcome} from '../static/v2_message_parts.mjs';

// Minimal deterministic DOM double: verifies keyed node identity, ordering,
// parsing counts, detail state and focus. Real browser coverage lives in
// browser_boot_smoke.mjs.
const makeDocument=()=>{
  const doc={activeElement:null,createElement:()=>new Node(doc)};
  class Node {
    constructor(doc){this.ownerDocument=doc;this.dataset={};this.children=[];this._html='';this.parses=0;this.parts=[];this.controls=[];}
    get firstElementChild(){return this.children[0]??null;}
    get nextElementSibling(){return this.parent?.children[this.parent.children.indexOf(this)+1]??null;}
    insertBefore(n,c){if(n===c)return;n.remove();const i=c?this.children.indexOf(c):this.children.length;assert.ok(i>=0);this.children.splice(i,0,n);n.parent=this;}
    remove(){if(this.parent){this.parent.children.splice(this.parent.children.indexOf(this),1);this.parent=null;}}
    get innerHTML(){return this._html;}
    set innerHTML(s){
      this._html=s;this.parses++;
      this.parts=s.includes('<details')?[{dataset:{id:'details-1'},open:false,className:'example'}]:[];
      this.controls=s.includes('<button')?[{tagName:'BUTTON',textContent:'Inspect',getAttribute:()=>null,focus:()=>{doc.activeElement=this.controls[0];}}]:[];
    }
    querySelectorAll(s){return s==='details'?this.parts:this.controls;}
  }
  return doc;
};
test('live tokens leave tool/source nodes mounted, with their original state',()=>{
  const doc=makeDocument(), root=doc.createElement();
  const tool='<details><button>Inspect</button></details>';
  const parts=[['tools',tool],['answer','hello'],['sources','<details>Links</details>']];
  assert.deepEqual([...updateMessageParts(root,parts)],['tools','answer','sources']);
  const [t,a,s]=root.children;
  t.parts[0].open=true;t.controls[0].focus();
  assert.deepEqual([...updateMessageParts(root,[['tools',tool],['answer','hello world'],['sources','<details>Links</details>']])],['answer']);
  assert.equal(root.children[0],t);assert.equal(root.children[1],a);assert.equal(root.children[2],s);
  assert.equal(t.parses,1);assert.equal(s.parses,1);assert.equal(a.parses,2);
  assert.equal(t.parts[0].open,true);assert.equal(doc.activeElement,t.controls[0]);
  updateMessageParts(root,[['tools',tool+' new result'],['answer','hello world']]);
  assert.equal(t.parts[0].open,true);assert.equal(doc.activeElement,t.controls[0]);
  assert.deepEqual(root.children,[t,a]);
  updateMessageParts(root,[['answer','hello world'],['tools',tool]]);
  assert.deepEqual(root.children,[a,t]);
});
test('tool outcomes do not confuse denials, failures or queued jobs with completion',()=>{
  for(const [result,expected] of [[null,'running'],[{denied:true},'denied'],[{error:'oops'},'failed'],[{exit_code:1},'failed'],[{timed_out:true},'failed'],[{status:'cancelled'},'failed'],[{success:false},'failed'],[{status:'queued'},'pending'],[{exit_code:0},'returned'],[{status:'done'},'returned']]){
    assert.equal(toolOutcome(result),expected);
  }
});
