import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { chromium } from 'playwright';
const app=readFileSync('static/app.js','utf8');
const slice=(a,b)=>{const i=app.indexOf(a),j=app.indexOf(b,i+1);assert.ok(i>=0&&j>i);return app.slice(i,j);};
const source=[
  slice('function messageEl(', 'function splitThinking('),
  slice('function splitThinking(', '// ---------------------------------------------- words under'),
  slice('function sourceIconHtml(', 'function fmtTime('),
  app.slice(app.indexOf('async function generateReply('),app.indexOf('/** Her summary',app.indexOf('async function generateReply(')))
].join('\n');
const server=createServer((req,res)=>{
  const path=new URL(req.url,'http://localhost').pathname;
  if(path==='/'){res.setHeader('Content-Type','text/html');res.end('<!doctype html><html><link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/polish.css"><body><div id="messages"><div class="thread"></div></div></body></html>');return;}
  try{if(!/^\/[\w./-]+$/.test(path)||path.includes('..'))throw Error('path');res.setHeader('Content-Type',path.endsWith('.css')?'text/css':'text/javascript');res.end(readFileSync('static'+path));}catch{res.statusCode=404;res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
let browser;
try{
  browser=await chromium.launch({headless:true});
  const page=await browser.newPage();
  await page.goto('http://127.0.0.1:'+server.address().port);
  const result=await page.evaluate(async source=>{
    const {nextReveal,readChatEvents}=await import('/v2_motion.js');
    const {renderMarkdown}=await import('/markdown.js');
    const {assistantPresentation,sourcesFromTools,suggestions,sourceIcon,uniqueSourceHosts,sourceKind}=await import('/v2_chat.js');
    const {renderAnswer,richCopy}=await import('/v2_rich.js');
    const {updateMessageParts,toolOutcome}=await import('/v2_message_parts.mjs');
    // The actual app functions execute with real DOM, native browser timers and mocked model output.
    const run=new Function('nextReveal','readChatEvents','renderMarkdown','assistantPresentation','sourcesFromTools','suggestions','renderAnswer','richCopy','updateMessageParts','toolOutcome','sourceIcon','uniqueSourceHosts','sourceKind',`
      const state={chat:{messages:[{role:'user',content:'Hello'}],autoTitle:false},mode:'assistant',settings:{persona:'assistant'},status:{gameguard:{protected:false}},voice:{},abort:null};
      const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
      const messagesEl=$('#messages'), noop=()=>{}, escapeHtml=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
      const ICONS={},pdfFiles=new Set(),logoSvg=()=>'',markLast=noop,scrollBottom=noop,renderMessages=noop,currentModel=()=>'mock-model',statusKind=()=>'chat',updateComposerButtons=noop,motionOff=()=>false;
      const speaker={reset:noop,feed:noop,say:noop},closeApproval=noop,sfx=noop,brainSignal=noop,toast=noop,canvasForChat=()=>null,refreshLoaded=noop,refreshDeckBadge=noop,smartTitle=noop,learnFrom=noop,applyCanvasReply=noop,autoPreview=noop,renderModelButton=noop,researchEvent=noop,stepText=noop,askApproval=noop,handleToolEvent=noop,fmtTime=()=>'',shownModel=x=>x,typingHtml=()=>'<span>Thinking</span>',hydrateStudy=noop,hydrateGraphs=noop,thinkingNow=()=>'',stepHtml=noop;
      const activeBrowserFrames=new WeakMap(), updateResearchPreviews=noop, validBrowserFrame=()=>false;
      let saved=null;const saveChat=async c=>{saved=c;};
      const summaryFor=()=>null;
      const answer='Athena is responding normally, one character at a time. 😀';
      const fetch=async url=>url==='/api/models/loaded'?{json:async()=>({unknown:true})}:new Response(new ReadableStream({start(c){c.enqueue(new TextEncoder().encode(JSON.stringify({type:'token',content:answer})+'\\n'+JSON.stringify({type:'done',stats:{}})));c.close();}}));
      `+source+`
      return async()=>{
        const frames=[];
        const observer=new MutationObserver(()=>{const text=$('.assistant .md')?.textContent||'';if(text&&frames.at(-1)!==text)frames.push(text);});
        observer.observe(messagesEl,{subtree:true,childList:true,characterData:true});
        const reply=await generateReply();
        await new Promise(r=>setTimeout(r,50));
        observer.disconnect();
        return {frames:frames.length,first:frames[0],last:$('.assistant .md')?.textContent?.trim(),expected:answer,saved:saved===state.chat,complete:reply.streaming===false&&!state.abort,actions:!!$('.assistant [data-msg-act="copy"]')};
      };
    `);
    return await run(nextReveal,readChatEvents,renderMarkdown,assistantPresentation,sourcesFromTools,suggestions,renderAnswer,richCopy,updateMessageParts,toolOutcome,sourceIcon,uniqueSourceHosts,sourceKind)();
  },source);
  assert.ok(result.frames>10,JSON.stringify(result));
  assert.ok(result.first.length<result.expected.length);
  assert.equal(result.last,result.expected);
  assert.ok(result.saved&&result.complete&&result.actions);
  console.log('Browser chat smoke test passed:',JSON.stringify(result));
}finally{await browser?.close();server.close();}
