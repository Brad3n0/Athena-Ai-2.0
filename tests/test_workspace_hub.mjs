import assert from 'node:assert/strict';
import {studioFiles,spaceProjects,echoStyle,echoStatus,SPACE_TEMPLATES} from '../static/workspace_hub.mjs';
import {validBrowserFrame,validBrowserPointer,setBrowserPreview,setBrowserCursor,setAgentBrowserGrid} from '../static/browser_preview.mjs';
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
const workers=[{id:'1',name:'Planner',browserStrategy:'Focused scan',status:'running'},{id:'2',name:'Research',browserStrategy:'Deep discovery',status:'running'},{id:'3',name:'Quality',status:'running'},{id:'4',name:'Reviewer',status:'running'}];
const laneFrames=new Map([['1',frame],['2',otherRole],['3',second],['4',third]]);
const pointers=new Map([...laneFrames].map(([id,f],i)=>[id,{url:f.url,x:.1+i*.15,y:.3}]));
assert.equal(validBrowserPointer({step:'browser_pointer',...pointers.get('1')}),true);
assert.equal(validBrowserPointer({step:'browser_pointer',url:frame.url,x:2,y:.3}),false);
const selections=[];
const select=id=>selections.push(id);
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers,select);
const tiles=[...grid._athenaTiles.values()];
const [tile1,tile2,tile3,tile4]=tiles;
assert.equal(grid.children.length,4);assert.equal(grid.hidden,false);
assert.equal(tile1.figure.querySelector('img').src,'data:image/jpeg;base64,'+frame.image);
assert.match(tile2.figure.querySelector('[data-preview-label]').textContent,/another.example.com/);
const layers=tiles.map(tile=>tile.figure.querySelector('[data-browser-viewport]')._athenaCursorLayer);
assert.equal(new Set(layers.map(layer=>layer._athenaPath.attributes.fill)).size,4);
assert.equal(new Set(layers.map(layer=>layer._athenaPath.attributes.transform)).size,4);
assert.ok(layers.every(layer=>layer.style.visibility==='visible'));
assert.deepEqual(layers.map(layer=>layer._athenaText.textContent),['Agent 1','Agent 2','Agent 3','Agent 4']);
assert.ok(layers.every(layer=>layer._athenaText.attributes.fill===layer._athenaPath.attributes.fill));
assert.ok(layers.every(layer=>layer._athenaText.attributes['font-size']==='9'));
assert.ok(layers.every(layer=>layer._athenaText.attributes['font-weight']==='400'));
assert.ok(layers.every(layer=>layer._athenaText.attributes.style.includes('fill:'+layer._athenaPath.attributes.fill+'!important')&&layer._athenaText.attributes.style.includes('font-weight:400!important')));
assert.ok(layers.every(layer=>layer.attributes.style==='filter:none!important'));
assert.ok(layers.every(layer=>layer._athenaTag.children.length===1&&layer._athenaTag.children[0].tag==='text'));
assert.equal(tile1.name.textContent,'Agent 1 · Focused scan');
assert.equal(tile2.name.textContent,'Agent 2 · Deep discovery');
assert.equal(tile2.element.attributes.role,'button');
assert.match(tile2.element.attributes['aria-label'],/Enlarge Agent 2/);
assert.equal(tile2.element.tabIndex,0);
tile2.element.onclick();
let prevented=false;
tile4.element.onkeydown({key:'Enter',preventDefault(){prevented=true;}});
assert.equal(prevented,true);assert.deepEqual(selections,['2','4']);
tile3.element.onkeydown({key:'a',preventDefault(){throw Error('Unexpected preventDefault');}});
assert.deepEqual(selections,['2','4']);
const oldPosition=layers[0]._athenaPath.attributes.transform;
pointers.set('1',{url:frame.url,x:.8,y:.6});
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers,select);
assert.notEqual(layers[0]._athenaPath.attributes.transform,oldPosition);
tile1.element.onclick();assert.deepEqual(selections,['2','4','1']);
pointers.set('1',{url:frame.url,x:.99,y:.99});
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers,select);
const tagTransform=layers[0]._athenaTag.attributes.transform;
const coords=tagTransform.match(/translate\(([\d.]+) ([\d.]+)\)/);
assert.ok(Number(coords[1])<950&&Number(coords[2])<630);
assert.equal(grid._athenaTiles.get('1'),tile1);
// A pointer from another page must not appear over an old screenshot.
laneFrames.set('2',third);setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers,select);
assert.equal(layers[1].style.visibility,'hidden');
pointers.set('2',{url:third.url,x:.4,y:.2});
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers,select);
assert.equal(layers[1].style.visibility,'visible');
laneFrames.delete('1');workers[0].status='complete';
laneFrames.delete('3');workers[2].status='queued';
setAgentBrowserGrid(grid,{workers},laneFrames,true,pointers,select);
assert.equal(tile1.figure.hidden,true);assert.equal(tile2.figure.hidden,false);
assert.equal(tile3.placeholder.textContent,'Waiting for a browser slot');
assert.equal(layers[0].style.visibility,'hidden');
assert.equal(tile4.figure.hidden,false);
setAgentBrowserGrid(grid,{workers},laneFrames,false);assert.equal(grid.hidden,true);assert.equal(grid.children.length,0);assert.equal(tile2.figure.querySelector('img').src,'');
// Exercise the actual app's tile-click -> focused viewport -> all browsers
// wiring, rather than merely checking the presence of a clickable element.
const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const previewCode=app.slice(app.indexOf('function updateResearchPreviews('),app.indexOf('function refreshAgentMonitor('));
const monitorCode=app.slice(app.indexOf('function showAgentMonitor('),app.indexOf("$('#agentMonitorClose').onclick"));
const backCode=app.split('\n').find(line=>line.startsWith("$('#agentMonitorAll').onclick="));
const modalGrid=new MockElement('div'),largePreview=new MockElement('figure'),largeLabel=new MockElement('small'),largeViewport=new MockElement('div'),largeImg=new MockElement('img'),back=new MockElement('button');
largeLabel.dataset.previewLabel='';largeViewport.dataset.browserViewport='';largeViewport.append(largeImg);largePreview.append(largeLabel,largeViewport);
const dialog=new MockElement('dialog');dialog.open=false;dialog.showModal=()=>{dialog.open=true;};
const monitorNodes={'#agentBrowserGrid':modalGrid,'#agentBrowserPreview':largePreview,'#agentMonitorDlg':dialog,'#agentMonitorAll':back};
const liveMessage={streaming:true,agents:{parallelBrowsers:true,workers}};
const fullFrames=new Map([['1',frame],['2',otherRole],['3',second],['4',third]]);
const fullPointers=new Map([...fullFrames].map(([id,f])=>[id,{url:f.url,x:.2,y:.3}]));
const runMonitor=new Function('nodes','message','frames','pointers','setBrowserPreview','setBrowserCursor','setAgentBrowserGrid',`
  const $=key=>nodes[key];
  let agentMonitorMessage=null,agentMonitorRole='all';
  const activeBrowserFrames=new WeakMap(),activeAgentFrames=new WeakMap([[message,frames]]),activeAgentPointers=new WeakMap([[message,pointers]]);
  const refreshAgentMonitor=()=>updateResearchPreviews(agentMonitorMessage);
  ${previewCode}
  ${monitorCode}
  ${backCode}
  showAgentMonitor(message);
  return {refresh:refreshAgentMonitor,selected:()=>agentMonitorRole};
`);
const monitor=runMonitor(monitorNodes,liveMessage,fullFrames,fullPointers,setBrowserPreview,setBrowserCursor,setAgentBrowserGrid);
assert.equal(modalGrid.children.length,4);assert.equal(largePreview.hidden,true);
modalGrid._athenaTiles.get('2').element.onclick();
assert.equal(monitor.selected(),'2');assert.equal(dialog.dataset.browserFocus,'true');assert.equal(modalGrid.hidden,true);
assert.equal(largePreview.hidden,false);assert.equal(largeImg.src,'data:image/jpeg;base64,'+otherRole.image);
assert.equal(largeViewport._athenaCursorLayer._athenaText.textContent,'Agent 2');
assert.match(back.textContent,/Back to all 4 browsers/);
fullFrames.set('2',{...otherRole,image:third.image});monitor.refresh();
assert.equal(largeImg.src,'data:image/jpeg;base64,'+third.image);
back.onclick();
assert.equal(monitor.selected(),'all');assert.equal(dialog.dataset.browserFocus,'false');assert.equal(modalGrid.children.length,4);
assert.equal(largePreview.hidden,true);
const html=readFileSync(new URL('../static/index.html',import.meta.url),'utf8');
for(const id of ['echoActivity','echoFiles','echoCustomize','v2TabSpace','spaceFiles','spaceProjects','agentBrowserPreview','agentBrowserGrid','agentMonitorAll'])assert.equal(html.split('id="'+id+'"').length-1,1);
console.log('Echo status, Space file validation and filtering, templates and safe transient browser preview passed.');
