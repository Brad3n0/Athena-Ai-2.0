import {readFile} from 'node:fs/promises';
const code=await readFile(new URL('../static/v2_rich.js',import.meta.url),'utf8');
const api=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const {parseRich,renderRich,plainText,calculate,richCopy,renderAnswer}=api;
function check(ok,label){if(!ok)throw Error(label);}
const metric=JSON.stringify({type:'metrics',title:'<img src=x onerror=alert(1)>',items:[{label:'RAM',value:'32 GB'}]});
check(renderRich(parseRich(metric)).includes('&lt;img'),'escaping');
check(!renderRich(parseRich(metric)).includes('<img'),'no markup injection');
check(parseRich('{"type":"html","title":"bad"}')===null,'unknown kind');
check(parseRich('{"type":"bars","title":"bad","items":[{"label":"x","value":-1}]}')===null,'negative bars');
check(parseRich(JSON.stringify({type:'checklist',title:'Too many',items:Array(9).fill('x')}))===null,'item cap');
check(calculate('percent',15,200)===30,'percent');
check(calculate('eval',2,3)===null,'operation allowlist');
check(calculate('add',NaN,3)===null,'invalid number');
const fence=String.fromCharCode(96).repeat(3),block=fence+'athena-ui\n'+metric+'\n'+fence;
check(richCopy(block).includes('RAM: 32 GB'),'readable copy');
check(richCopy(fence+'python\nprint(1)\n'+fence)===fence+'python\nprint(1)\n'+fence,'preserve code');
check(renderAnswer(block,x=>x,true).includes('Preparing display'),'stream placeholder');
check((renderAnswer([block,block,block].join('\n'),x=>x).match(/class="athena-rich"/g)||[]).length===2,'display cap');
for(const v of [{type:'bars',title:'Usage',items:[{label:'A',value:1}]},{type:'comparison',title:'Options',columns:['A','B'],rows:[['x','y']]},{type:'checklist',title:'Tasks',items:['One']},{type:'calculator',title:'Calculate',operation:'percent',a:15,b:200},{type:'details',title:'Info',items:[{label:'A',text:'Details'}]}]){
  check(parseRich(JSON.stringify(v))&&renderRich(parseRich(JSON.stringify(v))).includes('rich-plain'),'type '+v.type);
}

console.log('Rich UI checks passed');
