const MAX_ENCODED = 200000;
export function validBrowserFrame(event){
  return event?.step==='browser_frame' && typeof event.image==='string' &&
    event.image.length>0 && event.image.length<=MAX_ENCODED &&
    event.image.length%4===0 && event.image.startsWith('/9j/') && /^[A-Za-z0-9+/]+={0,2}$/.test(event.image);
}
function showFrame(image,label,frame,src){
  image._athenaFrame=frame;
  image.src=src;
  try{label.textContent=(frame.actor?frame.actor+' · ':'')+new URL(frame.url).hostname;}catch{label.textContent=(frame.actor?frame.actor+' · ':'')+'Public research page';}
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
    return;
  }
  const src='data:image/jpeg;base64,'+frame.image;
  // Keep the previous genuine frame visible while the next JPEG decodes.
  // Only one decode may be in flight; retain the newest queued frame, not a backlog.
  if(typeof Image==='undefined'||typeof Image.prototype.decode!=='function'){
    if(image._athenaFrame!==frame)showFrame(image,label,frame,src);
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
        showFrame(image,label,next,nextSrc);
      }
    }).catch(()=>{}).finally(()=>{
      state.decoding=null;
      decodeNext();
    });
  };
  decodeNext();
}
