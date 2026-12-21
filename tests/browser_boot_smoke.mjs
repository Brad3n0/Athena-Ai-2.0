import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {chromium} from 'playwright';
const settings={setup_done:true,theme:'dark',accent:'gold',custom_v2_layout:'unified',keep_alive:'15m',preload_model:false,reduce_motion:true,update_check:false,tools_enabled:true,pc_enabled:true,files_enabled:true,screen_enabled:true,web_enabled:true,alerts_enabled:true,models:{assistant:'athena'}};
const model={name:'athena',size:6000000000,details:{family:'qwen3vl'}};
const saved={id:'test-chat',title:'Saved Florida history',mode:'assistant',model:'athena',messages:[{role:'user',content:'Hello'},{role:'assistant',content:'Hello!'}],updated:Date.now()/1000};
let engineAvailable=true, performanceMode='auto', studySets=[];
const fileId='a'.repeat(32);
const fakeFile={id:fileId,status:'done',payload:{kind:'studio',title:'Physics study notes',format:'docx'},download:'/api/v2/files/'+fileId,file_path:'C:/Athena/notes.docx',result:{format:'docx',message:'Created'},due:Date.now()/1000};
const project={id:'proj1',name:'School project',icon:'📁',chats:2};
const server=createServer((req,res)=>{
 const path=new URL(req.url,'http://localhost').pathname;
 if(path.startsWith('/api/')){
   if(path==='/api/settings'&&req.method==='PUT'){let body='';req.on('data',x=>body+=x);req.on('end',()=>{Object.assign(settings,JSON.parse(body));res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(settings));});return;}
   if(path==='/api/study/sets'){res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({sets:studySets}));return;}
   if(path==='/api/study/generate'&&req.method==='POST'){let body='';req.on('data',x=>body+=x);req.on('end',()=>{const q=JSON.parse(body);const set={id:'study1',title:'Cell energy',method:q.method,source:'Provided material',items:[{front:'Energy carrier?',back:'ATP'}]};studySets=[set];res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(set));});return;}
   if(path==='/api/v2/performance'&&req.method==='POST'){let body='';req.on('data',chunk=>body+=chunk);req.on('end',()=>{performanceMode=JSON.parse(body).mode;res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({mode:performanceMode,protected:performanceMode==='gaming',profile:performanceMode==='gaming'?'gaming':'assistant'}));});return;}
   if(path==='/api/events'){res.writeHead(200,{'Content-Type':'text/event-stream'});res.end(': connected\n\n');return;}
   const data={'/api/lock':{},'/api/settings':settings,'/api/status':{ollama:engineAvailable,ollama_url:'http://127.0.0.1:11435',engine:{mode:'builtin',in_use:true,state:engineAvailable?'ready':'off',brain_name:'ATH-X Lite'},gameguard:{protected:performanceMode==='gaming',mode:performanceMode,profile:performanceMode==='gaming'?'gaming':'assistant'}},'/api/models':{models:engineAvailable?[model]:[]},'/api/models/loaded':{models:['athena']},'/api/conversations':[saved],'/api/conversations/test-chat':saved,'/api/projects':[project],'/api/v2/jobs':{jobs:[fakeFile],studio_folder:'C:/Athena'},'/api/v2/profiles':{profiles:[]},'/api/v2/status':{resources:{cpu_percent:4,ram_percent:12},counts:{done:1},mode:'auto'},'/api/v2/echo/day':{reminders:[],outlook:{agenda:[],mail:[],status:'Not connected',accounts:[]}}, '/api/decks':{due:0,decks:[]},'/api/study/paths':{paths:[{id:'testpath',title:'Python basics',lessons:[{title:'Variables',done:false},{title:'Functions',done:true}]}]},'/api/wake':{available:true},'/api/wake/inputs':{devices:[]},'/api/desktop':{platform:'win32',autostart:false}}[path];
   if(data===undefined){res.writeHead(404,{'Content-Type':'application/json'});res.end('{}');return;}
   res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(data));return;
 }
 try{if(path.includes('..'))throw Error('path');const p=path==='/'?'/index.html':path;const ext=p.split('.').at(-1);
 res.setHeader('Content-Type',({html:'text/html',css:'text/css',js:'text/javascript',mjs:'text/javascript',svg:'image/svg+xml',png:'image/png',woff2:'font/woff2',woff:'font/woff'})[ext]||'application/octet-stream');res.end(readFileSync('static'+p));}catch{res.statusCode=404;res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));let browser;
