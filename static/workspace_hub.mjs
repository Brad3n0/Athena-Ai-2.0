// Lightweight selectors for real, verified Studio files and existing chat projects.
const FORMATS = new Set(['docx','pptx','xlsx','pdf']);
export const ECHO_STYLES = ['gold','blue','silver'];
export const echoStyle = value => ECHO_STYLES.includes(value) ? value : 'gold';
export const SPACE_TEMPLATES = Object.freeze({
  todo: {title:'To-do list',format:'docx',text:'# Priorities\n- [ ] First priority\n- [ ] Second priority\n\n# This week\n- [ ] Add your tasks\n\n# Notes\nAdd deadlines and follow-ups here.'},
  study: {title:'Study notes',format:'docx',text:'# Topic\nAdd the chapter or subject.\n\n# Key concepts\n- Define the main ideas.\n\n# Examples\nAdd examples here.\n\n# Practice questions\n1. What is the main concept?\n2. How would you apply it?'},
  tracker: {title:'Weekly tracker',format:'xlsx',text:'Task,Owner,Monday,Tuesday,Wednesday,Thursday,Friday,Status\nExample task,,,,,,,Not started'},
  slides: {title:'Presentation outline',format:'pptx',text:'Title\n- Add your name and topic\n\nIntroduction\n- Explain the main question\n\nKey findings\n- Add evidence and examples\n\nConclusion\n- Summarize your main point\n- Add sources'}
});
const queryMatches = (query,...values) => {
  const terms=String(query||'').toLowerCase().trim().split(/\s+/).filter(Boolean);
  const hay=values.map(x=>String(x??'')).join(' ').toLowerCase();
  return terms.every(t=>hay.includes(t));
};
export function studioFiles(jobs,query='',format='all'){
  return (Array.isArray(jobs)?jobs:[]).filter(j=>j?.status==='done' &&
    /^[0-9a-f]{32}$/.test(j.id) && j.download==='/api/v2/files/'+j.id &&
    FORMATS.has(j.result?.format) && (format==='all'||j.result.format===format) &&
    queryMatches(query,j.payload?.title,j.result.format,j.file_path?.split(/[\\/]/).at(-1)));
}
export function spaceProjects(projects,query=''){
  return (Array.isArray(projects)?projects:[]).filter(p=>p && typeof p.id==='string' && typeof p.name==='string' && queryMatches(query,p.name));
}
export function echoStatus(s={}){
  if(s.background_paused)return ['paused','New tasks paused'];
  if(s.active)return ['working','Working on a task'];
  if(s.protect||s.resources?.gaming||s.resources?.voice_call)return ['protected','Waiting for GameGuard'];
  if(s.counts?.queued)return ['queued',s.counts.queued+' task'+(s.counts.queued===1?'':'s')+' waiting'];
  return ['idle','Ready for your next task'];
}
