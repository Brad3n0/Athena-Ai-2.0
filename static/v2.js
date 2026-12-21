// Athena 2.0 workbench. Uses the original theme and same-origin authenticated API.
import {saveStudioFile} from './v2_download.mjs';
import {SPACE_TEMPLATES,studioFiles,spaceProjects,echoStyle,echoStatus} from './workspace_hub.mjs?v=1';
import {installDiagramStudio} from './diagram_studio.mjs?v=2';
installDiagramStudio();
const $ = id => document.getElementById(id);
const dialog = $('v2Workspace');
let timer = null, refreshing = false, submitting = false, setting = false, guardDirty=false, echoDirty=false;
let cachedJobs=[], cachedProjects=null, projectFetch=0;
async function api(path, method = 'GET', data) {
  const response = await fetch('/api/' + path, {
    method, credentials: 'same-origin',
    ...(data === undefined ? {} : {headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const failure=new Error(response.status === 401 ? 'Unlock Athena first.' : typeof error.detail === 'string' ? error.detail : 'Request failed: ' + response.status);
    failure.status=response.status;
    throw failure;
  }
  return response.json();
}
const message = text => {$('v2Message').textContent = text;};
const tabs=[...dialog.querySelectorAll('[data-v2-tab]')];
function selectTab(tab, focus=false){
  if(!tab)return;
  for(const t of tabs){
    const active=t===tab;
    t.setAttribute('aria-selected',String(active));
    t.tabIndex=active?0:-1;
    $(t.dataset.v2Tab).hidden=!active;
  }
  const titles={v2TabEcho:'Athena’s Echo',v2TabSpace:'Athena Space',v2TabStudio:'Studio',v2TabPerformance:'GameGuard',v2TabStorage:'Storage'};
  $('v2WorkspaceTitle').textContent=titles[tab.id]||'Athena workspace';
  dialog.dataset.workspaceTab=tab.id;
  if(tab.id==='v2TabSpace'){renderSpace();void loadSpaceProjects();}
  if(focus)tab.focus({preventScroll:true});
}
tabs.forEach((tab,i)=>{
  tab.onclick=()=>{if(tab.id==='v2TabEcho')selectEchoView('activity');selectTab(tab);};
  tab.onkeydown=e=>{
    const next=e.key==='ArrowRight'?(i+1)%tabs.length:e.key==='ArrowLeft'?(i+tabs.length-1)%tabs.length:e.key==='Home'?0:e.key==='End'?tabs.length-1:null;
    if(next!==null){e.preventDefault();selectTab(tabs[next],true);}
  };
});
// Keep unchanged lists in place so polling never collapses open details or moves focus.
const signatures=new Map();
function changed(root, data){
  const signature=JSON.stringify(data);
  if(signatures.get(root.id)===signature || (root.id==='v2Profiles' && root.contains(document.activeElement)))return false;
  signatures.set(root.id,signature);
  return true;
}
function node(tag, text) {const el=document.createElement(tag);el.textContent=text;return el;}
function renderJobs(jobs, root=$('v2Jobs')) {
  if(!changed(root,jobs))return;root.replaceChildren();
  if (!jobs.length) root.append(node('p',['v2StudioFiles','echoFileList','spaceFiles'].includes(root.id)?'No matching generated documents. Create one in Studio or ask Athena in chat.':'No Echo tasks yet.'));
  for (const job of [...jobs].reverse()) {
    const el=document.createElement('article');el.className='v2-job';
    el.append(node('strong',job.payload.title),node('p',({queued:'Waiting',running:'Creating',done:'Completed',review:'Needs attention',cancelled:'Cancelled'})[job.status]||job.status));
    const date=job.due;
    if(Number.isFinite(date)&&date>0)el.append(node('p','Scheduled: '+new Date(date*1000).toLocaleString()));
    if(job.reason)el.append(node('p',job.reason));
    if(job.stage)el.append(node('p',job.stage));
    else if(job.payload.reviewed)el.append(node('p',job.status==='done'?'Reviewed workflow complete · four passes':'Reviewed workflow · four passes'));
    if(job.status==='queued'&&job.can_run_now){
      const run=node('button','Create now');run.type='button';run.className='primary';
      run.onclick=async()=>{run.disabled=true;try{await api('v2/jobs/'+job.id+'/run','POST');}catch(e){message(e.message);}finally{run.disabled=false;await refresh();}};
      el.append(run);
    }
    if (job.result?.message) {const result=node('pre',job.result.message);result.className='v2-result';el.append(result);}
    if (job.status==='queued') {
      const cancel=node('button','Cancel');cancel.type='button';
      cancel.onclick=async()=>{try{await api('v2/jobs/'+job.id+'/cancel','POST');await refresh();}catch(e){message(e.message);}};
      el.append(cancel);
    }
    if (job.download) {
      const link=node('a','Download '+job.result.format.toUpperCase());link.href=job.download;link.download='';link.className='side-link';el.append(link);
      const open=node('button','Open file');open.type='button';open.className='ghost';open.onclick=async()=>{try{const r=await api('v2/files/'+job.id+'/open','POST',{});message(r.message);}catch(e){message(e.message);}};el.append(open);
      const save=node('button','Save to Downloads');save.type='button';save.className='ghost';save.onclick=async()=>{save.disabled=true;try{message(await saveStudioFile(job,api,()=>link.click()));}catch(e){message(e.message);}finally{save.disabled=false;}};el.append(save);
      const location=node('p','Saved locally: '+job.file_path);location.className='v2-file-path';el.append(location);
      const copy=node('button','Copy file path');copy.type='button';copy.className='ghost';
      copy.onclick=async()=>{try{await navigator.clipboard.writeText(job.file_path);message('File path copied. Paste into File Explorer.');}catch{message('Copy the displayed path into File Explorer.');}};el.append(copy);
    }
    root.append(el);
  }
}
function renderProfiles(profiles) {
  const root=$('v2Profiles');if(!changed(root,profiles))return;
  const expanded=new Set([...root.querySelectorAll('article[data-echo-id] details[open]')].map(el=>el.closest('article').dataset.echoId));
  root.replaceChildren();
  if (!profiles.length) root.append(node('p','No persistent Echoes yet.'));
  for(const p of profiles){
    const el=document.createElement('article');el.className='v2-job';el.dataset.echoId=p.id;
    el.append(node('strong',p.payload.title),node('p',(p.enabled?'Active':'Paused')+' · every '+(p.interval_seconds/60)+' min · '+(p.last_status||'Not started')));
    el.append(node('p',p.enabled?'Next eligible: '+new Date(p.next_due*1000).toLocaleString():'No scheduled runs while paused.'));
    const details=document.createElement('details');details.open=expanded.has(p.id);details.append(node('summary','Instructions & memory'),node('pre',p.payload.text));
    details.append(node('pre',p.memory||'No saved memory'));el.append(details);
    const act=(label,action)=>{
      const b=node('button',label);b.type='button';b.className='ghost';
      b.onclick=async()=>{
        let memory='';
        if(action==='delete'&&!confirm('Delete this Echo? Existing results remain in history.'))return;
        if(action==='memory'){memory=prompt('Edit saved Echo context (max 2000 characters)',p.memory);if(memory===null)return;if(memory.length>2000){message('Memory is too long.');return;}}
        try{await api('v2/profiles/'+p.id,'POST',{action,memory});message('Echo updated.');await refresh();}catch(e){message(e.message);}
      };
      el.append(b);
    };
    act(p.enabled?'Pause':'Resume',p.enabled?'pause':'resume');act('Run now','run_now');act('Edit memory','memory');act('Delete','delete');
    root.append(el);
  }
}
const pauseBackground=node('button','Pause new Echo jobs');
pauseBackground.type='button';pauseBackground.className='ghost';
pauseBackground.setAttribute('aria-pressed','false');
$('echoPauseActions').append(pauseBackground);
pauseBackground.onclick=async()=>{
  pauseBackground.disabled=true;
  try {
    const paused=pauseBackground.getAttribute('aria-pressed')!=='true';
    const result=await api('v2/background-pause','POST',{paused});
    pauseBackground.setAttribute('aria-pressed',String(result.paused));
    pauseBackground.textContent=result.paused?'Resume Echo jobs':'Pause new Echo jobs';
    message(result.note);
    await refresh();
  } catch(e){message(e.message);}
  finally{pauseBackground.disabled=false;}
};
let scannedFolders=null;
function renderStorage(data){
  if(!data)return;
  const root=$('v2Storage');
  if(data.folders&&Object.keys(data.folders).length)scannedFolders=data.folders;
  if(!changed(root,[data.volumes,scannedFolders]))return;
  root.replaceChildren();
  for(const vol of data.volumes||[]){
    root.append(node('p',vol.label+' · '+(vol.free_gib==null?'unknown':vol.free_gib+' GiB free / '+vol.total_gib+' GiB')+(vol.low?' · low space':'')+' · '+vol.path));
  }
  if(scannedFolders)for(const [label,gb] of Object.entries(scannedFolders))root.append(node('p',label+': '+gb+' GiB (last scan)'));
}
$('v2ScanStorage').onclick=async()=>{
  const b=$('v2ScanStorage');b.disabled=true;
  try{renderStorage(await api('v2/storage?scan=true'));}catch(e){message(e.message);}finally{b.disabled=false;}
};
async function refresh() {
  if (refreshing || !dialog.open || document.hidden) return;
  refreshing=true;
  try {
    const [s,j,p,day]=await Promise.all([api('v2/status'),api('v2/jobs'),api('v2/profiles'),api('v2/echo/day').catch(()=>null)]);
    if(day)renderDay(day);
    if(!dialog.open)return;
    if (!setting && !guardDirty && !['v2Games','v2Mode','v2Reserve','v2Cap','v2Protect','v2Discord'].includes(document.activeElement?.id)) {$('v2Protect').checked=s.protect;$('v2Discord').checked=s.discord_guard;$('v2Mode').value=s.mode||'auto';$('v2Games').value=(s.games||[]).join('\n');$('v2Reserve').value=s.storage?.reserve_gib||20;$('v2Cap').value=s.storage?.model_cap_gib||35;}
    $('v2Adaptive').textContent=(s.adaptive?.profile||'assistant')+(s.adaptive?.foreground?' · '+s.adaptive.foreground:'');
    renderStorage(s.storage);
    $('v2Counts').textContent='Nexus activity · '+(s.counts?.queued||0)+' queued · '+(s.counts?.running||0)+' running · '+(s.counts?.done||0)+' completed'+(s.voice_active?' · Voice active':'');
    pauseBackground.setAttribute('aria-pressed',String(!!s.background_paused));
    pauseBackground.textContent=s.background_paused?'Resume Echo jobs':'Pause new Echo jobs';
    const r=s.resources;
    $('v2Status').textContent=(s.background_paused?'New Echo jobs paused':r.gaming||r.voice_call||s.protect?'Protection active':'Background work available')+
      ' · CPU '+Math.round(r.cpu_percent)+'% · RAM '+Math.round(r.ram_percent)+'%'+
      (r.free_vram_gb==null?' · VRAM not measured':' · Free VRAM '+r.free_vram_gb.toFixed(1)+' GB')+
      (s.active?' · Echo working':' · Echo idle');
    $('v2StudioFolder').textContent='Files are saved in: '+j.studio_folder;
    renderJobs(j.jobs.filter(x=>['studio','draft'].includes(x.payload.kind)&&x.payload.format!=='text'),$('v2StudioFiles'));
    cachedJobs=j.jobs;
    renderJobs(j.jobs);renderProfiles(p.profiles);
    const [echoState,echoLabel]=echoStatus(s);
    $('echoHero').dataset.echoState=echoState;$('echoHeroStatus').textContent=echoLabel;
    if(dialog.dataset.workspaceTab==='v2TabSpace')renderSpace();
    if(!$('echoFiles').hidden)renderJobs(studioFiles(cachedJobs),$('echoFileList'));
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
  $('v2ReviewedLabel').hidden=kind!=='draft';
  $('v2MemoryLabel').hidden=$('v2Repeat').value==='0';
  $('v2Submit').textContent=$('v2Repeat').value==='0'?(kind==='studio'&&Number($('v2Delay').value)===0?'Create document':'Queue task'):'Create Echo';
  $('v2FormatLabel').hidden=['reminder','system','research'].includes(kind);
  format.querySelector('[value="text"]').disabled=kind==='studio';
  if(kind==='studio' && format.value==='text') format.value='docx';
  $('v2Hint').textContent=kind==='draft'?($('v2Reviewed').checked?'Four sequential local passes. Task and saved memory must total at most 3,200 characters. GameGuard may defer the work.':'Drafts use a small installed local model only. They wait for sufficient measured GPU memory; no external actions are executed.'):
    kind==='system'?'No AI model. Samples CPU and RAM and records a health report. Enter any label in the request field.':
    kind==='research'?'Enter a public search query (max 500 characters). This exact query is sent to a search engine, not your private memory or files.':
    kind==='reminder'?'A quiet notification appears when the app is connected. The result remains in Echo history.':
    format.value==='pptx'?'Separate slides with blank lines. First line is the slide title; remaining lines are bullets.':
    format.value==='xlsx'?'Paste CSV or tab-separated data. Text is not executed as a formula.':
    'Paste paragraphs; use # headings if desired. Output is a basic editable document.';
  if(kind==='draft' && !$('v2Model').options.length) models().catch(e=>message(e.message));
}
$('openV2').onclick=()=>{
  if(dialog.open)return;
  guardDirty=false;cachedProjects=null;projectFetch++;
  $('v2Model').replaceChildren();
  dialog.showModal();selectEchoView('activity');selectTab($('v2TabEcho'));
  fields();refresh();timer=setInterval(()=>{if(!document.hidden)refresh();},10000);
};
$('v2Close').onclick=()=>dialog.close();
dialog.addEventListener('close',()=>{clearInterval(timer);timer=null;projectFetch++;});
$('v2Reviewed').onchange=fields;$('v2Kind').onchange=fields;$('v2Format').onchange=fields;$('v2Repeat').onchange=fields;$('v2Delay').oninput=fields;
$('v2Refresh').onclick=refresh;
function startTask(kind,template=null,reviewed=false){
  selectTab($('v2TabStudio'));
  $('v2Kind').value=kind;
  $('v2Format').value=template?.format||(kind==='studio'?'docx':'text');
  $('v2Title').value=template?.title||'';
  $('v2Text').value=template?.text||'';
  $('v2Repeat').value='0';$('v2Delay').value='0';$('v2Memory').value='';
  $('v2Reviewed').checked=reviewed;
  fields();$('v2Title').focus();$('v2Form').scrollIntoView({block:'start'});
}
function selectEchoView(view){
  for(const button of dialog.querySelectorAll('[data-echo-view]'))button.setAttribute('aria-pressed',String(button.dataset.echoView===view));
  for(const section of dialog.querySelectorAll('[data-echo-section]'))section.hidden=section.dataset.echoSection!==view;
  if(view==='files')renderJobs(studioFiles(cachedJobs),$('echoFileList'));
}
for(const button of dialog.querySelectorAll('[data-echo-view]'))button.onclick=()=>selectEchoView(button.dataset.echoView);
for(const button of dialog.querySelectorAll('[data-echo-kind]'))button.onclick=()=>startTask(button.dataset.echoKind);
$('echoReviewedNew').onclick=()=>startTask('draft',null,true);
$('echoOpenSpace').onclick=()=>selectTab($('v2TabSpace'));
$('echoOpenAgents').onclick=()=>{dialog.close();$('openAgentTeam').click();};
$('echoAskForm').onsubmit=e=>{
  e.preventDefault();
  const text=$('echoAsk').value.trim();if(!text)return;
  const event=new CustomEvent('athena-echo-ask',{cancelable:true,detail:{text,research:$('echoAskWatch').checked}});
  if(window.dispatchEvent(event)){$('echoAsk').value='';dialog.close();}
};
let character='gold';
try{character=echoStyle(localStorage.getItem('athena-echo-style'));}catch{}
$('echoStyle').value=character;$('echoHero').dataset.echoStyle=character;
$('echoStyle').onchange=()=>{
  const style=echoStyle($('echoStyle').value);
  $('echoHero').dataset.echoStyle=style;
  try{localStorage.setItem('athena-echo-style',style);}catch{}
};
function renderSpace(){
  const query=$('spaceSearch').value,filter=$('spaceFilter').value;
  const files=studioFiles(cachedJobs,query,filter),projects=spaceProjects(cachedProjects,query);
  const showDocs=filter!=='projects',showProjects=['all','projects'].includes(filter);
  $('spaceDocuments').hidden=!showDocs;$('spaceProjectsSection').hidden=!showProjects;
  $('spaceCounts').textContent=(showDocs?files.length+' document'+(files.length===1?'':'s'):'')+(showDocs&&showProjects?' · ':'')+
    (showProjects?(cachedProjects===null?'Loading projects…':projects.length+' project'+(projects.length===1?'':'s')):'');
  if(showDocs)renderJobs(files,$('spaceFiles'));
  if(showProjects){
    const root=$('spaceProjects');
    if(changed(root,[cachedProjects===null,projects])){
      root.replaceChildren();
      if(!projects.length)root.append(node('p',cachedProjects===null?'Loading projects…':'No matching projects.'));
      for(const p of projects){
        const row=node('button','');row.type='button';row.className='space-project';
        row.append(node('span',p.icon||'▣'),node('strong',p.name),node('small',Number(p.chats||0)+' chats'));
        row.onclick=()=>{dialog.close();window.dispatchEvent(new CustomEvent('athena-space-project',{detail:{id:p.id}}));};
        root.append(row);
      }
    }
  }
}
async function loadSpaceProjects(){
  const request=++projectFetch;
  try{
    const data=await api('projects');
    if(request!==projectFetch||!dialog.open)return;
    cachedProjects=Array.isArray(data)?data:[];
    if(dialog.dataset.workspaceTab==='v2TabSpace')renderSpace();
  }catch(e){
    if(request!==projectFetch||!dialog.open)return;
    cachedProjects=[];renderSpace();message('Projects: '+e.message);
  }
}
$('spaceSearch').oninput=renderSpace;$('spaceFilter').onchange=renderSpace;
$('spaceCreate').onclick=()=>startTask('studio');
for(const button of dialog.querySelectorAll('[data-space-template]'))button.onclick=()=>startTask('studio',SPACE_TEMPLATES[button.dataset.spaceTemplate]);
$('spaceNewProject').onclick=()=>{dialog.close();window.dispatchEvent(new CustomEvent('athena-space-project',{detail:{id:null}}));};
async function setGuard(){
  setting=true;
  try{await api('v2/guard','POST',{protect:$('v2Protect').checked,discord_guard:$('v2Discord').checked,mode:$('v2Mode').value,games:$('v2Games').value.split('\n').map(x=>x.trim()).filter(Boolean),disk_reserve:Number($('v2Reserve').value),model_cap:Number($('v2Cap').value)});guardDirty=false;message('GameGuard preference saved.');}
  catch(e){message(e.message);}
  finally{setting=false;await refresh();}
}
$('v2Protect').onchange=setGuard;$('v2Discord').onchange=setGuard;$('v2ApplyGuard').onclick=setGuard;$('v2ApplyStorage').onclick=setGuard;$('v2Reserve').oninput=()=>{guardDirty=true;};$('v2Cap').oninput=()=>{guardDirty=true;};$('v2Mode').onchange=()=>{guardDirty=true;};$('v2Games').oninput=()=>{guardDirty=true;};
$('v2Form').onsubmit=async e=>{
  e.preventDefault();if(submitting)return;submitting=true;$('v2Submit').disabled=true;
  try{
    const kind=$('v2Kind').value;
    if(kind==='draft'&&!$('v2Model').value)throw new Error('Install a small local chat model first.');
    const result=await api('v2/jobs','POST',{kind,title:$('v2Title').value,text:$('v2Text').value,
      format:['reminder','system','research'].includes(kind)?'text':$('v2Format').value,model:kind==='draft'?$('v2Model').value:'',
      delay_minutes:Number($('v2Delay').value),repeat_minutes:Number($('v2Repeat').value),
      memory:$('v2Repeat').value==='0'?'':$('v2Memory').value,reviewed:kind==='draft'&&$('v2Reviewed').checked});
    const job=result.job;
    message(result.profile?'Persistent Echo created. GameGuard controls its runs.':job?.download?'Document created. Download it below.':job?.reason||job?.result?.message||'Task saved; check its status.');
    $('v2Text').value='';selectEchoView('activity');selectTab($(!result.profile&&['studio','draft'].includes(kind)?'v2TabStudio':'v2TabEcho'));await refresh();
  }catch(e){message(e.message);}
  finally{submitting=false;$('v2Submit').disabled=false;}
};

 // Refresh visible chat cards even when Studio is closed. No inference or GPU polling.
let cardPollBusy=false;
async function refreshStudioCards(){
  if(cardPollBusy || document.hidden)return;
  const cards=[...document.querySelectorAll('.studio-chat-card[data-studio-id]')]
    .filter(c=>!c.dataset.terminal && /^[0-9a-f]{32}$/.test(c.dataset.studioId)).slice(-8);
  if(!cards.length)return;
  cardPollBusy=true;
  try{
    for(const card of cards){
      if(!card.isConnected)continue;
      try{
        const j=await api('v2/jobs/'+card.dataset.studioId);
        if(!card.isConnected)continue;
        const small=card.querySelector('.small'), actions=card.lastElementChild;
        small.textContent=j.download?'Document created and available to download.':j.reason||j.result?.message||({running:'Creating document…',queued:'Waiting',review:'Needs attention',cancelled:'Cancelled'})[j.status]||j.status;
        let link=actions.querySelector('a');
        if(j.download==='/api/v2/files/'+card.dataset.studioId){
          if(!link){link=node('a','Download '+(j.payload.format||'file').toUpperCase());link.className='side-link';link.download='';link.href=j.download;actions.prepend(link);}
          if(!actions.querySelector('[data-studio-open]')){
            const open=node('button','Open file');open.type='button';open.className='ghost';open.dataset.studioOpen=card.dataset.studioId;actions.prepend(open);
          }
          card.dataset.terminal='true';
        }else{
          link?.remove();actions.querySelector('[data-studio-open]')?.remove();
          if(['done','review','cancelled'].includes(j.status))card.dataset.terminal='true';
        }
      }catch(e){/* Keep the last known state; Studio can be opened to retry. */}
    }
  }finally{cardPollBusy=false;}
}
setInterval(refreshStudioCards,5000);

function renderDay(day){
  const a=$('echoAgenda'),m=$('echoMail'),o=day.outlook;
  if(changed(a,[day.reminders,o.agenda])){
    a.replaceChildren();
    if(!day.reminders.length&&!o.agenda.length)a.append(node('p','Nothing upcoming yet. Add a reminder or connect Outlook.'));
    for(const r of day.reminders){const item=node('div','');item.className='echo-item';item.append(node('strong',r.text),node('p',r.when));a.append(item);}
    for(const r of o.agenda){const item=node('div','');item.className='echo-item';item.append(node('strong',r.title),node('p',(r.account?r.account+' · ':'')+r.when));a.append(item);}
  }
  if(changed(m,[o.status,o.mail,o.checked,o.accounts])){
    m.replaceChildren(node('p',o.status));
    if(o.checked)m.append(node('p','Last checked '+new Date(o.checked*1000).toLocaleTimeString()));
    for(const account of o.accounts||[])m.append(node('p','Connected: '+account));
    if(o.checked&&!o.mail.length)m.append(node('p','No unread emails in the last check.'));

    for(const r of o.mail){const item=node('div','');item.className='echo-item';item.append(node('strong',(r.important?'Watched · ':'')+r.subject),node('p',(r.account?r.account+' · ':'')+r.sender+' · '+r.received));m.append(item);}
  }
  const gmail=$('echoGmailAccounts');
  if(gmail&&changed(gmail,o.gmail_accounts||[])){
    gmail.replaceChildren();
    for(const address of o.gmail_accounts||[]){
      const row=node('div','');row.className='echo-item';row.append(node('strong',address));
      const button=node('button','Disconnect');button.type='button';button.className='ghost';
      button.onclick=async()=>{if(!confirm('Disconnect '+address+' from Athena?'))return;try{await api('v2/echo/gmail?address='+encodeURIComponent(address),'DELETE');message('Gmail disconnected.');await refresh();}catch(e){message(e.message);}};
      row.append(button);gmail.append(row);
    }
  }
  if(!echoDirty){
    $('echoOutlook').checked=o.outlook_enabled??o.enabled;
    $('echoAllAccounts').checked=!!o.all_accounts;
    $('echoWatch').value=o.watch||'';
  }
}
$('echoRefresh').onclick=refresh;
$('echoInboxRefresh').onclick=async()=>{try{await api('v2/echo/refresh','POST',{});message('Inbox refresh requested.');await refresh();}catch(e){message(e.message);}};
for(const id of ['echoOutlook','echoAllAccounts','echoWatch'])$(id).oninput=()=>{echoDirty=true;};
$('echoSaveConnections').onclick=async()=>{try{await api('v2/echo/outlook','POST',{enabled:$('echoOutlook').checked,all_accounts:$('echoAllAccounts').checked,watch:$('echoWatch').value});echoDirty=false;message('Echo connection preferences saved.');await refresh();}catch(e){message(e.message);}};
$('echoReminderForm').onsubmit=async e=>{e.preventDefault();try{await api('v2/echo/reminder','POST',{text:$('echoReminderText').value,at:$('echoReminderAt').value});$('echoReminderText').value='';message('Reminder saved.');await refresh();}catch(e){message(e.message);}};

$('echoGmailForm').onsubmit=async e=>{
  e.preventDefault();
  const address=$('echoGmailAddress'),secret=$('echoGmailPassword'),button=$('echoGmailConnect');
  button.disabled=true;
  try{
    await api('v2/echo/gmail','POST',{address:address.value,app_password:secret.value});
    address.value='';message('Gmail connected. Inbox refresh requested.');await refresh();
  }catch(error){message(error.message);}
  finally{secret.value='';button.disabled=false;}
};


// A single intentional click opens the authentic Outlook account provider.
// "Opened" is not a verified mailbox; that status changes only after a successful check.
$('echoConnectOutlook').onclick=async()=>{
  const button=$('echoConnectOutlook');button.disabled=true;
  try{
    await api('v2/echo/outlook/connect','POST',{});
    echoDirty=false;
    message('Outlook opened. Add or sign into your accounts there, then return and refresh Echo.');
    await refresh();
  }catch(e){message(e.message);}
  finally{button.disabled=false;}
};
$('echoConnectGmail').onclick=()=>{
  $('echoGmailDetails').open=true;
  $('echoGmailAddress').focus();
};

$('runDiagnostics')?.addEventListener('click', async () => {
  const button = $('runDiagnostics'), output = $('diagnosticsResults');
  button.disabled = true;
  output.textContent = 'Checking Athena… This may take a moment.';
  try {
    const result = await api('v2/diagnostics', 'POST');
    output.textContent = result.checks.map(c => c.name + ' — ' + c.status.toUpperCase() + '\n' + c.detail).join('\n\n');
  } catch (err) {
    output.textContent = 'Diagnostics could not complete: ' + err.message;
  } finally { button.disabled = false; }
});

// An explicit one-shot resource sample, no persistent polling or model warmup.
$('v2Benchmark')?.addEventListener('click',async()=>{
  const button=$('v2Benchmark'),root=$('v2BenchmarkResults');
  button.disabled=true;root.hidden=false;root.textContent='Measuring current resources…';
  try{
    const r=await api('v2/benchmark','POST',{});
    const read=(value,unit)=>value==null?'Not measured':value+unit;
    const cards=node('div','');cards.className='v2-benchmark-grid';
    for(const [label,value] of [
      ['Athena CPU',read(r.athena_cpu_percent,'%')],
      ['Athena memory (RSS)',read(r.athena_rss_mib,' MiB')],
      ['System CPU',read(r.system_cpu_percent,'%')],
      ['System RAM',read(r.system_ram_percent,'%')],
      ['GPU load',r.gpu_sample_requested?read(r.gpu?.usage_percent,'%'):'Skipped · protected'],
      ['GPU memory',r.gpu_sample_requested?read(r.gpu?.memory_used_gb,' GiB'):'Skipped · protected']
    ]){
      const card=node('div','');card.append(node('small',label),node('strong',value));cards.append(card);
    }
    const info=node('p','Sample: '+r.sample_seconds+' s · '+r.process_count+' server/child process(es) · '+(r.gpu?.name||'GPU adapter not identified'));
    info.className='v2-note';
    const scope=node('p',r.scope);scope.className='v2-note';
    root.replaceChildren(cards,info,scope);
  }catch(e){root.textContent='Resource check could not complete: '+e.message;}
  finally{button.disabled=false;}
});
