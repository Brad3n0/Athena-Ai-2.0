// View of actual NDJSON agent events. No simulated progress or background polling.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const captions = {queued:'Queued',running:'Working',complete:'Returned',failed:'Failed',blocked:'Protected',stopped:'Stopped',skipped:'Not run',pending:'Awaiting result'};
const statuses = new Set(Object.keys(captions));
export function startTeam(ev) {
  const workers = (Array.isArray(ev.workers) ? ev.workers : []).slice(0,20).map(w => ({
    id:String(w.id), name:String(w.name), assignment:String(w.assignment), browserStrategy:String(w.browser_strategy||'').slice(0,60), status:'queued',
  }));
  return {workers, lead:{id:'lead',name:'Athena',assignment:'Combine the specialist deliverables and complete the actual request with normal permissions.',status:'queued'}, slots:1,browserTeam:!!ev.browser_team,browserSlots:Math.max(1,Math.min(4,Number(ev.browser_slots)||1)),parallelBrowsers:!!ev.parallel_browsers,task:String(ev.task||"").slice(0,500),actions:[],timeline:[],revision:0,started:Date.now()};
}
function record(team, worker, status, detail='') {
  team.revision=(team.revision||0)+1;
  const timeline=team.timeline ||= [];
  const now=Date.now();
  timeline.push({id:worker.id,name:worker.name,status,detail:String(detail).slice(0,100),ms:Math.max(0,now-(team.started||now))});
  if(timeline.length>80)timeline.shift();
}
export function applyAgentEvent(team, ev) {
  if (!team || !statuses.has(ev.status)) return;
  const worker = ev.id === 'lead' ? team.lead : team.workers.find(w => w.id === String(ev.id));
  if (!worker) return;
  const previous=worker.status;
  if (['complete','failed','blocked','stopped','skipped'].includes(previous) && ['queued','running'].includes(ev.status))return;
  worker.status = ev.status;
  if(previous!==ev.status)record(team,worker,ev.status);
  else if(typeof ev.note==='string'&&ev.note!==worker.note)team.revision=(team.revision||0)+1;
  if (typeof ev.note === 'string') worker.note = ev.note.slice(0,2000);
  if(Number.isFinite(ev.elapsed_ms)&&ev.elapsed_ms>=0)worker.elapsed_ms=ev.elapsed_ms;
}
export function applyAgentAction(team, ev) {
  if(!team || !['running','complete','failed','blocked','stopped','pending'].includes(ev.status))return;
  const id=String(ev.id), actionId=String(ev.action_id||'').slice(0,100);
  if(!actionId || ![...team.workers,team.lead].some(w=>w.id===id))return;
  team.actions ||= [];
  let a=team.actions.find(a=>a.id===id&&a.action_id===actionId);
  if(!a){if(team.actions.length>=60)return; a={id,action_id:actionId,tool:String(ev.tool||'Action').slice(0,80)};team.actions.push(a);}
  const worker=[...team.workers,team.lead].find(w=>w.id===id);
  if(['complete','failed','blocked','stopped'].includes(a.status)&&['running','pending'].includes(ev.status))return;
  if(a.status!==ev.status)record(team,worker,ev.status,a.tool.replaceAll('_',' '));
  else team.revision=(team.revision||0)+1;
  a.status=ev.status;
  a.detail=String(ev.detail||'').slice(0,500);
  if(typeof ev.result==='string')a.result=ev.result.slice(0,1600);
}
const browserLabels={browser_backend:'Browser controller',noca_scroll:'NOCA scroll',noca_navigate:'NOCA navigation',open_browser:'Browser opened',open_tab:'Tab opened',navigate:'Navigating',search:'Searching',scan_results:'Reviewing listings',consider_result:'Inspecting candidate',move_pointer:'Moving browser cursor',click_link:'Link clicked',scroll:'Scrolled page',read_page:'Reading page',close_browser:'Browser closed'};
export function applyAgentBrowserEvent(team,ev){
  if(!team||(!team.browser&&!['browser','browser_action'].includes(ev.step)))return;
  const activity=team.browser ||= {actions:[],message:'',stopped:false};
  if(ev.step==='browser'){
    activity.message=String(ev.message||'').slice(0,350);
    activity.stopped=!!ev.stopped;
    if(Array.isArray(ev.actions))activity.actions=ev.actions.slice(-40);
  }else if(ev.step==='browser_action'&&ev.action){
    if(!activity.actions.some(a=>a.seq===ev.action.seq&&String(a.agent_id||'lead')===String(ev.action.agent_id||'lead')))activity.actions.push(ev.action);
    activity.actions=activity.actions.slice(-40);
  }else if(ev.step==='search'||ev.step==='read'){
    activity.message=ev.step==='search'?'Searching · '+String(ev.query||'').slice(0,160):'Source · '+String(ev.title||ev.url||'').slice(0,160);
  }else if(ev.step==='write')activity.message='Writing from retrieved sources';
  else return;
  team.revision=(team.revision||0)+1;
}
function browserActivityHtml(team,streaming,selected){
  if(selected!=='all'&&selected!=='lead'&&!team.browserTeam)return '';
  const b=team.browser;
  if(!b)return '';
  const roster=[...team.workers,team.lead];
  const name=id=>roster.find(w=>w.id===String(id))?.name||'Athena';
  const rows=(b.actions||[]).filter(a=>selected==='all'||String(a.agent_id||'lead')===selected).slice(-12).reverse();
  const heading=team.browserTeam?(selected==='all'?(team.parallelBrowsers?'Independent browsers · agent activity':'Shared browser · agent activity'):name(selected)+' · browser activity'):(rows.length?'Live browser activity · Athena':'Research activity · Athena');
  return '<div class="agent-browser"><div class="agent-browser-head"><span class="agent-browser-icon" aria-hidden="true">↗</span><div><strong>'+esc(heading)+'</strong><div>'+esc(b.message||'Opening research browser')+'</div></div></div><div class="agent-browser-log">'+rows.map(a=>'<div><span>'+esc((team.browserTeam?name(a.agent_id)+' · ':'')+(browserLabels[a.action]||a.action))+'</span><small>'+esc(a.detail)+'</small></div>').join('')+'</div></div>';
}
export function finishTeam(team, stopped=false) {
  if (!team) return;
  team.revision=(team.revision||0)+1;
  for(const a of team.actions||[])if(a.status==="running"){a.status=stopped?"stopped":"failed";a.detail="Action ended without a result."; }
  for (const w of [...team.workers,team.lead]) {
    if (w.status === 'running') w.status = stopped ? 'stopped' : 'failed';
    else if (w.status === 'queued') w.status = stopped ? 'stopped' : 'skipped';
  }
}
export function agentTeamHtml(team, streaming, expanded = new Set()) {
  if (!team || !Array.isArray(team.workers) || !team.lead) return '';
  const count = team.workers.length, complete = team.workers.filter(w=>w.status==='complete').length;
  const handled = team.workers.filter(w=>!['queued','running','pending'].includes(w.status)).length;
  const active = [...team.workers, team.lead].filter(w=>w.status==='running').map(w=>w.name);
  const current=[...team.workers,team.lead].find(w=>w.status==='running');
  const last=[...team.workers].reverse().find(w=>w.status==='complete');
  const state = streaming ? (active.length ? active.join(', ') + ' working' : team.lead.status==='pending' ? 'Awaiting action result' : 'Preparing team') :
    team.lead.status==='complete' ? 'Athena returned' : 'Team ended';
  const recentAction=(team.actions||[]).at(-1);
  const card = w => {
    const status=statuses.has(w.status)?w.status:'queued';
    const duration=Number.isFinite(w.elapsed_ms)?' · '+(w.elapsed_ms/1000).toFixed(1)+'s':'';
    return '<details class="agent-worker" data-agent-id="'+esc(w.id)+'" data-agent-status="'+status+'"'+(expanded.has(String(w.id))?' open':'')+'><summary><span class="agent-dot" aria-hidden="true"></span><strong>'+esc(w.name)+'</strong><span class="agent-worker-status">'+captions[status] + esc(duration)+'</span></summary><div class="agent-worker-body"><div>'+esc(w.assignment)+'</div>'+(w.note?'<div class="agent-note">'+esc(w.note)+'</div>':'')+'</div></details>';
  };
  return '<section class="agent-team" aria-label="Live agent team"><header class="agent-team-header"><div><strong>Agent team</strong><div class="agent-team-sub">'+count+' specialists + Athena · '+(team.browserTeam?(team.parallelBrowsers?team.browserSlots+' concurrent browser slots':'shared browser · turns'):'one local inference slot')+'</div></div>'+'<div class="agent-controls"><button class="ghost agent-stop" type="button" data-agent-monitor>Open workspace</button>'+(streaming?'<button class="ghost agent-stop" type="button" data-agent-stop>Stop</button>':'')+'</div></header><div class="agent-team-info" role="status"><span>'+esc(state)+'</span><span>'+complete+'/'+count+' returned</span></div><progress class="agent-progress" max="'+Math.max(count,1)+'" value="'+handled+'" aria-label="Specialist stages finished"></progress>'+(current?'<div class="agent-now"><span class="agent-dot" aria-hidden="true"></span><div><strong>'+esc(current.name)+'</strong><div>'+esc(current.note||current.assignment)+'</div></div></div>':'')+(streaming&&last?'<div class="agent-recent"><strong>'+esc(last.name)+' returned</strong><div>'+esc((last.note||'').slice(0,180))+'</div></div>':'')+(recentAction?'<div class="agent-evidence">Latest action · '+esc(recentAction.tool.replaceAll('_',' '))+' · '+esc(recentAction.status)+'</div>':'')+(Array.isArray(team.evidence)?'<div class="agent-evidence">Local project evidence'+(team.evidence.length?' · '+team.evidence.map(esc).join(', '):' · file list')+'</div>':'')+'<div class="agent-grid">'+team.workers.map(card).join('')+'</div><div class="agent-lead">'+card(team.lead)+'</div></section>';
}

