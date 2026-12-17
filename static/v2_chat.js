// Local Assistant presentation helpers; no extra inference.
export function assistantPresentation(mode, persona, message) {
  if(message?.voice)return false;
  if(message?.presentation)return message.presentation==='assistant';
  return mode==='assistant' && (persona||'assistant')==='assistant';
}
export function sourcesFromTools(tools, research) {
  const found=new Map();
  const add=(item,read,kind='search')=>{
    let parsed;
    try {parsed=new URL(item?.url);} catch{return;}
    if(!['http:','https:'].includes(parsed.protocol)||parsed.username||parsed.password)return;
    parsed.hash='';
    const url=parsed.href;
    if(found.get(url)?.read&&!read)return;
    const icon=/^data:image\/(?:png|jpeg|gif|webp|x-icon|vnd\.microsoft\.icon);base64,[A-Za-z0-9+/=]+$/.test(item.icon||'')?item.icon:found.get(url)?.icon;
    found.set(url,{url,icon,host:parsed.hostname.replace(/^www\./,''),title:String(item.title||parsed.hostname).slice(0,160),read:!!read,kind:kind==='saved'?'saved':read?'read':kind});
  };
  for(const t of tools||[]){
    const r=t?.result;
    if(!r||r.error||r.denied)continue;
    if(t.name==='web_search'&&Array.isArray(r.results))for(const item of r.results.slice(0,8))add(item,false);
    if(t.name==='read_webpage'&&r.url)add(r,true);
    if(t.name==='search_atlas'&&Array.isArray(r.results))for(const item of r.results.slice(0,8))add(item,false,'atlas');
  }
  for(const item of research?.steps||[])if(item.kind==='read'&&item.status==='done'&&item.n)add(item,item.source_kind!=='search');
  if(research && research.mode!=='offline' && !Array.isArray(research.sources))for(const step of research.steps||[])if(step.kind==='search' && step.status==='done')for(const item of step.results||[])add(item,false);
  for(const item of research?.sources||[])add(item,!['saved','search'].includes(item.kind),item.kind==='saved'?'saved':item.kind==='search'?'search':'read');
  return [...found.values()].sort((a,b)=>Number(b.read)-Number(a.read)).slice(0,12);
}
export function suggestions(question,answer,sources=[]) {
  const q=String(question||'').trim(), a=String(answer||'').trim();
  if(!a||a.length<160)return [];
  if(/\x60{3}[\s\S]*?\x60{3}/.test(a))return ['Explain how the code works','Show me how to test it'];
  if(/\b(?:write|draft|rewrite|compose|polish)\b.{0,45}\b(?:email|message|letter|essay|paragraph)\b/i.test(q))return ['Make it more natural','Make it shorter'];
  if(sources.length)return ['Summarize the key findings','Compare the evidence'];
  if(/\b(?:compare|versus|vs\.?|which is better|recommend|best)\b/i.test(q))return ['Explain the trade-offs','Which would you choose for my situation?'];
  if(/\b(?:how (?:do|can|should|to)|steps|install|set up|fix|troubleshoot)\b/i.test(q))return ['Walk me through it step by step','What common mistakes should I avoid?'];
  if(/\b(?:solve|calculate|equation|math|algebra)\b/i.test(q))return ['Show the calculation','Give me a practice problem'];
  if(a.length>900)return ['Summarize the key points','Give me a practical example'];
  return [];
}

const sourceBrands={"github.com":"github","wikipedia.org":"wikipedia","stackoverflow.com":"stackoverflow","youtube.com":"youtube","reddit.com":"reddit","amd.com":"amd","nvidia.com":"nvidia","python.org":"python"};
export function sourceIcon(host) {
  const h=String(host||'').toLowerCase();
  for(const [domain,brand] of Object.entries(sourceBrands))if(h===domain||h.endsWith('.'+domain))return 'source-icons/'+brand+'.svg';
  return h==='youtu.be'&&sourceBrands['youtube.com']?'source-icons/youtube.svg':'';
}
export function uniqueSourceHosts(sources,limit=3){
  const seen=new Set(),result=[];
  for(const s of sources||[]){if(!s.host||seen.has(s.host))continue;seen.add(s.host);result.push(s);if(result.length>=limit)break;}
  return result;
}
export function sourceKind(s){return s.kind==='saved'?'Saved source (not live-verified)':s.read?'Page retrieved':s.kind==='atlas'?'Atlas reference':'Search result';}
