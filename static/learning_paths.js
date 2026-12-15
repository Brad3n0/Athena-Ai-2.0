// A small native Study panel. No additional inference or polling.
export function installLearningPaths({api, json, draft}) {
  const $=id=>document.getElementById(id);
  const root=$('studyPaths'), status=$('studyPathStatus'), form=$('studyPathForm');
  if(!root||!form)return ()=>{};
  const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
  const button=(text,fn)=>{const b=el('button',text);b.type='button';b.className='ghost';b.onclick=fn;return b;};
  let busy=false;
  async function load(){
    try {
      const data=await api('/api/study/paths');
      root.replaceChildren();
      for(const path of data.paths||[]){
        const card=el('details');card.className='athena-path-card';
        const done=path.lessons.filter(x=>x.done).length;
        card.append(el('summary',path.title+' · '+done+'/'+path.lessons.length));
        const progress=el('progress');progress.max=path.lessons.length;progress.value=done;
        progress.setAttribute('aria-label','Completed lessons');card.append(progress);
        for(const [index,lesson] of path.lessons.entries()){
          const row=el('div');row.className='athena-lesson-row';
          const label=el('label');const check=el('input');check.type='checkbox';check.checked=lesson.done;
          check.onchange=async()=>{
            check.disabled=true;
            try{
              await api('/api/study/paths/'+path.id,json('PATCH',{index,done:check.checked}));
              lesson.done=check.checked;const n=path.lessons.filter(x=>x.done).length;
              progress.value=n;card.querySelector('summary').textContent=path.title+' · '+n+'/'+path.lessons.length;
            }catch(e){check.checked=lesson.done;status.textContent=e.message;}
            finally{check.disabled=false;}
          };
          label.append(check,el('span',lesson.title));row.append(label,button('Study',()=>draft('/teach '+path.title+' — '+lesson.title)));
          card.append(row);
        }
        card.append(button('Delete path',async()=>{if(!confirm('Delete this learning path? Flashcards remain saved.'))return;try{await api('/api/study/paths/'+path.id,json('PATCH',{delete:true}));await load();}catch(e){status.textContent=e.message;}}));
        root.append(card);
      }
      if(!root.children.length)root.append(el('p','No learning paths yet.'));
    }catch(e){status.textContent=e.message;}
  }
  form.onsubmit=async e=>{
    e.preventDefault();if(busy)return;busy=true;
    const submit=form.querySelector('button[type=submit]');submit.disabled=true;
    try{
      await api('/api/study/paths',json('POST',{title:$('studyPathTitle').value,lessons:$('studyPathLessons').value.split('\n').map(x=>x.trim()).filter(Boolean)}));
      form.reset();status.textContent='Learning path saved.';await load();
    }catch(e){status.textContent=e.message;}finally{busy=false;submit.disabled=false;}
  };
  $('studyPlanAsk').onclick=()=>draft('/teach Create a course outline for ');
  return load;
}
