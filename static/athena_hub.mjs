// Local, searchable feature launcher. No model calls, polling or new permissions.
// The route IDs are an explicit allowlist; titles and icons are static app data.
const icon = (path) => '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+path+'</svg>';
export const HUB_ITEMS = Object.freeze([
  {id:'projects', title:'Projects', desc:'Organize chats and project files', tags:'workspace folders', tone:'blue', glyph:icon('<path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3z"/>')},
  {id:'studio', title:'Studio & files', desc:'Word, PowerPoint, Excel and PDF', tags:'documents export create', tone:'gold',glyph:icon('<path d="M6 3h9l5 5v13H6zM14 3v6h6M9 13h8M9 17h8"/>')},
  {id:'agents', title:'Agent team', desc:'Delegate work to specialists', tags:'multi agents monitor', tone:'gold',glyph:icon('<rect x="9" y="2" width="6" height="6" rx="1.5"/><path d="M12 8v4M5 12h14M5 12v4m14-4v4"/><rect x="2" y="16" width="6" height="6" rx="1.5"/><rect x="16" y="16" width="6" height="6" rx="1.5"/>')},
  {id:'research', title:'Research', desc:'Investigate questions and sources', tags:'web online search browser', tone:'blue',glyph:icon('<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5M8 10.5h5m-2.5-2.5v5"/>')},
  {id:'echo', title:'Echo', desc:'Your ongoing assistant', tags:'inbox agenda recurring background', tone:'violet',glyph:icon('<circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="10" ry="6" transform="rotate(-30 12 12)"/>')},
  {id:'reminders', title:'Reminders', desc:'Schedule a task or reminder', tags:'calendar scheduled automation', tone:'blue',glyph:icon('<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4M17 3v4M3 10h18m-12 5 2 2 4-4"/>')},
  {id:'canvas', title:'Writing canvas', desc:'Draft and edit alongside chat', tags:'write mortalize oracle', tone:'violet',glyph:icon('<path d="M3 20h18M5 16l1-4L16 2l4 4-10 10zM14 4l4 4"/>')},
  {id:'code', title:'Code', desc:'Build, explain and debug code', tags:'developer programming', tone:'blue',glyph:icon('<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-3-14-2 16"/>')},
  {id:'study', title:'Study Center', desc:'Flashcards, quizzes and guides', tags:'learn study homework decks', tone:'gold',glyph:icon('<path d="M4 5a3 3 0 0 1 3-3h13v16H7a3 3 0 1 0 0 6h13M4 5v16M8 7h8M8 11h5"/>')},
  {id:'pdf', title:'PDF viewer', desc:'Read a PDF beside Athena', tags:'documents reading file', tone:'blue',glyph:icon('<path d="M6 3h9l5 5v13H6zM14 3v6h6M9 14h8M9 17h5"/>')},
  {id:'saved', title:'Saved replies', desc:'Return to bookmarked answers', tags:'favorites history', tone:'gold',glyph:icon('<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.4 20.2l1-6.2L3 9.6l6.2-.9z"/>')},
  {id:'brain', title:"Athena's Brain", desc:'Inspect memory and intelligence', tags:'models brain memory', tone:'violet',glyph:icon('<circle cx="12" cy="12" r="2.5"/><circle cx="12" cy="12" r="8" stroke-dasharray="3 3"/><path d="M12 4v5.5M12 14.5V20M4 12h5.5M14.5 12H20"/>')},
  {id:'performance', title:'Performance', desc:'Manage GameGuard and resources', tags:'gaming system cpu gpu mode', tone:'gold',glyph:icon('<path d="m12 3 8 3v7c0 4-4 7-8 9-4-2-8-5-8-9V6zM8 12l3 3 5-6"/>')},
  {id:'settings', title:'Settings', desc:'Customize Athena and permissions', tags:'theme voice customization', tone:'blue',glyph:icon('<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="9" cy="6" r="2" fill="var(--bg-elev)"/><circle cx="15" cy="12" r="2" fill="var(--bg-elev)"/><circle cx="10" cy="18" r="2" fill="var(--bg-elev)"/>')},
  {id:'guide', title:'Guide', desc:'Explore features and examples', tags:'help instructions', tone:'violet',glyph:icon('<circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.8 1.7c-1.3.9-2.2 1.3-2.2 3M12 17h.01"/>')},
]);
export const MAX_HUB_PINS = 4;
const lookup = new Map(HUB_ITEMS.map(item=>[item.id,item]));
const pinGlyph=icon('<path d="m8 3 8 0-1 6 3 3v2H6v-2l3-3zM12 14v7"/>');
const escape = str => String(str).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function normalizeHubPins(value) {
  if(!Array.isArray(value))return [];
  return [...new Set(value.filter(id=>lookup.has(id)))].slice(0,MAX_HUB_PINS);
}
export function filterHubItems(query) {
  const words=String(query??'').trim().toLowerCase().split(/\s+/).filter(Boolean);
  return HUB_ITEMS.filter(item=>words.every(word=>(item.title+' '+item.desc+' '+item.tags).toLowerCase().includes(word)));
}
export function toggleHubPin(pins,id) {
  const current=normalizeHubPins(pins);
  if(!lookup.has(id))return {pins:current,changed:false};
  if(current.includes(id))return {pins:current.filter(x=>x!==id),changed:true};
  if(current.length>=MAX_HUB_PINS)return {pins:current,changed:false,full:true};
  return {pins:[...current,id],changed:true};
}
export function installAthenaHub({openFeature, notify=()=>{}}) {
  const byId=id=>document.getElementById(id);
  const dialog=byId('athenaHub'), launcher=byId('openAthenaHub'), search=byId('athenaHubSearch'), grid=byId('athenaHubGrid'), toolbar=byId('athenaHubPins'), status=byId('athenaHubPinStatus');
  if(!dialog||!launcher||!search||!grid||!toolbar||!status)return;
  let pins=[];
  try { pins=normalizeHubPins(JSON.parse(localStorage.getItem('athena-hub-pins')||'[]')); } catch{}
  const renderPins=()=>{
    toolbar.hidden=pins.length===0;
    toolbar.innerHTML=pins.map(id=>{
      const item=lookup.get(id);
      return '<button type="button" class="hub-quick" data-hub-route="'+id+'" title="'+escape(item.title)+'" aria-label="Open '+escape(item.title)+'">'+item.glyph+'</button>';
    }).join('');
  };
  const renderGrid=()=>{
    const items=filterHubItems(search.value);
    grid.innerHTML=items.length?items.map(item=>{
      const pinned=pins.includes(item.id);
      return '<article class="hub-tile" data-hub-tone="'+item.tone+'"><button type="button" class="hub-launch" data-hub-route="'+item.id+'"><span class="hub-glyph">'+item.glyph+'</span><span class="hub-copy"><strong>'+escape(item.title)+'</strong><small>'+escape(item.desc)+'</small></span></button><button type="button" class="hub-pin" data-hub-pin="'+item.id+'" aria-pressed="'+pinned+'" title="'+(pinned?'Unpin':'Pin to toolbar')+'" aria-label="'+(pinned?'Unpin ':'Pin ')+escape(item.title)+'">'+pinGlyph+'</button></article>';
    }).join(''):'<p class="hub-empty">No matching features. Try another search.</p>';
    status.textContent=pins.length+' of '+MAX_HUB_PINS+' toolbar shortcuts pinned';
  };
  const route=id=>{
    if(!lookup.has(id))return;
    if(dialog.open)dialog.close();
    openFeature(id);
  };
  launcher.addEventListener('click',()=>{
    if(dialog.open)return;
    search.value='';renderGrid();dialog.showModal();search.focus();
  });
  byId('closeAthenaHub').addEventListener('click',()=>dialog.close());
  search.addEventListener('input',renderGrid);
  grid.addEventListener('click',event=>{
    const pin=event.target.closest('[data-hub-pin]');
    if(pin){
      const id=pin.dataset.hubPin, next=toggleHubPin(pins,id);
      if(next.full){status.textContent='Toolbar is full. Unpin a shortcut first.';return;}
      if(!next.changed)return;
      pins=next.pins;
      try{localStorage.setItem('athena-hub-pins',JSON.stringify(pins));}catch{notify('Shortcuts updated for this session only.');}
      renderPins();renderGrid();
      grid.querySelector('[data-hub-pin="'+id+'"]')?.focus({preventScroll:true});return;
    }
    const button=event.target.closest('[data-hub-route]');
    if(button)route(button.dataset.hubRoute);
  });
  toolbar.addEventListener('click',event=>{
    const button=event.target.closest('[data-hub-route]');
    if(button)route(button.dataset.hubRoute);
  });
  renderPins();renderGrid();
}
