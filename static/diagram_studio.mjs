// Editable local SVG diagrams; plain user labels never become executable markup.
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
export function buildDiagram(title,labels,layout='vertical'){
  const nodes=labels.map(s=>String(s).trim()).filter(Boolean);
  if(nodes.length<2||nodes.length>12||nodes.some(s=>s.length>90))throw Error('Enter 2–12 steps, each at most 90 characters.');
  const horizontal=layout==='horizontal', w=horizontal?Math.max(640, nodes.length*230+36):640,
    h=horizontal?230:110+nodes.length*104;
  const parts=['<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 '+w+' '+h+'" role="img">','<title>'+esc(title)+'</title>',
    '<rect width="100%" height="100%" rx="18" fill="#101827"/>',
    '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#b6a2ed"/></marker></defs>',
    '<text x="28" y="39" font-family="Arial,sans-serif" font-size="22" fill="#f1e7ff">'+esc(String(title).slice(0,70))+'</text>'];
  nodes.forEach((label,i)=>{
    const x=horizontal?24+i*230:130,y=horizontal?82:70+i*104,bw=horizontal?190:380,bh=76;
    const words=label.split(/\s+/).flatMap(s=>s.match(/.{1,20}/g)||[]);
    const lines=[];let line='';
    const max=horizontal?19:38;
    for(const word of words){if(line && line.length+word.length+1>max){lines.push(line);line='';}line+=(line?' ':'')+word;}
    if(line)lines.push(line);
    const size=Math.max(9,Math.min(15,Math.floor(62/Math.max(1,lines.length))-2));
    parts.push('<rect x="'+x+'" y="'+y+'" width="'+bw+'" height="'+bh+'" rx="12" fill="#24223c" stroke="#d6ad59" stroke-width="1.5"/>');
    lines.forEach((t,j)=>parts.push('<text x="'+(x+bw/2)+'" y="'+(y+bh/2+(j-(lines.length-1)/2)*(size+2)+size*.32)+'" text-anchor="middle" font-family="Arial,sans-serif" font-size="'+size+'" fill="#f7f2ff">'+esc(t)+'</text>'));
    if(i<nodes.length-1)parts.push(horizontal?'<path d="M '+(x+bw+4)+' '+(y+bh/2)+' h 31" fill="none" stroke="#b6a2ed" stroke-width="2" marker-end="url(#arrow)"/>':'<path d="M '+(x+bw/2)+' '+(y+bh+3)+' v 21" fill="none" stroke="#b6a2ed" stroke-width="2" marker-end="url(#arrow)"/>');
  });
  return parts.join('')+'</svg>';
}
export function installDiagramStudio(){
  const $=id=>document.getElementById(id),form=$('diagramForm');
  if(!form)return;
  let url=null;
  const render=()=>{
    try{
      const svg=buildDiagram($('diagramTitle').value,$('diagramNodes').value.split('\n'),$('diagramLayout').value);
      if(url)URL.revokeObjectURL(url);
      url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));
      $('diagramPreview').src=url;$('diagramPreview').hidden=false;
      $('diagramDownload').href=url;$('diagramDownload').hidden=false;$('diagramStatus').textContent='Preview ready. Edit the steps and regenerate anytime.';
    }catch(e){$('diagramStatus').textContent=e.message;}
  };
  form.onsubmit=e=>{e.preventDefault();render();};
}
