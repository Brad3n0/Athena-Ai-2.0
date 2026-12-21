const MAX_ENCODED = 200000;
export function validBrowserFrame(event){
  return event?.step==='browser_frame' && typeof event.image==='string' &&
    event.image.length>0 && event.image.length<=MAX_ENCODED &&
    event.image.length%4===0 && event.image.startsWith('/9j/') && /^[A-Za-z0-9+/]+={0,2}$/.test(event.image);
}
export function setBrowserPreview(root,frame){
  if(!root)return;
  const image=root.querySelector('img'), label=root.querySelector('[data-preview-label]');
  if(!image||!label)return;
  root.hidden=!frame;
  if(!frame){if(image._athenaFrame)image.removeAttribute('src');image._athenaFrame=null;label.textContent='';return;}
  // Avoid assigning the same image during subsequent token rendering.
  if(image._athenaFrame!==frame){
    image._athenaFrame=frame;
    image.src='data:image/jpeg;base64,'+frame.image;
    try{label.textContent=(frame.actor?frame.actor+' · ':'')+new URL(frame.url).hostname;}catch{label.textContent=(frame.actor?frame.actor+' · ':'')+'Public research page';}
  }
}
