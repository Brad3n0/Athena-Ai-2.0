import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {chromium} from 'playwright';
const calls=[];
const settings={setup_done:true,wake_enabled:true,theme:'dark',accent:'gold',custom_v2_wake_device:'3',custom_v2_layout:'unified',preload_model:false,reduce_motion:true,update_check:false,models:{assistant:'athena',voice:'athena'}};
const server=createServer(async(req,res)=>{
 const path=new URL(req.url,'http://localhost').pathname;
 if(path.startsWith('/api/')){
   if(path==='/api/events'){res.writeHead(200,{'Content-Type':'text/event-stream'});res.end(': connected\n\n');return;}
   let body='';for await(const b of req)body+=b;
   calls.push([path,body?JSON.parse(body):null]);
   if(path==='/api/voice/native-capture'){await new Promise(r=>setTimeout(r,1200));if(res.destroyed)return;}
   const model={name:'athena',size:6000000000,details:{family:'qwen3vl'}};
   const data={'/api/lock':{},'/api/settings':settings,'/api/status':{ollama:true,whisper:true,engine:{mode:'builtin',in_use:true,state:'ready'},gameguard:{protected:true,discord:true}},'/api/models':{models:[model]},'/api/models/loaded':{models:['athena']},'/api/conversations':[],'/api/projects':[],'/api/decks':{due:0,decks:[]},'/api/wake/claim':{command:''},'/api/wake/pause':{ok:true},'/api/v2/voice-session':{ok:true},'/api/wake/close-popup':{ok:true},'/api/voice/native-capture':{text:'',silent:true}}[path]??{};
   res.setHeader('Content-Type','application/json');res.end(JSON.stringify(data));return;
 }
 try{const p=path==='/'?'/index.html':path;const ext=p.split('.').at(-1);res.setHeader('Content-Type',({html:'text/html',css:'text/css',js:'text/javascript',mjs:'text/javascript',svg:'image/svg+xml',woff2:'font/woff2'})[ext]||'application/octet-stream');res.end(readFileSync('static'+p));}catch{res.statusCode=404;res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
let browser;
try{
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:224,height:196}});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>{navigator.mediaDevices.getUserMedia=()=>{throw Error('Popup must not request browser microphone');};});
 await page.goto('http://127.0.0.1:'+server.address().port+'/?voice=1&voice_popup=1');
 await page.waitForSelector('#avatarStage canvas',{state:'visible',timeout:15000});
 assert.equal(await page.title(),'Athena Voice');
 assert.equal(await page.locator('#app').isVisible(),false);
 await page.waitForFunction(()=>document.querySelector('#voiceState').textContent.includes('Listening'),{},{timeout:15000});
 await new Promise(r=>setTimeout(r,400));
 assert.ok(calls.some(([path,body])=>path==='/api/voice/native-capture'&&body?.device==='3'&&body?.popup===true),'uses selected Windows microphone');
 assert.ok(calls.some(([path,body])=>path==='/api/wake/pause'&&body?.paused===true),'pauses wake capture');
 assert.equal(await page.locator('.voice-controls').isVisible(),false);
 await page.locator('#voiceState').click();
 await new Promise(r=>setTimeout(r,400));
 assert.ok(calls.some(([path])=>path==='/api/wake/close-popup'),'dismisses popup');
 assert.deepEqual(errors,[]);
 console.log('Original orb visible in compact window; native microphone and dismissal verified with simulated APIs.');
}finally{await browser?.close();server.close();}
