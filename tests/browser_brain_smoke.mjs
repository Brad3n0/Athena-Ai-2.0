import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {chromium} from 'playwright';
const server=createServer((req,res)=>{
 const path=new URL(req.url,'http://localhost').pathname;
 try{if(path.includes('..'))throw Error('path');
 const p=path==='/'?'/index.html':path;
 res.setHeader('Content-Type',p.endsWith('.html')?'text/html':p.endsWith('.css')?'text/css':'text/javascript');
 const file=readFileSync('static'+p);
 res.end(p==='/index.html'?file.toString().replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,''):file);
 }catch{res.statusCode=404;res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
let browser;
try{
 browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:1000,height:750}});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:'+server.address().port);
 await page.bringToFront();
 await page.evaluate(async()=>{
  document.documentElement.dataset.gameguard='on';
  const mod=await import('/brain.js');
  mod.openBrain({api:async()=>({core:{brain:'ATH-X',engine:'Local',state:'ready',persona:'assistant'},memories:[{id:'1',text:'Test memory'}],skills:[{id:'2',text:'Test capability'}]})});
 });
 await page.waitForSelector('.brain-view[data-rendered="true"]',{timeout:10000});
 await page.waitForTimeout(500);
 const pixels=await page.locator('.brain-canvas').evaluate(c=>{const p=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<p.length;i+=4)if(p[i])n++;return n;});
 assert.ok(pixels>100,'Canvas should contain visible graphics');
 assert.match(await page.locator('[data-b="sub"]').textContent(),/ATH-X/);
 await page.locator('.brain-close').click();
 assert.equal(await page.locator('.brain-view').isVisible(),false);
 await page.evaluate(()=>{const d=document.querySelector('#settings');d.showModal();for(const s of d.querySelectorAll('[data-panel]'))s.hidden=s.dataset.panel!=='abilities';});
 const toggle=page.locator('#setFiles');await toggle.check();
 const style=await toggle.evaluate(e=>getComputedStyle(e).backgroundColor);
 // The animation can take 160 ms to reach its final color.
 await page.waitForTimeout(250);
 assert.equal(await toggle.evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(245, 197, 66)');
 await toggle.uncheck();await page.waitForTimeout(250);
 assert.notEqual(await toggle.evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(245, 197, 66)');
 assert.deepEqual(errors,[]);
 console.log('Protected-mode Brain renders real Canvas pixels; gold switches toggle correctly.');
}finally{await browser?.close();server.close();}
