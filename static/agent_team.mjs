// View of actual NDJSON agent events. No simulated progress or background polling.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const captions = {queued:'Queued',running:'Working',complete:'Returned',failed:'Failed',blocked:'Protected',stopped:'Stopped',skipped:'Not run'};
const statuses = new Set(Object.keys(captions));
export function startTeam(ev) {
  const workers = (Array.isArray(ev.workers) ? ev.workers : []).slice(0,20).map(w => ({
    id:String(w.id), name:String(w.name), assignment:String(w.assignment), status:'queued',
  }));
  return {workers, lead:{id:'lead',name:'Athena',assignment:'Combine the specialist deliverables and complete the actual request with normal permissions.',status:'queued'}, slots:1};
}
export function applyAgentEvent(team, ev) {
  if (!team || !statuses.has(ev.status)) return;
  const worker = ev.id === 'lead' ? team.lead : team.workers.find(w => w.id === String(ev.id));
  if (!worker) return;
  worker.status = ev.status;
  if (typeof ev.note === 'string') worker.note = ev.note.slice(0,2000);
  if(Number.isFinite(ev.elapsed_ms)&&ev.elapsed_ms>=0)worker.elapsed_ms=ev.elapsed_ms;
}
export function finishTeam(team, stopped=false) {
  if (!team) return;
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
  const card = w => {
    const status=statuses.has(w.status)?w.status:'queued';
    const duration=Number.isFinite(w.elapsed_ms)?' · '+(w.elapsed_ms/1000).toFixed(1)+'s':'';
    return '<details class="agent-worker" data-agent-id="'+esc(w.id)+'" data-agent-status="'+status+'"'+(expanded.has(String(w.id))?' open':'')+'><summary><span class="agent-dot" aria-hidden="true"></span><strong>'+esc(w.name)+'</strong><span class="agent-worker-status">'+captions[status] + esc(duration)+'</span></summary><div class="agent-worker-body"><div>'+esc(w.assignment)+'</div>'+(w.note?'<div class="agent-note">'+esc(w.note)+'</div>':'')+'</div></details>';
  };
  return '<section class="agent-team" aria-label="Live agent team"><header class="agent-team-header"><div><strong>Agent team</strong><div class="agent-team-sub">'+count+' specialists + Athena · one local inference slot</div></div>'+(streaming?'<button class="ghost agent-stop" type="button" data-agent-stop>Stop</button>':'')+'</header><div class="agent-team-info" role="status"><span>'+esc(state)+'</span><span>'+complete+'/'+count+' returned</span></div><progress class="agent-progress" max="'+Math.max(count,1)+'" value="'+handled+'" aria-label="Specialist stages finished"></progress>'+(current?'<div class="agent-now"><span class="agent-dot" aria-hidden="true"></span><div><strong>'+esc(current.name)+'</strong><div>'+esc(current.note||current.assignment)+'</div></div></div>':'')+(streaming&&last?'<div class="agent-recent"><strong>'+esc(last.name)+' returned</strong><div>'+esc((last.note||'').slice(0,180))+'</div></div>':'')+(Array.isArray(team.evidence)?'<div class="agent-evidence">Local project evidence'+(team.evidence.length?' · '+team.evidence.map(esc).join(', '):' · file list')+'</div>':'')+'<div class="agent-grid">'+team.workers.map(card).join('')+'</div><div class="agent-lead">'+card(team.lead)+'</div></section>';
}