try{
 browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1280,height:900}});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:'+server.address().port);
 await page.waitForFunction(()=>document.documentElement.dataset.bootReady==='true',{},{timeout:15000}).catch(e=>{throw Error('Full startup failed: '+errors.join('; ')+' '+e.message);});
 await page.waitForFunction(()=>document.querySelector('#chatList').textContent.includes('Saved Florida history'));
 assert.equal(await page.locator('html').getAttribute('data-layout'),'unified');
 const headingFonts=await page.evaluate(()=>{
   const root=document.documentElement, prior=root.dataset.layout;
   const selectors=['.brand > span:last-child','#v2WorkspaceTitle','.settings header h2','.drawer h2','.brain-title','#canvasText'];
   const results=[];
   for(const layout of ['unified','classic']){
     root.dataset.layout=layout;
     results.push({layout,body:getComputedStyle(document.body).fontFamily,fonts:selectors.map(sel=>{const node=document.querySelector(sel);return node?getComputedStyle(node).fontFamily:null;})});
   }
   root.dataset.layout=prior;
   return results;
 });
 for(const result of headingFonts)for(const f of result.fonts.filter(Boolean))assert.equal(f,result.body,result.layout+' interface font');
 assert.equal(await page.locator('link[href^="polish.css"]').count(),1);
 assert.equal(await page.locator('.topbar #sidebarPerfMode').count(),1);
 assert.equal(await page.locator('.sidebar #sidebarPerfMode').count(),0);
 assert.equal(await page.locator('#sidebarPerfMode').isVisible(),true);
 // Sidebar default pins, real More navigation, user customization and persistent choice.
 assert.deepEqual(await page.locator('#sidebarPinned > button').evaluateAll(nodes=>nodes.map(n=>n.id)),['openAgentTeam','openV2','openSaved','openGuide','openSettings']);
 assert.equal(await page.locator('.topbar #canvasBtn,.topbar #pdfBtn').count(),0);
 await page.locator('#unifiedWorkspaceToggle').click();
 assert.equal(await page.locator('#unifiedWorkspace #canvasBtn').isVisible(),true);
 assert.equal(await page.locator('#unifiedWorkspace #pdfBtn').isVisible(),true);
 await page.locator('#sidebarCustomize').click();
 await page.locator('#sidebarPinOptions input[value="openBrain"]').check();
 await page.locator('#sidebarCustomizeDlg button[value="save"]').click();
 assert.equal(await page.locator('#sidebarPinned #openBrain').isVisible(),true);
 await page.reload();
 await page.waitForFunction(()=>document.documentElement.dataset.bootReady==='true');
 assert.equal(await page.locator('#sidebarPinned #openBrain').isVisible(),true);
 await page.locator('#unifiedWorkspaceToggle').click();
 await page.locator('#sidebarCustomize').click();
 await page.locator('#sidebarResetPins').click();
 await page.locator('#sidebarCustomizeDlg button[value="save"]').click();
 assert.equal(await page.locator('#sidebarPinned #openBrain').count(),0);
 await page.locator('#unifiedWorkspaceToggle').click();
 await page.locator('#unifiedWorkspace #pdfBtn').click();
 assert.equal(await page.locator('#pdfView').isVisible(),true);
 await page.locator('#pdfView [data-pv="close"]').click();
 await page.locator('#unifiedWorkspaceToggle').click();
 await page.locator('#unifiedWorkspace #canvasBtn').click();
 assert.equal(await page.locator('#canvas').isVisible(),true);
 await page.locator('#canvasHead [data-cv="close"]').click();
 await page.locator('#modeSwitch [data-mode="code"]').click();
 await page.waitForFunction(()=>document.querySelector('#modeSwitch [data-mode="code"]').classList.contains('active'));
 await page.locator('#modeSwitch [data-mode="study"]').click();
 await page.waitForFunction(()=>document.querySelector('#modeSwitch [data-mode="study"]').classList.contains('active'));
 await page.locator('#modeSwitch [data-mode="assistant"]').click();
 await page.waitForFunction(()=>document.querySelector('#modeSwitch [data-mode="assistant"]').classList.contains('active'));
 // Apply saved appearance settings through the real UI, not DOM-only overrides.
 await page.locator('#openSettings').click();
 await page.locator('[data-tab="appearance"]').click();
 for (const [theme,skin,base] of [['light','','#ffffff'],['black','black','#000000'],['dark','','#171d28']]) {
   await page.locator('#setTheme').selectOption(theme);
   await page.waitForFunction(({theme,skin,base})=>document.documentElement.dataset.theme===(theme==='light'?'light':'dark')&&document.documentElement.dataset.skin===skin&&getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()===base,{theme,skin,base});
   for (const accent of ['silver','violet','gold']) {
     const saved=page.waitForResponse(r=>r.url().endsWith('/api/settings')&&r.request().method()==='PUT');
     await page.locator('#accentPicker [data-accent="'+accent+'"]').click();
     await saved;
     assert.equal(await page.locator('html').getAttribute('data-accent'),accent);
   }
 }
 await page.evaluate(()=>document.querySelector('#settings').close());
 await page.locator('#openAthenaHub').click();
 assert.ok(await page.locator('#athenaHub[open]').isVisible());
 assert.equal(await page.locator('#athenaHubGrid .hub-tile').count(),15);
 await page.locator('#athenaHubSearch').fill('multi agents');
 assert.equal(await page.locator('#athenaHubGrid .hub-tile').count(),1);
 await page.locator('[data-hub-pin="agents"]').click();
 assert.equal(await page.locator('#athenaHubPins [data-hub-route="agents"]').count(),1);
 assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('athena-hub-pins'))),['agents']);
 await page.locator('#closeAthenaHub').click();
 await page.locator('#athenaHubPins [data-hub-route="agents"]').click();
 await page.locator('#agentTeamDlg[open]').waitFor();
 await page.evaluate(()=>document.querySelector('#agentTeamDlg').close());
 await page.locator('#openAthenaHub').click();
 await page.locator('[data-hub-pin="agents"]').click();
 assert.equal(await page.locator('#athenaHubPins').isVisible(),false);
 await page.locator('#closeAthenaHub').click();
 assert.equal(await page.locator('.chat-item .chat-open').first().getAttribute('title'),'Saved Florida history');
 // Real DOM stability, focus and expansion during unrelated stream updates.
 assert.equal(await page.evaluate(async()=>{
   const {updateMessageParts}=await import('/v2_message_parts.mjs');
   const root=document.createElement('div');document.body.append(root);
   const tool='<details><summary>Inspect</summary><button type="button">Action</button></details>';
   updateMessageParts(root,[['tool',tool],['answer','First token']]);
   const original=root.firstElementChild, button=original.querySelector('button');
   original.querySelector('details').open=true;button.focus();
   updateMessageParts(root,[['tool',tool],['answer','First token and more']]);
   const preserved=original===root.firstElementChild&&document.activeElement===button&&original.querySelector('details').open&&getComputedStyle(original).display==='contents';
   root.remove();return preserved;
 }),true);
 for (const width of [1280, 390]) {
   await page.setViewportSize({width,height:800});
   assert.equal(await page.locator('.composer-row').evaluate(el=>el.scrollWidth<=el.clientWidth+2),true,'composer fits '+width);
   assert.equal(await page.locator('.topbar').evaluate(el=>el.scrollWidth<=el.clientWidth+2),true,'toolbar fits '+width);
   assert.equal(await page.locator('#sidebarPerfMode').isVisible(),true,'performance selector stays visible '+width);
 }
 await page.setViewportSize({width:1280,height:900});

 assert.match(await page.locator('#statusText').textContent(),/ATH-X Lite/);
 assert.ok(await page.locator('.welcome').isVisible(),'welcome visible');
 // Native selection changes (including programmatic settings updates) must change glow.
 const lengthGlow=await page.locator('#replyLengthBtn').evaluate(el=>{
   const initial=el.value, result={};
   for(const value of ['short','normal','detailed']){
     el.value=value;
     const style=getComputedStyle(el);
     result[value]={glow:style.getPropertyValue('--length-glow').trim(),height:style.height};
   }
   el.value=initial;
   return result;
 });
 assert.deepEqual(lengthGlow,{short:{glow:'255,255,255',height:'28px'},normal:{glow:'157,93,255',height:'28px'},detailed:{glow:'255,213,85',height:'28px'}});
 assert.equal(await page.locator('#unifiedToolsToggle').getAttribute('aria-label'),'Tools');
 assert.equal(await page.locator('#unifiedToolsToggle > span').isVisible(),false);
 console.log('Compact composer and all three response length glow states passed.');

 await page.locator('#newChat').click();
 assert.ok(await page.locator('.welcome').isVisible(),'new chat works');
 await page.locator('#topHelp').click();
 await page.waitForSelector('#helpGuide[open] .help-category-tile');
 assert.equal(await page.locator('#helpGuide .help-category-tile').count(),7);
 for(const [width,height] of [[1280,900],[390,600]]){
   await page.setViewportSize({width,height});
   const geometry=await page.locator('#helpGuide').evaluate(el=>{const r=el.getBoundingClientRect(),root=el.querySelector('#helpResults');return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,scrollWidth:root.scrollWidth,clientWidth:root.clientWidth,clientHeight:root.clientHeight};});
   assert.ok(geometry.x>=0&&geometry.y>=0&&geometry.right<=width+1&&geometry.bottom<=height+1,'guide fits viewport');
   assert.ok(geometry.clientHeight>80&&geometry.scrollWidth<=geometry.clientWidth+1,'guide scrolls vertically without horizontal clipping');
 }
 await page.locator('#helpSearch').fill('voice sphere');
 await page.locator('#helpGuide summary').filter({hasText:'Voice sphere troubleshooting'}).click();
 assert.ok(await page.locator('#helpGuide .help-note').filter({hasText:'Voice Sphere 8'}).isVisible());
 await page.locator('#helpClose').click();
 assert.equal(await page.locator('#helpGuide').isVisible(),false);
 await page.setViewportSize({width:1280,height:900});
 if(!await page.locator('#unifiedWorkspaceToggle').isVisible())await page.locator('#openSidebar').click();
 await page.locator('#sidebarPerfMode').selectOption('gaming');
 await page.waitForFunction(()=>document.querySelector('#sidebarPerfStatus').textContent==='GameGuard active');
 await page.locator('#sidebarPerfMode').selectOption('balanced');
 await page.waitForFunction(()=>document.querySelector('#sidebarPerfStatus').textContent==='Ready for chat');
 await page.locator('#sidebarPerfMode').selectOption('idle');
 await page.waitForFunction(()=>document.querySelector('#sidebarPerfStatus').textContent==='Low-power standby');
 await page.locator('#sidebarPerfMode').selectOption('auto');
 await page.waitForFunction(()=>document.querySelector('#sidebarPerfStatus').textContent==='Ready for chat');
 await page.locator('#unifiedWorkspaceToggle').click();
 await page.locator('#unifiedWorkspace #openDecks').click();
 await page.locator('#studyPathsPanel > summary').click();
 await page.locator('#studyPaths summary').filter({hasText:'Python basics'}).waitFor();
 assert.match(await page.locator('#studyPaths summary').textContent(),/1\/2/);
 await page.locator('#studyPaths summary').click();
 assert.ok(await page.locator('#studyPaths').getByText('Variables',{exact:true}).isVisible());
 await page.locator('#studyCenterFromDecks').click();
 await page.locator('#studyCenterTopic').fill('Cell energy');
 await page.locator('#studyCenterNotes').fill('ATP is an energy carrier.');
 await page.locator('#studyCenterGenerate').click();
 await page.locator('.study-flip').waitFor({state:'visible'});
 assert.equal(await page.locator('.study-flip').textContent(),'Energy carrier?');
 await page.locator('.study-flip').click();
 assert.equal(await page.locator('.study-flip').textContent(),'ATP');
 await page.locator('#studyCenterResult').getByRole('button',{name:'Got it',exact:true}).click();
 assert.ok(await page.locator('#studyCenterResult').getByText('Session complete').isVisible());
 await page.locator('#studyCenterResult').getByRole('button',{name:'← Study library'}).click();
 await page.locator('#studyCenterSaved').getByRole('button',{name:'Cell energy · Flashcards'}).waitFor();
 await page.locator('#studyCenterClose').click();
 await page.locator('#unifiedWorkspaceToggle').click();
 await page.locator('#unifiedWorkspace [data-unified-focus="diagramStudio"]').click();
 assert.ok(await page.locator('#diagramStudio').evaluate(el=>el.open));
 await page.locator('#diagramTitle').fill('Example process');
 await page.locator('#diagramNodes').fill('Start\nFinish');
 await page.locator('#diagramForm button[type=submit]').click();
 await page.locator('#diagramPreview').waitFor({state:'visible'});
 assert.ok(await page.locator('#diagramPreview').evaluate(img=>img.complete&&img.naturalWidth>0));
 assert.match(await page.locator('#diagramDownload').getAttribute('href'),/^blob:/);
 await page.locator('#v2TabEcho').click();
 await page.locator('#echoReviewedNew').click();
 assert.equal(await page.locator('#v2Kind').inputValue(),'draft');
 assert.equal(await page.locator('#v2Reviewed').isChecked(),true);
 await page.locator('#v2Close').click();
 await page.locator('#openV2').click();
 assert.equal(await page.locator('#v2EchoPanel').isVisible(),true);
 await page.waitForFunction(()=>document.querySelector('#echoHeroStatus').textContent==='Ready for your next task');
 await page.locator('[data-echo-view="files"]').click();
 await page.locator('#echoFileList').getByText('Physics study notes').waitFor();
 await page.locator('[data-echo-view="customize"]').click();
 await page.locator('#echoStyle').selectOption('blue');
 assert.equal(await page.locator('#echoHero').getAttribute('data-echo-style'),'blue');
 assert.equal(await page.evaluate(()=>localStorage.getItem('athena-echo-style')),'blue');
 await page.locator('#v2Close').click();
 await page.locator('#unifiedWorkspaceToggle').click();
 await page.locator('#sideSpace').click();
 await page.locator('#spaceFiles').getByText('Physics study notes').waitFor();
 await page.locator('#spaceProjects').getByText('School project').waitFor();
 await page.locator('#spaceSearch').fill('physics');
 assert.equal(await page.locator('#spaceProjects').getByText('School project').count(),0);
 await page.locator('#spaceFilter').selectOption('pdf');
 assert.equal(await page.locator('#spaceFiles').getByText('Physics study notes').count(),0);
 await page.locator('[data-space-template="tracker"]').click();
 assert.equal(await page.locator('#v2Format').inputValue(),'xlsx');
 assert.equal(await page.locator('#v2Title').inputValue(),'Weekly tracker');
 assert.match(await page.locator('#v2Text').inputValue(),/Monday/);
 await page.locator('#v2Close').click();
 console.log('Echo activity, character preference, real file/project filters and editable template navigation passed.');
 console.log('Study paths, diagram preview and reviewed Echo navigation passed.');
 engineAvailable=false;
 await page.reload();
 await page.waitForFunction(()=>document.documentElement.dataset.bootReady==='true');
 assert.match(await page.locator('#banner').textContent(),/built-in engine is not responding/);
 assert.equal(await page.locator('#banner #engineRetry').count(),1);
 assert.equal(await page.locator('.setup-card').count(),1);
 engineAvailable=true;
 await page.waitForFunction(()=>document.querySelector('#banner').hidden && !document.querySelector('.setup-card'),{},{timeout:12000});
 console.log('Built-in engine unavailable message and automatic welcome recovery passed.');
 assert.deepEqual(errors,[]);
 console.log('Guide layout, search, narrow viewport and close passed.');
 console.log('Full Athena startup passed: saved theme/layout, model, chat history and new chat.');
}finally{await browser?.close();server.close();}
