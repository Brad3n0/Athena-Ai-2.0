// Reveal received text on a clock, not on the model's variable-size token chunks.
// Only the presentation is sliced; history, copying, and speech keep the original.
export function nextReveal(text, shown, immediate=false, elapsed=32) {
  const target=text.length;
  if(immediate||shown>target||shown===target)return target;
  const remaining=target-shown;
  // 55–100 characters/sec normally; adapt to large bursts without a final jump.
  const rate=Math.max(45,Math.min(360,remaining/0.32));
  const base=Math.min(12,Math.max(1,Math.floor(rate*Math.min(80,Math.max(0,elapsed))/1000)));
  // Large buffered answers catch up quickly instead of trapping the user in
  // a long animation after the model has already finished.
  const step=remaining>320?Math.max(base,Math.min(768,Math.ceil((remaining-320)/12))):base;
  let end=Math.min(target,shown+step);
  // Never display half of a UTF-16 surrogate pair.
  if(end<target&&/[\uD800-\uDBFF]/.test(text[end-1]))end++;
  return end;
}

// NDJSON can split a line or a multibyte character at any network boundary.
// Flush the decoder and the final line even when the server omits its newline.
export async function* readChatEvents(body) {
  if(!body)throw Error('The chat response has no stream.');
  const reader=body.getReader(), decoder=new TextDecoder();
  let buffer='', ended=false;
  try {
    for(;;){
      const {value,done}=await reader.read();
      buffer+=done?decoder.decode():decoder.decode(value,{stream:true});
      let nl;
      while((nl=buffer.indexOf('\n'))>=0){
        const line=buffer.slice(0,nl).trim();
        buffer=buffer.slice(nl+1);
        if(line)yield JSON.parse(line);
      }
      if(done){
        if(buffer.trim())yield JSON.parse(buffer);
        ended=true;
        break;
      }
    }
  } finally {
    if(!ended)try{await reader.cancel();}catch{}
    reader.releaseLock?.();
  }
}


// A burst of independent updates shares a single paint, without dropping
// observations stored by callers. Cancellation prevents late detached UI writes.
export function coalesceUpdates(paint, delay, schedule=setTimeout, cancel=clearTimeout) {
  let pending=null;
  return {
    schedule(){
      if(pending!==null)return;
      pending=schedule(()=>{pending=null;paint();},delay());
    },
    cancel(){
      if(pending!==null)cancel(pending);
      pending=null;
    }
  };
}