export function agentWorkspaceHtml(team, streaming, selected='all') {
  if(!team||!Array.isArray(team.workers)||!team.lead)return '';
  const roster=[...team.workers,team.lead];
  const active=roster.filter(w=>w.status==='running');
  const returned=team.workers.filter(w=>w.status==='complete').length;
  const actionList=Array.isArray(team.actions)?team.actions:[];
  const complete=actionList.filter(a=>a.status==='complete').length;
  const pending=actionList.filter(a=>a.status==='pending').length;
  const timeline=(Array.isArray(team.timeline)?team.timeline:[]).filter(e=>selected==='all'||e.id===selected).slice(-12).reverse();
  const visible=selected==='all'?roster:roster.filter(w=>w.id===selected);
  const actionHtml=a=>{
    const w=roster.find(w=>w.id===a.id);
    return '<article class="agent-action" data-agent-status="'+(statuses.has(a.status)?a.status:'queued')+'"><span class="agent-dot"></span><div><div class="agent-action-head"><strong>'+esc(w?.name||'Agent')+' · '+esc(a.tool.replaceAll('_',' '))+'</strong><small>'+esc(a.status==='complete'?'Result received':captions[a.status]||'Unknown')+'</small></div><div>'+esc(a.detail)+'</div>'+(a.result?'<pre>'+esc(a.result)+'</pre>':'')+'</div></article>';
  };
  return '<div class="agent-monitor-summary"><div><span>Specialists returned</span><strong>'+returned+' / '+team.workers.length+'</strong></div><div><span>Tool results</span><strong>'+complete+(pending?' <small>· '+pending+' pending</small>':'')+'</strong></div><div><span>'+(team.browserTeam?'Browser slots':'Model slots')+'</span><strong>'+ (team.browserTeam?team.browserSlots||1:1) +'</strong></div></div>'
    +'<div class="agent-monitor-task"><strong>'+esc(streaming?(active.length?active.map(w=>w.name).join(', ')+' working':'Preparing next stage'):'Team ended')+'</strong><div>'+esc(team.task||'Agent team task')+'</div></div>'
    +browserActivityHtml(team,streaming,selected)+'<div class="agent-monitor-grid"><nav class="agent-roster" aria-label="Filter agents"><button type="button" data-monitor-role="all" aria-pressed="'+(selected==='all')+'">All agents <small>'+roster.length+'</small></button>'
    +roster.map(w=>'<button type="button" data-monitor-role="'+esc(w.id)+'" data-agent-status="'+(statuses.has(w.status)?w.status:'queued')+'" aria-pressed="'+(selected===w.id)+'"><span class="agent-dot"></span><strong>'+esc(w.name)+'</strong><small>'+esc(captions[w.status]||'Queued')+'</small></button>').join('')
    +'</nav><div class="agent-monitor-detail"><h3>Activity</h3><div class="agent-monitor-actions">'+(actionList.filter(a=>selected==='all'||a.id===selected).slice().reverse().map(actionHtml).join('')||'<p class="agent-quiet">No tool actions reported yet. Model-only assignments are shown below.</p>')+'</div>'+(timeline.length?'<h3>Recent transitions</h3><div class="agent-timeline" aria-label="Observed agent transitions">'+timeline.map(e=>'<div><span class="agent-timeline-time">'+(e.ms/1000).toFixed(1)+'s</span><span><strong>'+esc(e.name)+'</strong>'+ (e.detail?' · '+esc(e.detail):'')+'</span><span>'+esc(captions[e.status]||e.status)+'</span></div>').join('')+'</div>':'')+'<h3>Assignments &amp; results</h3>'
    +visible.map(w=>'<article class="agent-deliverable" data-agent-status="'+(statuses.has(w.status)?w.status:'queued')+'"><div class="agent-action-head"><strong><span class="agent-dot"></span> '+esc(w.name)+'</strong><small>'+esc(captions[w.status]||'Queued')+(Number.isFinite(w.elapsed_ms)?' · '+(w.elapsed_ms/1000).toFixed(1)+'s':'')+'</small></div><div>'+esc(w.assignment)+'</div>'+(w.note?'<pre>'+esc(w.note)+'</pre>':'')+'</article>').join('')+'</div></div>';
}
