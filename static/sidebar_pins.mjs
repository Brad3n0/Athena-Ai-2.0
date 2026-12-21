// Keep the original action buttons and handlers. Only their placement changes.
export const DEFAULT_PINS=['openAgentTeam','openV2','openSaved','openGuide','openSettings'];
export const SHORTCUTS=[
 ['openAgentTeam','Agent team'],['openV2',"Athena's Echo"],['openSaved','Saved'],
 ['openGuide','Help & guide'],['openSettings','Settings'],['openBrain',"Athena's Brain"],
 ['openDecks','Study & decks'],['sideStudyCenter','Study Center'],['sideDiagram','Diagram Studio'],
 ['sideSpace','Space'],['canvasBtn','Write'],['pdfBtn','PDF'],['sideCodeFolder','Open code folder']
];
export function normalizePins(value){
  if(!Array.isArray(value))return [...DEFAULT_PINS];
  const valid=new Set(SHORTCUTS.map(([id])=>id));
  return [...new Set(value.filter(id=>valid.has(id)))];
}
export function installSidebarPins({onSelect=()=>{}}={}){
  const get=id=>document.getElementById(id);
  const pinRoot=get('sidebarPinned'), more=get('unifiedWorkspace'), moreItems=get('sidebarMoreItems');
  const toggle=get('unifiedWorkspaceToggle'), dlg=get('sidebarCustomizeDlg'), opts=get('sidebarPinOptions');
  const key='athena-sidebar-pins';
  let pins;
  try{pins=normalizePins(JSON.parse(localStorage.getItem(key)));}catch{pins=[...DEFAULT_PINS];}
  const buttons=SHORTCUTS.map(([id,label])=>({id,label,button:get(id)})).filter(x=>x.button);
  const render=()=>{
    const selected=new Set(pins);
    for(const {id,button} of buttons)(selected.has(id)?pinRoot:moreItems).append(button);
  };
  render();
  function reposition(){
    if(!more.matches(':popover-open'))return;
    const r=toggle.getBoundingClientRect(), w=more.offsetWidth, h=more.offsetHeight;
    const right=r.right+8, left=right+w<=innerWidth-8?right:Math.max(8,Math.min(r.left,innerWidth-w-8));
    const top=Math.max(8,Math.min(r.top,innerHeight-h-8));
    more.style.left=left+'px';more.style.top=top+'px';
  }
  toggle.addEventListener('click',()=>{
    if(more.matches(':popover-open'))more.hidePopover();
    else{more.showPopover();reposition();}
  });
  more.addEventListener('toggle',e=>{
    toggle.setAttribute('aria-expanded',String(e.newState==='open'));
    if(e.newState==='open')reposition();
  });
  window.addEventListener('resize',reposition);
  get('sidebar')?.addEventListener('scroll',()=>{if(more.matches(':popover-open'))more.hidePopover();},{passive:true});
  for(const {button} of buttons)button.addEventListener('click',()=>{
    if(more.matches(':popover-open'))more.hidePopover();
    onSelect();
  });
  const showOptions=value=>{
    const selected=new Set(value);
    opts.replaceChildren();
    for(const {id,label} of buttons){
      const row=document.createElement('label'), name=document.createElement('span'), input=document.createElement('input');
      input.type='checkbox';input.value=id;input.checked=selected.has(id);name.textContent=label;
      row.append(name,input);opts.append(row);
    }
  };
  get('sidebarCustomize').onclick=()=>{
    if(more.matches(':popover-open'))more.hidePopover();
    showOptions(pins);dlg.returnValue='cancel';dlg.showModal();
  };
  get('sidebarResetPins').onclick=()=>showOptions(DEFAULT_PINS);
  dlg.addEventListener('close',()=>{
    if(dlg.returnValue!=='save')return;
    pins=normalizePins([...opts.querySelectorAll('input:checked')].map(el=>el.value));
    try{localStorage.setItem(key,JSON.stringify(pins));}catch{}
    render();
  });
}
