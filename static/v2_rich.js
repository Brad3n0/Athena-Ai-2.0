// Declarative, bounded chat components. No model-authored scripts, HTML, external resources or WebGL.
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const word=(v,max=160)=>typeof v==='string'?v.trim().slice(0,max):'';
const cell=v=>typeof v==='number'&&Number.isFinite(v)?String(v):word(v,180);
const num=v=>typeof v==='number'&&Number.isFinite(v)&&Math.abs(v)<=1e12;
const list=(v,max=8)=>Array.isArray(v)&&v.length>0&&v.length<=max;
const obj=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
export function calculate(op,a,b){
  if(!num(a)||!num(b))return null;
  const n=op==='percent'?a*b/100:op==='multiply'?a*b:op==='add'?a+b:NaN;
  return Number.isFinite(n)?Number(n.toPrecision(12)):null;
}
export function parseRich(raw){
  if(typeof raw!=='string'||raw.length>6000)return null;
  let v;try{v=JSON.parse(raw);}catch{return null;}
  if(!obj(v)||!word(v.title,100))return null;
  const out={type:v.type,title:word(v.title,100),note:word(v.note,240)};
  if(v.type==='metrics'||v.type==='bars'){
    if(!list(v.items)||!v.items.every(x=>obj(x)&&word(x.label,80)))return null;
    if(v.type==='bars'&&!v.items.every(x=>num(x.value)&&x.value>=0))return null;
    if(v.type==='metrics'&&!v.items.every(x=>cell(x.value)!==''))return null;
    out.unit=word(v.unit,24);
    out.items=v.items.map(x=>({label:word(x.label,80),value:v.type==='bars'?x.value:cell(x.value)}));
  }else if(v.type==='comparison'){
    if(!list(v.columns,4)||v.columns.length<2||!v.columns.every(x=>word(x,70))||!list(v.rows)||
       !v.rows.every(r=>Array.isArray(r)&&r.length===v.columns.length&&r.every(x=>cell(x)!=='')))return null;
    out.columns=v.columns.map(x=>word(x,70));out.rows=v.rows.map(r=>r.map(cell));
  }else if(v.type==='checklist'){
    if(!list(v.items)||!v.items.every(x=>word(x,180)))return null;
    out.items=v.items.map(x=>word(x,180));
  }else if(v.type==='calculator'){
    if(calculate(v.operation,v.a,v.b)===null)return null;
    out.operation=v.operation;out.a=v.a;out.b=v.b;
  }else if(v.type==='details'){
    if(!list(v.items,6)||!v.items.every(x=>obj(x)&&word(x.label,80)&&word(x.text,360)))return null;
    out.items=v.items.map(x=>({label:word(x.label,80),text:word(x.text,360)}));
  }else return null;
  return out;
}
const valueLabel=(v,x)=>String(x.value)+(v.unit?' '+v.unit:'');
const opLabel=op=>op==='percent'?'Percent of amount':op==='multiply'?'Multiply':'Add';
export function plainText(v){
  if(!v)return '';
  const lines=[v.title];
  if(v.type==='metrics'||v.type==='bars')for(const x of v.items)lines.push(x.label+': '+valueLabel(v,x));
  else if(v.type==='comparison'){lines.push(v.columns.join(' | '));for(const r of v.rows)lines.push(r.join(' | '));}
  else if(v.type==='checklist')for(const x of v.items)lines.push('- [ ] '+x);
  else if(v.type==='calculator')lines.push(opLabel(v.operation)+': '+v.a+' and '+v.b+' = '+calculate(v.operation,v.a,v.b));
  else if(v.type==='details')for(const x of v.items)lines.push(x.label+': '+x.text);
  if(v.note)lines.push(v.note);
  return lines.join('\n');
}
export function renderRich(v){
  if(!v)return '<p class="rich-invalid">Display unavailable. Refer to the answer text.</p>';
  let body='';
  if(v.type==='metrics')body='<div class="rich-metrics">'+v.items.map(x=>'<div><span>'+esc(x.label)+'</span><strong>'+esc(valueLabel(v,x))+'</strong></div>').join('')+'</div>';
  else if(v.type==='bars'){
    const max=Math.max(1,...v.items.map(x=>x.value));
    body='<div class="rich-bars">'+v.items.map(x=>'<div><div class="rich-bar-label"><span>'+esc(x.label)+'</span><strong>'+esc(valueLabel(v,x))+'</strong></div><div class="rich-track"><div style="width:'+Math.min(100,x.value/max*100).toFixed(2)+'%"></div></div></div>').join('')+'</div>';
  }else if(v.type==='comparison'){
    body='<table><thead><tr>'+v.columns.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+v.rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
  }else if(v.type==='checklist'){
    body='<div class="rich-checklist">'+v.items.map(x=>'<label><input type="checkbox"> <span>'+esc(x)+'</span></label>').join('')+'<small>Checks are temporary in this view.</small></div>';
  }else if(v.type==='calculator'){
    const labels=v.operation==='percent'?['Percent (%)','Amount']:['First number','Second number'];
    body='<div class="rich-calc" data-rich-operation="'+v.operation+'"><div class="rich-calc-inputs"><label>'+labels[0]+'<input type="number" step="any" value="'+v.a+'" data-rich-number="a"></label><label>'+labels[1]+'<input type="number" step="any" value="'+v.b+'" data-rich-number="b"></label></div><output aria-live="polite">'+esc(calculate(v.operation,v.a,v.b))+'</output></div>';
  }else if(v.type==='details')body=v.items.map(x=>'<details><summary>'+esc(x.label)+'</summary><p>'+esc(x.text)+'</p></details>').join('');
  return '<div class="athena-rich"><section class="rich-visual" aria-label="'+esc(v.title)+'"><div class="rich-title">'+esc(v.title)+'</div>'+body+(v.note?'<p class="rich-note">'+esc(v.note)+'</p>':'')+'</section><div class="rich-plain">'+esc(plainText(v))+'</div></div>';
}
export function updateCalculator(target){
  if(!target?.matches?.('[data-rich-number]'))return;
  const root=target.closest('.rich-calc');if(!root)return;
  const a=root.querySelector('[data-rich-number="a"]').valueAsNumber,b=root.querySelector('[data-rich-number="b"]').valueAsNumber;
  const result=calculate(root.dataset.richOperation,a,b);
  root.querySelector('output').textContent=result===null?'Enter valid numbers':String(result);
}
// Scan ordinary fences as a unit, so examples inside code are not interpreted as widgets.
export function splitRich(text){
  const lines=String(text||'').replace(/\r\n?/g,'\n').split('\n'),parts=[],normal=[];
  const flush=()=>{if(normal.length){parts.push({text:normal.join('\n')});normal.length=0;}};
  for(let i=0;i<lines.length;i++){
    const open=lines[i].match(/^\s*(\x60{3,}|~{3,})\s*([\w+#.-]*)\s*$/);
    if(!open){normal.push(lines[i]);continue;}
    const fence=open[1],body=[];let j=i+1;
    const close=new RegExp('^'+fence[0]+'{'+fence.length+',}$');
    while(j<lines.length&&!close.test(lines[j].trim()))body.push(lines[j++]);
    if(open[2].toLowerCase()==='athena-ui'){flush();parts.push({rich:true,value:j<lines.length?parseRich(body.join('\n')):null});}
    else{normal.push(lines[i],...body);if(j<lines.length)normal.push(lines[j]);}
    i=j;
  }
  flush();return parts;
}
export function renderAnswer(text,markdown,streaming=false){
  let count=0;
  return splitRich(text).map(p=>!p.rich?markdown(p.text):++count>2?'':streaming?'<p class="rich-pending">Preparing display…</p>':renderRich(p.value)).join('');
}
export function richCopy(text){return splitRich(text).map(p=>p.rich?plainText(p.value):p.text).filter(Boolean).join('\n\n');}
