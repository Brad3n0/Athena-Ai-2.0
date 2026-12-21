import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const app=readFileSync(new URL('../static/app.js',import.meta.url),'utf8');
const motion=readFileSync(new URL('../static/v2_motion.js',import.meta.url),'utf8').replaceAll('export ','');
const start=app.indexOf('async function generateReply(');
const source=app.slice(start,app.indexOf('// ------------------------------------------------------------',app.indexOf('  return reply;',start)));
const thinking=app.slice(app.indexOf('function splitThinking('),app.indexOf('// ---------------------------------------------- words under',app.indexOf('function splitThinking(')));
// Exercise the real reply function with a deterministic clock, mock DOM and mocked network.
const harness=new Function('scenario',`return (async()=>{${motion}\n${thinking}\n${source}
const chat={messages:[{role:"user",content:"hello"}],autoTitle:false};
const activeBrowserFrames=new WeakMap(), activeAgentFrames=new WeakMap(), activeAgentPointers=new WeakMap(), updateResearchPreviews=()=>{}, validBrowserFrame=e=>e.step==='browser_frame';
let agentMonitorMessage=null;
const startTeam=e=>({parallelBrowsers:!!e.parallel_browsers,workers:e.workers.map(w=>({...w,id:String(w.id)})),lead:{id:'lead',name:'Athena'}}),showAgentMonitor=m=>{agentMonitorMessage=m;},finishTeam=()=>{},refreshAgentMonitor=()=>{},validBrowserPointer=e=>e.step==='browser_pointer';
const state={chat,mode:"assistant",settings:{},status:{gameguard:{protected:!!scenario.protected}},voice:{},abort:null};
let clock=1,seq=0;const timers=new Map(),paints=[],saves=[];
const performance={now:()=>clock},document={hidden:false};
const setTimeout=(fn,ms)=>{const id=++seq;timers.set(id,true);Promise.resolve().then(()=>{if(timers.delete(id)){clock+=ms;fn();}});return id;};
const clearTimeout=id=>timers.delete(id);
class AbortController {constructor(){this.signal={aborted:false}}abort(){this.signal.aborted=true}}
const el={isConnected:true,classList:{add(){}},dataset:{idx:"1"}};
let mounted=el;const thread={append(e){mounted=e;}};
const $=q=>q===".thread"?thread:mounted,messagesEl={};
const messageEl=()=>mounted,markLast=()=>{},scrollBottom=()=>{},renderMessages=()=>{},currentModel=()=>"test";
const assistantPresentation=()=>true,statusKind=()=>"chat",updateComposerButtons=()=>{},motionOff=()=>!!scenario.reduced;
const updateAssistantEl=(e,m,p)=>{
  paints.push({text:(p||splitThinking(m)).content,streaming:m.streaming,clock,rebound:e!==el});
  if(paints.filter(x=>x.text).length===3){
    if(scenario.stop)state.abort?.abort();
    if(scenario.switch){el.isConnected=false;state.chat={messages:[]};}
    if(scenario.rebuild){el.isConnected=false;mounted={...el,isConnected:true};}
  }
};
const speaker={reset(){},feed(){},say(){}},closeApproval=()=>{},sfx=()=>{},brainSignal=()=>{},toast=()=>{},canvasForChat=()=>null,refreshLoaded=()=>{},refreshDeckBadge=()=>{},smartTitle=()=>{},learnFrom=()=>{},saveChat=async(c)=>saves.push(c),applyCanvasReply=()=>{},autoPreview=()=>{},renderModelButton=()=>{},researchEvent=()=>{},stepText=()=>"",askApproval=()=>{},handleToolEvent=()=>{};
let idx=0;
const fetch=async url=>url==="/api/models/loaded"?{json:async()=>({unknown:true})}:{ok:true,body:{getReader:()=>({read:async()=>idx<scenario.chunks.length?{value:new TextEncoder().encode(scenario.chunks[idx++]),done:false}:{done:true},cancel:async()=>{},releaseLock(){}})}};
const reply=await generateReply();
return {paints,saved:saves[0]===chat,reply:reply.content,error:reply.error||null,cleaned:state.abort===null,frameCleared:!activeBrowserFrames.has(reply),teamFrameCount:activeAgentFrames.get(reply)?.size||0,teamPointerCount:activeAgentPointers.get(reply)?.size||0,persisted:JSON.stringify(saves)};
})();`);
const str="This is a complete response that should appear gradually, not all at once. 😀";
const token=x=>JSON.stringify({type:"token",content:x});
const done=JSON.stringify({type:"done",stats:{}});
const teamRows=[{type:'agent_team',parallel_browsers:true,workers:[1,2,3,4].map(id=>({id,name:'Agent '+id}))},
 ...[1,2,3,4].flatMap(id=>[{type:'research',step:'browser_pointer',agent_id:String(id),x:.2*id,y:.3,url:'https://example.com/'+id},
 {type:'research',step:'browser_frame',agent_id:String(id),image:'/9j/SECRETFRAME',url:'https://example.com/'+id}])];
