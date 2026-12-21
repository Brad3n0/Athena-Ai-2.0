const MAX_ENCODED = 200000;
export function validBrowserFrame(event){
  return event?.step==='browser_frame' && typeof event.image==='string' &&
    event.image.length>0 && event.image.length<=MAX_ENCODED &&
    event.image.length%4===0 && event.image.startsWith('/9j/') && /^[A-Za-z0-9+/]+={0,2}$/.test(event.image);
}
export function validBrowserPointer(event){
  return event?.step==='browser_pointer' && Number.isFinite(event.x) && Number.isFinite(event.y) &&
    event.x>=0&&event.x<=1&&event.y>=0&&event.y<=1&&typeof event.url==='string';
}
const laneColors=['#f5c542','#70c9ff','#ad91ff','#64dfaa','#ff9c78','#f18ed7'];
function paintBrowserCursor(root){
  const viewport=root?.querySelector('[data-browser-viewport]');
  if(!viewport)return;
  const frame=root.querySelector('img')?._athenaFrame;
  const pointer=root._athenaCursor;
  const visible=!!(pointer&&frame&&pointer.url===frame.url&&!root.hidden);
  let overlay=viewport._athenaCursorLayer;
  if(!overlay&&!visible)return;
  if(!overlay){
    const doc=root.ownerDocument,ns='http://www.w3.org/2000/svg';
    overlay=doc.createElementNS(ns,'svg');
    overlay.setAttribute('viewBox','0 0 960 640');
    overlay.setAttribute('aria-hidden','true');
    overlay.setAttribute('class','browser-cursor-layer');
    overlay.setAttribute('style','filter:none!important');
    // Classic desktop pointer silhouette, with the same distinct colors.
    const path=doc.createElementNS(ns,'path');
    path.setAttribute('d','M1 1 L1 24 L7.4 18.1 L12.3 28.5 L16.7 26.3 L11.6 15.8 L20.5 15.8 Z');
    path.setAttribute('stroke','#18202c');path.setAttribute('stroke-width','1.5');
    path.setAttribute('stroke-linejoin','round');
    path.setAttribute('style','filter:drop-shadow(0 1px 1px #000)');
    const tag=doc.createElementNS(ns,'g'),text=doc.createElementNS(ns,'text');
    text.setAttribute('x','0');text.setAttribute('y','9');
    text.setAttribute('font-family','Segoe UI, Arial, sans-serif');text.setAttribute('font-size','9');
    text.setAttribute('font-weight','400');
    tag.append(text);overlay.append(path,tag);
    overlay._athenaPath=path;overlay._athenaTag=tag;overlay._athenaText=text;
    viewport.append(overlay);viewport._athenaCursorLayer=overlay;
  }
  overlay.style.visibility=visible?'visible':'hidden';
  if(visible){
    // Keep the pointer and its tag a normal on-screen size in both the
    // miniature tiles and the enlarged viewport. Do not change the hotspot.
    const fitted=Math.min(viewport.clientWidth/960,viewport.clientHeight/640);
    const scale=Number.isFinite(fitted)&&fitted>0?Math.max(.55,Math.min(3,.85/fitted)):1.25;
    const x=pointer.x*960,y=pointer.y*640;
    const labelW=40*scale,labelH=11*scale;
    const right=x+22*scale;
    const tagX=Math.max(2,Math.min(960-labelW-2,right+labelW<=960?right:x-labelW-4*scale));
    const tagY=Math.max(2,Math.min(640-labelH-2,y+5*scale));
    overlay._athenaPath.setAttribute('fill',pointer.color);
    overlay._athenaPath.setAttribute('transform','translate('+x+' '+y+') scale('+scale+')');
    overlay._athenaText.setAttribute('fill',pointer.color);
    // Presentation attributes can be overridden by the app theme. Keep this
    // tiny plain label's actual computed color and weight tied to the lane.
    overlay._athenaText.setAttribute('style','fill:'+pointer.color+'!important;color:'+pointer.color+'!important;font-weight:400!important;font-size:9px!important;stroke:none!important;filter:none!important');
    const agentLabel='Agent '+(pointer.lane+1);
    if(overlay._athenaText.textContent!==agentLabel)overlay._athenaText.textContent=agentLabel;
    overlay._athenaTag.setAttribute('transform','translate('+tagX+' '+tagY+') scale('+scale+')');
  }
}
// The overlay follows reported, successful browser input. No artificial
// cursor motion and no cursor displayed over a different navigation.
export function setBrowserCursor(root,pointer,lane=0){
  if(!root)return;
  if(root._athenaCursorSource===pointer&&root._athenaCursorLane===lane)return;
  root._athenaCursorSource=pointer;root._athenaCursorLane=lane;
  root._athenaCursor=pointer?{...pointer,lane,color:laneColors[lane%laneColors.length]}:null;
  paintBrowserCursor(root);
}
function showFrame(root,image,label,frame,src){
  image._athenaFrame=frame;
  image.src=src;
  try{label.textContent=(frame.actor?frame.actor+' · ':'')+new URL(frame.url).hostname;}catch{label.textContent=(frame.actor?frame.actor+' · ':'')+'Public research page';}
  paintBrowserCursor(root);
}
export function setBrowserPreview(root,frame){
  if(!root)return;
  const image=root.querySelector('img'), label=root.querySelector('[data-preview-label]');
  if(!image||!label)return;
  root.hidden=!frame;
  if(!frame){
    // Invalidate pending decodes, so a late frame cannot reappear after stop.
    image._athenaPreviewState=null;
    if(image._athenaFrame)image.removeAttribute('src');
    image._athenaFrame=null;
    label.textContent='';
    setBrowserCursor(root,null);
    return;
  }
  const src='data:image/jpeg;base64,'+frame.image;
  // Keep the previous genuine frame visible while the next JPEG decodes.
  // Only one decode may be in flight; retain the newest queued frame, not a backlog.
  if(typeof Image==='undefined'||typeof Image.prototype.decode!=='function'){
    if(image._athenaFrame!==frame)showFrame(root,image,label,frame,src);
    return;
  }
  const state=image._athenaPreviewState|| (image._athenaPreviewState={next:null,decoding:null,requested:null});
  if(state.requested===frame)return;
  state.requested=frame;
  // Selecting a role that is already displayed also supersedes an in-flight
  // decode for another role; never let that old selection flash back.
  state.next=image._athenaFrame===frame||state.decoding===frame?null:frame;
  const decodeNext=()=>{
    if(image._athenaPreviewState!==state||root.hidden||state.decoding||!state.next)return;
    const next=state.next;
    state.next=null;
    state.decoding=next;
    const preload=new Image(), nextSrc='data:image/jpeg;base64,'+next.image;
    preload.src=nextSrc;
    preload.decode().then(()=>{
      const desired=state.requested;
      const samePage=desired&&desired.url===next.url&&desired.actor===next.actor&&desired.agentId===next.agentId;
      if(image._athenaPreviewState===state&&!root.hidden&&
          (desired===next||(samePage&&desired!==image._athenaFrame))){
        showFrame(root,image,label,next,nextSrc);
      }
    }).catch(()=>{}).finally(()=>{
      state.decoding=null;
      decodeNext();
    });
  };
  decodeNext();
}

