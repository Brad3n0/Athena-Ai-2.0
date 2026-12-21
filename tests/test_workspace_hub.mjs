import assert from 'node:assert/strict';
import {studioFiles,spaceProjects,echoStyle,echoStatus,SPACE_TEMPLATES} from '../static/workspace_hub.mjs';
import {validBrowserFrame,validBrowserPointer,setBrowserPreview,setAgentBrowserGrid} from '../static/browser_preview.mjs';
import {readFileSync} from 'node:fs';
const job={id:'c'.repeat(32),status:'done',payload:{title:'Physics Notes',format:'docx'},result:{format:'docx'},download:'/api/v2/files/'+'c'.repeat(32),file_path:'C:\\Athena\\notes.docx'};
assert.deepEqual(studioFiles([job], 'notes physics', 'docx'),[job]);
assert.deepEqual(studioFiles([job], 'notes', 'pdf'),[]);
assert.deepEqual(studioFiles([job,{...job,status:'queued'},{...job,download:'https://unverified.example'},{...job,result:{format:'text'}}]),[job]);
assert.deepEqual(spaceProjects([{id:'a',name:'School'},{id:'b',name:'Code'}],'school'),[{id:'a',name:'School'}]);
assert.equal(echoStyle('invalid'),'gold');assert.equal(echoStyle('blue'),'blue');
assert.deepEqual(echoStatus({background_paused:true,active:true}),['paused','New tasks paused']);
assert.deepEqual(echoStatus({active:true}),['working','Working on a task']);
assert.equal(echoStatus({counts:{queued:2}})[0],'queued');
assert.equal(echoStatus({protect:true})[0],'protected');
assert.equal(SPACE_TEMPLATES.tracker.format,'xlsx');
assert.match(SPACE_TEMPLATES.tracker.text,/Monday/);
assert.equal(SPACE_TEMPLATES.slides.format,'pptx');
const frame={step:'browser_frame',image:'/9j/AA==',url:'https://example.com/'};
assert.equal(validBrowserFrame(frame),true);
assert.equal(validBrowserFrame({...frame,image:'javascript:alert(1)'}),false);
assert.equal(validBrowserFrame({...frame,image:'/9j/'+'A'.repeat(200000)}),false);
const img={src:'',removeAttribute(){this.src='';}},label={textContent:''};
const root={hidden:true,querySelector(sel){return sel==='img'?img:label;}};
setBrowserPreview(root,frame);assert.equal(root.hidden,false);assert.equal(label.textContent,'example.com');assert.match(img.src,/^data:image\/jpeg;base64,/);
setBrowserPreview(root,null);assert.equal(root.hidden,true);assert.equal(img.src,'');
setBrowserPreview(root,frame);assert.equal(root.hidden,false);assert.match(img.src,/^data:image\/jpeg;base64,/);
// A late decode must never flash stale frames after stop or build a queue.
const decodeResolvers=[];
globalThis.Image=class {decode(){return new Promise(resolve=>decodeResolvers.push(resolve));}};
setBrowserPreview(root,null);
const second={...frame,image:'/9j/Ag=='};
const third={...frame,image:'/9j/Aw=='};
setBrowserPreview(root,frame);
setBrowserPreview(root,second);
setBrowserPreview(root,third);
assert.equal(decodeResolvers.length,1);
assert.equal(img.src,'');
decodeResolvers.shift()();
await new Promise(resolve=>setTimeout(resolve,0));
assert.equal(label.textContent,'example.com');
assert.equal(decodeResolvers.length,1); // second was dropped, third is newest
decodeResolvers.shift()();
await new Promise(resolve=>setTimeout(resolve,0));
assert.equal(img.src,'data:image/jpeg;base64,'+third.image);
const otherRole={...frame,url:'https://another.example.com/',agentId:'2',actor:'Research'};
setBrowserPreview(root,otherRole);
setBrowserPreview(root,third); // stay on the current role, discard old role decode
decodeResolvers.shift()();
await new Promise(resolve=>setTimeout(resolve,0));
assert.equal(img.src,'data:image/jpeg;base64,'+third.image);
setBrowserPreview(root,second);
setBrowserPreview(root,null);
decodeResolvers.shift()();
await new Promise(resolve=>setTimeout(resolve,0));
assert.equal(root.hidden,true);assert.equal(img.src,'');assert.equal(label.textContent,'');
delete globalThis.Image;
// The selected agents receive independent actual frames, not a shared image.
class MockElement {
  constructor(tag){this.tag=tag;this.children=[];this.style={};this.dataset={};this.hidden=false;this.src='';this.attributes={};this.ownerDocument=mockDoc;}
  append(...children){for(const child of children){child.parent=this;this.children.push(child);}}
  replaceChildren(){this.children=[];}
  remove(){this.parent.children=this.parent.children.filter(child=>child!==this);}
  removeAttribute(name){if(name==='src')this.src='';}
  setAttribute(k,v){this.attributes[k]=v;}
  querySelector(sel){const match=child=>sel==='img'?child.tag==='img':sel==='[data-browser-viewport]'?'browserViewport' in child.dataset:'previewLabel' in child.dataset;
    for(const child of this.children){if(match(child))return child;const found=child.querySelector(sel);if(found)return found;}
    return null;
  }
}
const mockDoc={createElement:tag=>new MockElement(tag),createElementNS:(ns,tag)=>new MockElement(tag)};
const grid=new MockElement('div');
const workers=[{id:'1',name:'Planner',status:'running'},{id:'2',name:'Research',status:'running'},{id:'3',name:'Quality',status:'running'},{id:'4',name:'Reviewer',status:'running'}];
const laneFrames=new Map([['1',frame],['2',otherRole],['3',second],['4',third]]);
const pointers=new Map([...laneFrames].map(([id,f],i)=>[id,{url:f.url,x:.1+i*.15,y:.3}]));
assert.equal(validBrowserPointer({step:'browser_pointer',...pointers.get('1')}),true);
assert.equal(validBrowserPointer({step:'browser_pointer',url:frame.url,x:2,y:.3}),false);
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers);
const tiles=[...grid._athenaTiles.values()];
const [tile1,tile2,tile3,tile4]=tiles;
assert.equal(grid.children.length,4);assert.equal(grid.hidden,false);
assert.equal(tile1.figure.querySelector('img').src,'data:image/jpeg;base64,'+frame.image);
assert.match(tile2.figure.querySelector('[data-preview-label]').textContent,/another.example.com/);
const layers=tiles.map(tile=>tile.figure.querySelector('[data-browser-viewport]')._athenaCursorLayer);
assert.equal(new Set(layers.map(layer=>layer._athenaPath.attributes.fill)).size,4);
assert.equal(new Set(layers.map(layer=>layer._athenaPath.attributes.transform)).size,4);
assert.ok(layers.every(layer=>layer.style.visibility==='visible'));
const oldPosition=layers[0]._athenaPath.attributes.transform;
pointers.set('1',{url:frame.url,x:.8,y:.6});
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers);
assert.notEqual(layers[0]._athenaPath.attributes.transform,oldPosition);
assert.equal(grid._athenaTiles.get('1'),tile1);
// A pointer from another page must not appear over an old screenshot.
laneFrames.set('2',third);setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers);
assert.equal(layers[1].style.visibility,'hidden');
pointers.set('2',{url:third.url,x:.4,y:.2});
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers);
assert.equal(layers[1].style.visibility,'visible');
laneFrames.delete('1');workers[0].status='complete';
laneFrames.delete('3');workers[2].status='queued';
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers);
assert.equal(tile1.figure.hidden,true);assert.equal(tile2.figure.hidden,false);
assert.equal(tile3.placeholder.textContent,'Waiting for a browser slot');
assert.equal(layers[0].style.visibility,'hidden');
assert.equal(tile4.figure.hidden,false);
setAgentBrowserGrid(grid,{workers},laneFrames,false);assert.equal(grid.hidden,true);assert.equal(grid.children.length,0);assert.equal(tile2.figure.querySelector('img').src,'');
const html=readFileSync(new URL('../static/index.html',import.meta.url),'utf8');
for(const id of ['echoActivity','echoFiles','echoCustomize','v2TabSpace','spaceFiles','spaceProjects','agentBrowserPreview','agentBrowserGrid','agentMonitorAll'])assert.equal(html.split('id="'+id+'"').length-1,1);
console.log('Echo status, Space file validation and filtering, templates and safe transient browser preview passed.');
