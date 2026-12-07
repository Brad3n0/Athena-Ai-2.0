// Athena 2.0 workbench. Uses the original theme and same-origin authenticated API.
const $ = id => document.getElementById(id);
const dialog = $('v2Workspace');
let timer = null, refreshing = false, submitting = false, setting = false;
async function api(path, method = 'GET', data) {
  const response = await fetch('/api/' + path, {
    method, credentials: 'same-origin',
    ...(data === undefined ? {} : {headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(response.status === 401 ? 'Unlock Athena first.' : typeof error.detail === 'string' ? error.detail : 'Request failed: ' + response.status);
  }
  return response.json();
}
const message = text => {$('v2Message').textContent = text;};
function node(tag, text) {const el=document.createElement(tag);el.textContent=text;return el;}
function renderJobs(jobs) {
  const root=$('v2Jobs');root.replaceChildren();
  if (!jobs.length) root.append(node('p','No Echo tasks yet.'));
  for (const job of [...jobs].reverse()) {
    const el=document.createElement('article');el.className='v2-job';
    el.append(node('strong',job.payload.title),node('p',job.status+' · '+new Date(job.due*1000).toLocaleString()));
    if (job.result?.message) {const result=node('pre',job.result.message);result.className='v2-result';el.append(result);}
    if (job.status==='queued') {
      const cancel=node('button','Cancel');cancel.type='button';
      cancel.onclick=async()=>{try{await api('v2/jobs/'+job.id+'/cancel','POST');await refresh();}catch(e){message(e.message);}};
      el.append(cancel);
    }
    if (job.status==='done' && job.result?.file) {
      const link=node('a','Download '+job.result.format.toUpperCase());link.href='/api/v2/files/'+job.id;link.className='side-link';el.append(link);
    }
    root.append(el);
  }
}
async function refresh() {
  if (refreshing || !dialog.open) return;
  refreshing=true;
  try {
    const [s,j]=await Promise.all([api('v2/status'),api('v2/jobs')]);
    if (!setting) {$('v2Protect').checked=s.protect;$('v2Discord').checked=s.discord_guard;}
    const r=s.resources;
    $('v2Status').textContent=(r.gaming||r.voice_call||s.protect?'Protection active':'Background work available')+
      ' · CPU '+Math.round(r.cpu_percent)+'% · RAM '+Math.round(r.ram_percent)+'%'+
      (r.free_vram_gb==null?' · VRAM not measured':' · Free VRAM '+r.free_vram_gb.toFixed(1)+' GB')+
      (s.active?' · Echo working':' · Echo idle');
    renderJobs(j.jobs);
  } catch(e) {message(e.message);}
  finally {refreshing=false;}
}
async function models() {
  const select=$('v2Model');select.replaceChildren();
  const data=await api('models');
  for (const m of data.models||[]) {
    if (!m.name || !m.size || m.size>8e9 || m.name.toLowerCase().includes('embed')) continue;
    const option=node('option',m.name+' ('+(m.size/1e9).toFixed(1)+' GB)');option.value=m.name;select.append(option);
  }
  if (!select.options.length) {const option=node('option','No eligible installed model');option.value='';select.append(option);}
}
function fields() {
  const kind=$('v2Kind').value, format=$('v2Format');
  $('v2ModelLabel').hidden=kind!=='draft';
  $('v2FormatLabel').hidden=kind==='reminder';
  format.querySelector('[value="text"]').disabled=kind==='studio';
  if(kind==='studio' && format.value==='text') format.value='docx';
  $('v2Hint').textContent=kind==='draft'?'Drafts use a small installed local model only. They wait for sufficient measured GPU memory; no external actions are executed.':
    kind==='reminder'?'A quiet notification appears when the app is connected. The result remains in Echo history.':
    format.value==='pptx'?'Separate slides with blank lines. First line is the slide title; remaining lines are bullets.':
    format.value==='xlsx'?'Paste CSV or tab-separated data. Text is not executed as a formula.':
    'Paste paragraphs; use # headings if desired. Output is a basic editable document.';
  if(kind==='draft' && !$('v2Model').options.length) models().catch(e=>message(e.message));
}
$('openV2').onclick=()=>{if(dialog.open)return;$('v2Model').replaceChildren();dialog.showModal();fields();refresh();timer=setInterval(refresh,10000);};
$('v2Close').onclick=()=>dialog.close();
dialog.addEventListener('close',()=>{clearInterval(timer);timer=null;});
$('v2Kind').onchange=fields;$('v2Format').onchange=fields;
$('v2Refresh').onclick=refresh;
async function setGuard(){
  setting=true;
  try{await api('v2/guard','POST',{protect:$('v2Protect').checked,discord_guard:$('v2Discord').checked});message('GameGuard preference saved.');}
  catch(e){message(e.message);}
  finally{setting=false;await refresh();}
}
$('v2Protect').onchange=setGuard;$('v2Discord').onchange=setGuard;
$('v2Form').onsubmit=async e=>{
  e.preventDefault();if(submitting)return;submitting=true;$('v2Submit').disabled=true;
  try{
    const kind=$('v2Kind').value;
    if(kind==='draft'&&!$('v2Model').value)throw new Error('Install a small local chat model first.');
    await api('v2/jobs','POST',{kind,title:$('v2Title').value,text:$('v2Text').value,
      format:kind==='reminder'?'text':$('v2Format').value,model:kind==='draft'?$('v2Model').value:'',
      delay_minutes:Number($('v2Delay').value)});
    message('Task saved to Echo. GameGuard will admit it when appropriate.');
    $('v2Text').value='';await refresh();
  }catch(e){message(e.message);}
  finally{submitting=false;$('v2Submit').disabled=false;}
};
