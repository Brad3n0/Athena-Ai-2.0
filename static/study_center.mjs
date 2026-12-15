// Interactive local study sessions with validated data and safe text rendering.
const methods={cards:'Flashcards',learn:'Learn',quiz:'Practice test',match:'Match',guide:'Study guide'};
export function shuffled(values,random=Math.random){
  const a=[...values];for(let i=a.length-1;i>0;i--){const j=Math.floor(random()*(i+1));[a[i],a[j]]=[a[j],a[i]];}return a;
}
export function installStudyCenter({api,json,model,busy,attachments,onDeckSaved}){
  const $=id=>document.getElementById(id),dlg=$('studyCenter'),form=$('studyCenterForm'),setup=$('studyCenterSetup'),result=$('studyCenterResult'),status=$('studyCenterStatus'),notes=$('studyCenterNotes'),topic=$('studyCenterTopic');
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const btn=(text,fn,cls='ghost')=>{const n=el('button',text,cls);n.type='button';n.onclick=fn;return n;};
  let generating=false,reading=false;
  const method=()=>form.querySelector('[name=studyMethod]:checked').value;
  const changeMethod=()=>{$('studyCenterCountLabel').hidden=method()==='guide';};
  form.addEventListener('change',changeMethod);
  function showSetup(){result.hidden=true;setup.hidden=false;status.textContent='';load();}
  async function load(){
    const root=$('studyCenterSaved');
    try{
      const data=await api('/api/study/sets');root.replaceChildren();
      for(const s of data.sets||[]){
        const row=el('div',undefined,'study-set-row');
        row.append(btn(s.title+' · '+methods[s.method],()=>show(s)),btn('Delete',async()=>{
          if(!confirm('Delete this study set? Saved decks are unaffected.'))return;
          try{await api('/api/study/sets/'+s.id,{method:'DELETE'});await load();}catch(e){status.textContent=e.message;}
        }));root.append(row);
      }
      if(!root.children.length)root.append(el('p','No saved sets yet.','muted small'));
    }catch(e){status.textContent=e.message;}
  }
  $('studyCenterClose').onclick=()=>{if(!generating&&!reading)dlg.close();};
  dlg.addEventListener('cancel',e=>{if(generating||reading)e.preventDefault();});
  $('studyCenterFile').onchange=async e=>{
    const file=e.target.files[0];if(!file||reading||generating)return;
    if(file.size>20_000_000){status.textContent='Choose a file under 20 MB.';e.target.value='';return;}
    reading=true;$('studyCenterGenerate').disabled=true;status.textContent='Reading '+file.name+'…';
    try{
      let text;
      if(/\.(pdf|docx|pptx)$/i.test(file.name)){
        const fd=new FormData();fd.append('file',file);
        const response=await api('/api/extract',{method:'POST',body:fd});
        if(response.truncated)throw Error('File too long. Split into shorter excerpts.');
        text=response.text;
      }else text=await file.text();
      if(!text?.trim())throw Error('No readable text found.');
      const merged=[notes.value,'Source: '+file.name+'\n'+text].filter(Boolean).join('\n\n');
      if(merged.length>18000)throw Error('Material exceeds 18,000 characters. Split into sections.');
      notes.value=merged;$('studyCenterSource').textContent='Added '+file.name;status.textContent='';
    }catch(err){status.textContent=err.message;}finally{reading=false;$('studyCenterGenerate').disabled=false;e.target.value='';}
  };
  form.onsubmit=async e=>{
    e.preventDefault();if(generating||reading)return;
    if(busy()){status.textContent='Finish Athena’s current answer first.';return;}
    if(attachments().map(a=>a.data).join('').length>18000&&!notes.value.trim()){status.textContent='Your attached material is too long. Paste a shorter excerpt before generating.';return;}
    if(!topic.value.trim()&&!notes.value.trim()){status.textContent='Enter a topic or add notes.';return;}
    const selected=model();if(!selected){status.textContent='Install or select a Study model in Settings → Brain & models.';return;}
    generating=true;const submit=$('studyCenterGenerate');submit.disabled=true;status.textContent='Athena is building your '+methods[method()].toLowerCase()+'…';
    try{show(await api('/api/study/generate',json('POST',{topic:topic.value,notes:notes.value,method:method(),count:Number($('studyCenterCount').value),model:selected})));form.reset();$('studyCenterSource').textContent='';changeMethod();}
    catch(err){status.textContent=err.message;}finally{generating=false;submit.disabled=false;}
  };
  function show(s){
    setup.hidden=true;result.hidden=false;result.replaceChildren();status.textContent='';
    const toolbar=el('div',undefined,'study-result-toolbar');toolbar.append(btn('← Study library',showSetup),btn('Restart',()=>show(s)));
    result.append(toolbar,el('h3',s.title),el('p',methods[s.method]+' · '+s.source+' · Saved locally','muted small'));
    if(s.method==='guide'){
      for(const sec of s.sections){const block=el('section',undefined,'study-guide-section');block.append(el('h4',sec.heading),el('p',sec.text));result.append(block);}
      result.append(el('h4','Review checklist'));
      for(const text of s.checklist){const row=el('label',undefined,'study-check');const check=el('input');check.type='checkbox';row.append(check,el('span',text));result.append(row);}
      return;
    }
    if(['cards','learn','match'].includes(s.method)){
      result.append(btn('Save to flashcard decks',async()=>{
        try{const r=await api('/api/decks',json('POST',{name:s.title,cards:s.items}));status.textContent='Saved '+r.added+' new cards to your review deck.';onDeckSaved();}catch(e){status.textContent=e.message;}
      }));
    }
    const panel=el('div',undefined,'study-session');result.append(panel);
    if(s.method==='match'){
      const pairs=s.items.map((x,i)=>({...x,i}));let selected=null,done=new Set(),miss=0;
      const left=el('div'),right=el('div'),line=el('p','Choose a term, then its answer.','study-progress'),grid=el('div',undefined,'study-match');grid.append(left,right);panel.append(line,grid);
      const lbuttons=[];
      for(const x of shuffled(pairs)){const b=btn(x.front,()=>{selected=x.i;lbuttons.forEach(([i,n])=>n.classList.toggle('selected',i===selected));});left.append(b);lbuttons.push([x.i,b]);}
      for(const x of shuffled(pairs)){const b=btn(x.back,()=>{if(selected===null){line.textContent='Choose a term first.';return;}if(selected===x.i){done.add(x.i);b.disabled=true;lbuttons.find(([i])=>i===x.i)[1].disabled=true;line.textContent=done.size===pairs.length?'Complete! '+miss+' incorrect attempts.':done.size+'/'+pairs.length+' matched';}else{miss++;line.textContent='Not a match. Try again.';}selected=null;lbuttons.forEach(([,n])=>n.classList.remove('selected'));});right.append(b);}
      return;
    }
    let order=s.items.map((_,i)=>i),i=0,known=0,missed=[],flipped=false,pick=null,typed='';
    function next(ok){if(ok)known++;else missed.push(order[i]);i++;flipped=false;pick=null;typed='';render();}
    function render(){
      panel.replaceChildren();
      if(i>=order.length){
        panel.append(el('h3','Session complete'),el('p',known+' / '+order.length+' correct or known'));
        if(missed.length)panel.append(btn('Practice missed items',()=>{order=[...missed];i=0;known=0;missed=[];render();},'primary'));
        panel.append(btn('Start again',()=>show(s)));return;
      }
      const item=s.items[order[i]],progress=el('progress');progress.max=order.length;progress.value=i;panel.append(el('p',(i+1)+' / '+order.length,'study-progress'),progress);
      if(s.method==='quiz'){
        panel.append(el('h4',item.q));
        item.choices.forEach((choice,j)=>{const b=btn(choice,()=>{pick=j;render();},'study-choice');b.disabled=pick!==null;if(pick!==null){if(j===item.answer)b.classList.add('correct');else if(j===pick)b.classList.add('incorrect');}panel.append(b);});
        if(pick!==null)panel.append(el('p',(pick===item.answer?'Correct. ':'Correct answer: '+item.choices[item.answer]+'. ')+item.explain),btn('Next',()=>next(pick===item.answer),'primary'));
      }else{
        const card=btn(flipped?item.back:item.front,()=>{flipped=!flipped;render();},'study-flip');
        panel.append(card,el('p',flipped?'Answer':'Tap to reveal','muted small'));
        if(s.method==='learn'&&!flipped){
          const answer=el('input');answer.placeholder='Type your answer';answer.maxLength=1000;answer.value=typed;
          const reveal=()=>{typed=answer.value.trim();if(!typed){answer.focus();return;}flipped=true;render();};
          answer.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();reveal();}};
          panel.append(answer,btn('Check answer',reveal,'primary'));
        }
        if(flipped){if(typed)panel.append(el('p','Your answer: '+typed+' — compare with the correct answer.'));panel.append(btn('Study again',()=>next(false)),btn('Got it',()=>next(true),'primary'));}
      }
    }
    render();
  }
  return ({topic:initial,method:choice}={})=>{
    if(dlg.open)return;
    if(initial){topic.value=initial;notes.value='';$('studyCenterSource').textContent='';}
    if(choice&&methods[choice])form.querySelector('[name=studyMethod][value="'+choice+'"]').checked=true;
    const added=attachments().map(a=>'Source: '+a.name+'\n'+a.data).join('\n\n');
    if(added&&added.length<=18000){notes.value=added;$('studyCenterSource').textContent='Using text attachments from chat';}
    changeMethod();showSetup();dlg.showModal();
    if(added.length>18000){notes.value='';status.textContent='Attachments are too long; split material into smaller sections.';}
    topic.focus();
  };
}
