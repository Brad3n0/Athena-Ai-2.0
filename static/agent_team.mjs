// View of actual NDJSON agent events. No simulated progress or background polling.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const captions = {queued:'Queued',running:'Working',complete:'Returned',failed:'Failed',blocked:'Protected',stopped:'Stopped',skipped:'Not run'};
const statuses = new Set(Object.keys(captions));
export function startTeam(ev) {
  const workers = (Array.isArray(ev.workers) ? ev.workers : []).slice(0,20).map(w => ({
    id:String(w.id), name:String(w.name), assignment:String(w.assignment), status:'queued',
  }));
  return {workers, lead:{id:'lead',name:'Athena',assignment:'Combine the specialist deliverables and complete the actual request with normal permissions.',status:'queued'}, slots:1,task:String(ev.task||"").slice(0,500),actions:[]};
}
export function applyAgentEvent(team, ev) {
  if (!team || !statuses.has(ev.status)) return;
  const worker = ev.id === 'lead' ? team.lead : team.workers.find(w => w.id === String(ev.id));
  if (!worker) return;
  worker.status = ev.status;
  if (typeof ev.note === 'string') worker.note = ev.note.slice(0,2000);
  if(Number.isFinite(ev.elapsed_ms)&&ev.elapsed_ms>=0)worker.elapsed_ms=ev.elapsed_ms;
}
export function applyAgentAction(team, ev) {
  if(!team || !['running','complete','failed','blocked','stopped'].includes(ev.status))return;
  const id=String(ev.id), actionId=String(ev.action_id||'').slice(0,100);
  if(!actionId || ![...team.workers,team.lead].some(w=>w.id===id))return;
  team.actions ||= [];
  let a=team.actions.find(a=>a.id===id&&a.action_id===actionId);
  if(!a){if(team.actions.length>=60)return; a={id,action_id:actionId,tool:String(ev.tool||'Action').slice(0,80)};team.actions.push(a);}
  a.status=ev.status;
  a.detail=String(ev.detail||'').slice(0,500);
  if(typeof ev.result==='string')a.result=ev.result.slice(0,1600);
}
export function finishTeam(team, stopped=false) {
  if (!team) return;
  for(const a of team.actions||[])if(a.status==="running"){a.status=stopped?"stopped":"failed";a.detail="Action ended without a result."; }
  for (const w of [...team.workers,team.lead]) {
    if (w.status === 'running') w.status = stopped ? 'stopped' : 'failed';
    else if (w.status === 'queued') w.status = stopped ? 'stopped' : 'skipped';
  }
}
export function agentTeamHtml(team, streaming, expanded = new Set()) {
  if (!team || !Array.isArray(team.workers) || !team.lead) return '';
  const count = team.workers.length, complete = team.workers.filter(w=>w.status==='complete').length;
  const handled = team.workers.filter(w=>!['queued','running'].includes(w.status)).length;
  const active = [...team.workers, team.lead].filter(w=>w.status==='running').map(w=>w.name);
  const current=[...team.workers,team.lead].find(w=>w.status==='running');
  const last=[...team.workers].reverse().find(w=>w.status==='complete');
  const state = streaming ? (active.length ? active.join(', ') + ' working' : 'Preparing team') :
    team.lead.status==='complete' ? 'Athena returned' : 'Team ended';
  const recentAction=(team.actions||[]).at(-1);
  const card = w => {
    const status=statuses.has(w.status)?w.status:'queued';
    const duration=Number.isFinite(w.elapsed_ms)?' · '+(w.elapsed_ms/1000).toFixed(1)+'s':'';
    return '<details class="agent-worker" data-agent-id="'+esc(w.id)+'" data-agent-status="'+status+'"'+(expanded.has(String(w.id))?' open':'')+'><summary><span class="agent-dot" aria-hidden="true"></span><strong>'+esc(w.name)+'</strong><span class="agent-worker-status">'+captions[status] + esc(duration)+'</span></summary><div class="agent-worker-body"><div>'+esc(w.assignment)+'</div>'+(w.note?'<div class="agent-note">'+esc(w.note)+'</div>':'')+'</div></details>';
  };
  return '<section class="agent-team" aria-label="Live agent team"><header class="agent-team-header"><div><strong>Agent team</strong><div class="agent-team-sub">'+count+' specialists + Athena · one local inference slot</div></div>'+'<div class="agent-controls"><button class="ghost agent-stop" type="button" data-agent-monitor>Open workspace</button>'+(streaming?'<button class="ghost agent-stop" type="button" data-agent-stop>Stop</button>':'')+'</div></header><div class="agent-team-info" role="status"><span>'+esc(state)+'</span><span>'+complete+'/'+count+' returned</span></div><progress class="agent-progress" max="'+Math.max(count,1)+'" value="'+handled+'" aria-label="Specialist stages finished"></progress>'+(current?'<div class="agent-now"><span class="agent-dot" aria-hidden="true"></span><div><strong>'+esc(current.name)+'</strong><div>'+esc(current.note||current.assignment)+'</div></div></div>':'')+(streaming&&last?'<div class="agent-recent"><strong>'+esc(last.name)+' returned</strong><div>'+esc((last.note||'').slice(0,180))+'</div></div>':'')+(recentAction?'<div class="agent-evidence">Latest action · '+esc(recentAction.tool.replaceAll('_',' '))+' · '+esc(recentAction.status)+'</div>':'')+(Array.isArray(team.evidence)?'<div class="agent-evidence">Local project evidence'+(team.evidence.length?' · '+team.evidence.map(esc).join(', '):' · file list')+'</div>':'')+'<div class="agent-grid">'+team.workers.map(card).join('')+'</div><div class="agent-lead">'+card(team.lead)+'</div></section>';
}

