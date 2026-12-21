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
 res.end(p==='/index.html'?file.toString().replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,tag=>tag.includes('type="importmap"')?tag:''):file);
 }catch{res.statusCode=404;res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
let browser;
try{
 browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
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
 // Exercise the real 3D renderer when a WebGL2 context is available. Use
 // screenshot pixels, not merely CSS declarations, to catch a washed-out map.
 const webgl=await page.evaluate(()=>Boolean(document.createElement('canvas').getContext('webgl2')));
 if(webgl){
  await page.evaluate(async()=>{
   document.documentElement.dataset.gameguard='off';
   const mod=await import('/brain3d.js');
   if(!mod.openBrain({api:async()=>({core:{brain:'ATH-X',engine:'Local',state:'ready',persona:'assistant'},memories:[{id:'1',text:'Test memory'}],skills:[{id:'2',text:'Test capability'}]})}))throw Error('WebGL renderer did not start');
  });
  await page.waitForSelector('.brain-view.brain-3d[data-rendered="true"]',{timeout:30000});
  await page.waitForTimeout(900);
  const shot=await page.locator('.brain-view.brain-3d').screenshot();
  const colors=await page.evaluate(async data=>{
   const image=new Image();image.src='data:image/png;base64,'+data;await image.decode();
   const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
   const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);
   const edge=ctx.getImageData(Math.floor(canvas.width*.08),Math.floor(canvas.height*.70),30,30).data;
   let total=0;for(let i=0;i<edge.length;i+=4)total+=Math.max(edge[i],edge[i+1],edge[i+2]);
   const center=ctx.getImageData(Math.floor(canvas.width*.5)-65,Math.floor(canvas.height*.5)-65,130,130).data;
   let gold=0;for(let i=0;i<center.length;i+=4){const [r,g,b]=center.subarray(i,i+3);if(r>140&&g>85&&r-b>45&&g-b>25)gold++;}
   return {background:total/(edge.length/4),gold};
  },shot.toString('base64'));
  assert.ok(colors.background<65,'Neural map background should be dark, got '+JSON.stringify(colors));
  assert.ok(colors.gold>=10,'The visible core should contain distinct bright gold pixels: '+JSON.stringify(colors));
  await page.locator('.brain-view.brain-3d .brain-close').click();
 }else console.log('WebGL2 unavailable; tested Canvas fallback only.');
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