const cases=[
  {name:"four independent previews are transient",chunks:[teamRows.map(e=>JSON.stringify(e)).join('\n')+'\n'+token(str)+'\n'+done],expected:str,team:true},
  {name:"browser preview not saved",chunks:[JSON.stringify({type:'research',step:'browser_frame',image:'/9j/SECRETFRAME',url:'https://example.com'})+'\n'+token(str)+'\n'+done],expected:str},
  {name:"single burst",chunks:[token(str)+"\n"+done+"\n"],expected:str},
  {name:"fragmented events / final line",chunks:[token("Hello ").slice(0,8),token("Hello ").slice(8)+"\n"+token("world").slice(0,7),token("world").slice(7)+"\n"+done],expected:"Hello world"},
  {name:"GameGuard",chunks:[token(str)+"\n"+done],protected:true,expected:str},
  {name:"view rebuilt",chunks:[token(str)+"\n"+done],rebuild:true,expected:str},
  {name:"Stop",chunks:[token(str)+"\n"+done],stop:true,expected:str},
  {name:"switch chat",chunks:[token(str)+"\n"+done],switch:true,expected:str},
  {name:"reduced motion",chunks:[token(str)+"\n"+done],reduced:true,expected:str},
  {name:"empty reply",chunks:[done],expected:""},
  {name:"truncated stream",chunks:[token("Partial answer")],expected:"Partial answer",interrupted:true},
  {name:"retry",chunks:[token("bad")+"\n",JSON.stringify({type:"retry"})+"\n",token("correct")+"\n"+done],expected:"correct"}
];
for(const c of cases)test(c.name,async()=>{
  const r=await harness(c);
  const unique=new Set(r.paints.filter(x=>x.streaming&&x.text).map(x=>x.text));
  assert.equal(r.reply,c.expected);
  assert.ok(r.saved&&r.cleaned&&r.frameCleared);assert.ok(!r.persisted.includes('SECRETFRAME'));
  if(c.team){assert.equal(r.teamFrameCount,4);assert.equal(r.teamPointerCount,4);}
  if(c.name==="empty reply")assert.ok(r.error);else if(c.interrupted)assert.match(r.error,/Connection ended/);else assert.equal(r.error,null);
  if(!c.reduced&&!c.switch&&!c.interrupted&&c.name!=="empty reply")assert.ok(unique.size>1);
  if(c.rebuild)assert.ok(r.paints.some(x=>x.rebound));
  if(!c.switch)assert.equal(r.paints.at(-1).streaming,false);
});


test('a completed large answer does not wait for seconds of cosmetic typing',async()=>{
  const large='Complete answer. '.repeat(1000);
  const r=await harness({chunks:[token(large)+'\n'+done]});
  assert.equal(r.reply,large);
  assert.equal(r.paints.at(-1).text,large);
  assert.ok(r.paints.at(-1).clock-r.paints[0].clock<300);
  assert.ok(r.paints.some(p=>p.streaming&&p.text.length<large.length));
});
