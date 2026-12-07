// Local Assistant presentation helpers; no extra inference.
export function assistantPresentation(mode, persona, message) {
  if(message?.voice)return false;
  if(message?.presentation)return message.presentation==='assistant';
  return mode==='assistant' && (persona||'assistant')==='assistant';
}
export function sourcesFromTools(tools) {
  const found=new Map();
  const add=(item,read)=>{
    let parsed;
    try {parsed=new URL(item?.url);} catch{return;}
    if(!['http:','https:'].includes(parsed.protocol)||parsed.username||parsed.password)return;
    parsed.hash='';
    const url=parsed.href;
    if(found.get(url)?.read&&!read)return;
    found.set(url,{url,host:parsed.hostname.replace(/^www\./,''),title:String(item.title||parsed.hostname).slice(0,160),read:!!read});
  };
  for(const t of tools||[]){
    const r=t?.result;
    if(!r||r.error||r.denied)continue;
    if(t.name==='web_search'&&Array.isArray(r.results))for(const item of r.results.slice(0,8))add(item,false);
    if(t.name==='read_webpage'&&r.url)add(r,true);
  }
  return [...found.values()].sort((a,b)=>Number(b.read)-Number(a.read)).slice(0,6);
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