// Independent agent viewports; these are actual browser frames, never simulated
// mouse paths. Keep tile DOM stable while frames and observed stages change.
export function setAgentBrowserGrid(root,team,frames,show,pointers,onSelect){
  if(!root)return;
  root.hidden=!show;
  root._athenaSelectAgent=show&&typeof onSelect==='function'?onSelect:null;
  if(!show){
    for(const tile of root._athenaTiles?.values()||[])setBrowserPreview(tile.figure,null);
    if(root._athenaTiles)root.replaceChildren();
    root._athenaTiles=null;
    return;
  }
  const workers=team.workers||[];
  const tiles=root._athenaTiles|| (root._athenaTiles=new Map());
  const owner=root.ownerDocument;
  const wanted=new Set(workers.map(w=>String(w.id)));
  for(const [id,tile] of tiles)if(!wanted.has(id)){
    setBrowserPreview(tile.figure,null);tile.element.remove();tiles.delete(id);
  }
  for(const [i,w] of workers.entries()){
    const id=String(w.id);
    let tile=tiles.get(id);
    if(!tile){
      const element=owner.createElement('section'),header=owner.createElement('header');
      const name=owner.createElement('strong'),status=owner.createElement('small');
      const figure=owner.createElement('figure'),label=owner.createElement('figcaption'),image=owner.createElement('img');
      const viewport=owner.createElement('div');viewport.className='browser-viewport';viewport.dataset.browserViewport='';
      const placeholder=owner.createElement('div');
      element.className='agent-live-tile';element.dataset.lane=String(i%6);
      element.dataset.agentBrowserId=id;
      element.onclick=()=>root._athenaSelectAgent?.(id);
      element.onkeydown=e=>{
        if(root._athenaSelectAgent&&(e.key==='Enter'||e.key===' ')){e.preventDefault();root._athenaSelectAgent(id);}
      };
      header.append(name,status);label.dataset.previewLabel='';image.alt='Live browser viewport for '+w.name;
      viewport.append(image);figure.append(label,viewport);placeholder.className='agent-live-placeholder';
      element.append(header,figure,placeholder);
      root.append(element);
      tile={element,name,status,figure,placeholder};tiles.set(id,tile);
    }
    tile.name.textContent='Agent '+(i+1)+' · '+(w.browserStrategy||w.name);
    const clickable=!!root._athenaSelectAgent;
    tile.element.tabIndex=clickable?0:-1;
    tile.element.dataset.expandable=String(clickable);
    if(clickable){
      tile.element.setAttribute('role','button');
      tile.element.setAttribute('aria-label','Enlarge Agent '+(i+1)+' · '+w.name+' browser');
      tile.element.title='Click to enlarge this browser';
    }else{
      tile.element.removeAttribute('role');
      tile.element.removeAttribute('aria-label');
      tile.element.title='';
    }
    const statuses={queued:'Queued',running:'Browsing',complete:'Returned',failed:'Failed',blocked:'Protected',stopped:'Stopped',skipped:'Not run'};
    tile.status.textContent=statuses[w.status]||'Queued';
    tile.element.dataset.agentStatus=w.status||'queued';
    tile.element.style.order=String(workers.length>4&&w.status!=='running'?workers.length+i:i);
    const frame=frames?.get(id)||null;
    setBrowserPreview(tile.figure,frame);
    setBrowserCursor(tile.figure,pointers?.get(id),i);
    tile.placeholder.hidden=!!frame;
    tile.placeholder.textContent=w.status==='running'?'Opening browser…':w.status==='queued'?'Waiting for a browser slot':w.note||'No browser frame';
  }
}