export function agentWorkspaceHtml(team, streaming, selected='all') {
  if(!team||!Array.isArray(team.workers)||!team.lead)return '';
  const roster=[...team.workers,team.lead];
  const active=roster.filter(w=>w.status==='running');
  const returned=team.workers.filter(w=>w.status==='complete').length;
  const actionList=Array.isArray(team.actions)?team.actions:[];
  const complete=actionList.filter(a=>a.status==='complete').length;
  const visible=selected==='all'?roster:roster.filter(w=>w.id===selected);
  const actionHtml=a=>{
    const w=roster.find(w=>w.id===a.id);
    return '<article class="agent-action" data-agent-status="'+(statuses.has(a.status)?a.status:'queued')+'"><span class="agent-dot"></span><div><div class="agent-action-head"><strong>'+esc(w?.name||'Agent')+' · '+esc(a.tool.replaceAll('_',' '))+'</strong><small>'+esc(a.status==='complete'?'Result received':captions[a.status]||'Unknown')+'</small></div><div>'+esc(a.detail)+'</div>'+(a.result?'<pre>'+esc(a.result)+'</pre>':'')+'</div></article>';
  };
  return '<div class="agent-monitor-summary"><div><span>Specialists returned</span><strong>'+returned+' / '+team.workers.length+'</strong></div><div><span>Tool results</span><strong>'+complete+'</strong></div><div><span>Model slots</span><strong>1</strong></div></div>'
    +'<div class="agent-monitor-task"><strong>'+esc(streaming?(active.length?active.map(w=>w.name).join(', ')+' working':'Preparing next stage'):'Team ended')+'</strong><div>'+esc(team.task||'Agent team task')+'</div></div>'
    +'<div class="agent-monitor-grid"><nav class="agent-roster" aria-label="Filter agents"><button type="button" data-monitor-role="all" aria-pressed="'+(selected==='all')+'">All agents <small>'+roster.length+'</small></button>'
    +roster.map(w=>'<button type="button" data-monitor-role="'+esc(w.id)+'" data-agent-status="'+(statuses.has(w.status)?w.status:'queued')+'" aria-pressed="'+(selected===w.id)+'"><span class="agent-dot"></span><strong>'+esc(w.name)+'</strong><small>'+esc(captions[w.status]||'Queued')+'</small></button>').join('')
    +'</nav><div class="agent-monitor-detail"><h3>Activity</h3><div class="agent-monitor-actions">'+(actionList.filter(a=>selected==='all'||a.id===selected).map(actionHtml).join('')||'<p class="agent-quiet">No tool actions reported yet. Model-only assignments are shown below.</p>')+'</div><h3>Assignments &amp; results</h3>'
    +visible.map(w=>'<article class="agent-deliverable" data-agent-status="'+(statuses.has(w.status)?w.status:'queued')+'"><div class="agent-action-head"><strong><span class="agent-dot"></span> '+esc(w.name)+'</strong><small>'+esc(captions[w.status]||'Queued')+(Number.isFinite(w.elapsed_ms)?' · '+(w.elapsed_ms/1000).toFixed(1)+'s':'')+'</small></div><div>'+esc(w.assignment)+'</div>'+(w.note?'<pre>'+esc(w.note)+'</pre>':'')+'</article>').join('')+'</div></div>';
}
