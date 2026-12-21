// Local, searchable feature catalog. Destinations are fixed application controls.
const feature = (title, description, where, kind, target, example = '', note = '', format = '') =>
  ({title, description, where, kind, target, example, note, format});

export const groups = [
  {name:'Chat & intelligence', items:[
    feature('Assistant chat','Type any question or follow-up normally; no wake phrase is needed. Analyze attachments, compare answers, edit or branch conversations.','Assistant','mode','assistant','Explain how a GPU works in simple terms.'),
    feature('Reasoning modes','Auto chooses for you. Reflex is fast, Cognition is for everyday answers, and Ascendant is for harder tasks.','Chat bar → Auto','settings','answers','','You can also choose a mode under Settings → Personality.'),
    feature('Models & speed','Choose the built-in brain or Ollama and manage model speed.','Settings → Brain & speed','settings','models'),
    feature('Personality & answer style','Change Athena’s personality, custom instructions, response length and presentation.','Settings → Personality','settings','answers'),
    feature('Agent team','Watch 2–20 specialists perform scoped project checks, calculations and explicit public searches. Open workspace to inspect actual actions; Athena handles edits.','Sidebar → Agent team','button','openAgentTeam','/agents 4 build and review a simple app','One local inference slot, not 20 models running simultaneously. GameGuard pauses protected work; public search requires an explicit topic.'),
    feature('Memory & learning','Review memories, lessons, mood history and automatic learning preferences.','Settings → About you','settings','about','Remember that I prefer short answers.'),
    feature('Athena’s Brain','Explore the existing brain visualization and its activity.','Sidebar → More → Athena’s Brain','button','openBrain'),
    feature('Recall past conversations','Retrieve actual saved chat excerpts without waking the model or contacting the internet.','Chat → /recall','mode','assistant','/recall GPU upgrade','Memory must be enabled. Project chats search their own project.'),
    feature('Search conversations','Find previous messages, projects and chat titles.','Sidebar → Search','focus','searchChats'),
    feature('Saved replies','Star useful responses and revisit them.','Sidebar → Saved','drawer','openSaved'),
    feature('Projects','Organize chats and shared project context.','Sidebar → Projects','focus','projectList','Help me plan a cybersecurity project.'),
  ]},
  {name:'Studio & productivity',items:[
    feature('Word documents','Create editable .docx files from content or ask Athena to draft one in chat.','Studio → Word','studio','v2TabStudio','Create a Word document explaining computer security with headings.','Chat generation needs enabled tools and a tool-capable model. Files appear in Echo history.','docx'),
    feature('PowerPoint presentations','Create editable .pptx slides, process and comparison layouts, and optional fade/push slide transitions; request a theme through chat.','Studio → PowerPoint','studio','v2TabStudio','Create a 6-slide PowerPoint about GPUs with a navy-and-gold theme.','Studio automatically adds a title slide.','pptx'),
    feature('Excel spreadsheets','Export tables as .xlsx using CSV or tab-separated content.','Studio → Excel','studio','v2TabStudio','Create an Excel spreadsheet for my monthly expenses.','Input text is not executed as formulas.','xlsx'),
    feature('PDF documents','Generate downloadable PDF reports or notes.','Studio → PDF','studio','v2TabStudio','Create a PDF study guide about photosynthesis.','','pdf'),
    feature('Writing canvas','Write, revise, proofread, and use the Mortalize and Oracle writing tools.','More → Write','canvas','canvasBtn','Help me revise my essay.'),
    feature('Mortalize · Humanizer','Edit natural writing in the existing Canvas without changing the meaning.','More → Write','canvas','canvasBtn','/humanizer Make this paragraph clearer.'),
    feature('Diagram Studio','Build, edit and export a local SVG flowchart. For other diagrams use /diagram in chat.','Studio → Diagram Studio','v2','v2TabStudio','/diagram Create a network architecture diagram.'),
    feature('Reviewed workflows','Run planner, builder, reviewer and final editor passes sequentially.','Echo → Reviewed workflows','v2','v2TabEcho','','Uses one installed local model and GameGuard; does not execute code.'),
    feature('PDF viewer','Read PDFs alongside the chat.','More → PDF','pdf','pdfBtn'),
    feature('Athena Space','Search verified Studio documents, open existing chat projects and create documents from four editable templates.','More → Space','v2','v2TabSpace','','Files stay on this PC; Space shows documents in Studio job history.'),
    feature('Echoes & scheduled tasks','Queue drafts, reminders, recurring public research and lightweight system reports. Review history and downloads.','Athena’s Echo → Activity','v2','v2TabEcho','','Jobs wait for resource protection; pausing stops new jobs, not running work.'),
    feature('Reminders & timers','Set alerts, timers, tasks and focus sessions by asking Athena.','Assistant chat','mode','assistant','Remind me tomorrow at 9 AM to check my assignments.'),
    feature('Daily briefing & weather','Set your home city, units and morning briefing time.','Settings → Abilities','settings','abilities','/brief','Weather needs internet access.'),
  ]},
  {name:'Voice & desktop',items:[
    feature('Voice conversation','Speak with Athena, use dictation and interrupt speech.','Settings → Voice','settings','voice','/voice','Voice features may require local speech packages or microphone permission.'),
    feature('Hey Athena & hotkeys','Say “Hey Athena” to summon the original animated sphere in a compact, top-center Windows popup. Speak naturally after it opens; typed chat never needs a wake phrase.','Settings → Voice','settings','voice','','Launch start-desktop.bat or Athena.exe. Enable Hey Athena and the gaming/Discord wake option in Voice settings, then select your Windows microphone. Closing the chat leaves Athena in the tray; quitting the tray stops listening. Start with Windows is optional.'),
    feature('Voice sphere troubleshooting','Test the desktop voice popup independently of speech recognition.','Settings → Voice','settings','voice','','Look for Build: Voice Sphere 8. Use Test desktop voice popup; if it opens but the wake phrase fails, check the selected Windows microphone and listener status. If neither works, quit Athena from the tray, run update.bat and open start-desktop.bat.'),
    feature('Screen vision','Ask Athena to explain what is on screen or interpret a screenshot.','Settings → Abilities','settings','abilities','/screen What does this error mean?','Requires screen permission and a compatible vision model.'),
    feature('Computer commands','Open apps, change volume, manage windows, media keys and clipboard.','Settings → Abilities','settings','abilities','Open Spotify.','Desktop control is mainly Windows-based; sensitive actions may need approval.'),
    feature('Routines & automation','Create a sequence of supported actions triggered by a phrase.','Settings → Routines & alerts','settings','jarvis','Create a study routine that opens my browser and starts a 25-minute timer.'),
    feature('Contacts & messaging','Manage contacts and ask Athena to prepare or send messages through supported apps.','Settings → Routines & alerts','settings','jarvis','Draft a message to my friend saying I am running late.','Keep confirmations enabled for actions that send or change things.'),
    feature('Phone access','Connect a phone to your running desktop Athena instance using supported network access.','Settings → Privacy & system','settings','system','','Requires a configured PIN and network setup.'),
    feature('Desktop app & shortcuts','Configure launch at startup, tray behavior and hotkeys.','Settings → Privacy & system','settings','system'),
    feature('Keyboard shortcuts','See built-in keyboard shortcuts.','Keyboard shortcuts','dialog','shortcutsDlg'),
  ]},
  {name:'System health & security',items:[
    feature('GameGuard & Adaptive','Protect gaming and Discord sessions from demanding background jobs; adjust performance policy.','Athena’s Echo → GameGuard','v2','v2TabPerformance','Athena, what is your system status?','Switch Auto, Gaming, Productivity or Idle from the left sidebar. Discord-only protection is optional and detects the running app, not call state.'),
    feature('StorageGuard','Check disk space, storage reserve and built-in model storage limits.','Athena’s Echo → Storage','v2','v2TabStorage'),
    feature('PC health & alerts','Check CPU, RAM, GPU, disk usage and download notifications.','Settings → Routines & alerts','settings','jarvis','How is my PC doing?','Some hardware sensors are unavailable depending on the operating system and GPU.'),
    feature('Permissions & offline mode','Control screen, file, web, PC and code access, confirmations and offline mode.','Settings → Abilities','settings','abilities'),
    feature('Privacy, PIN & backups','Manage the PIN, auto-lock and local backup or restore controls.','Settings → Privacy & system','settings','system'),
    feature('Updates & health check','Check for updates, diagnose setup problems and manage the desktop installation.','Settings → Privacy & system','settings','system'),
  ]},
  {name:'Research, files & integrations',items:[
    feature('Deep research','Research live websites or use saved notes, indexed documents and local model knowledge.','Assistant → Research','research','researchBtn','/research Compare the benefits of AMD and NVIDIA GPUs.','Select Online or Offline in Settings → Capabilities → Research mode. Online falls back automatically if no live sources are available; offline evidence may be outdated.'),
    feature('Web search & sports','Look up current information, weather, scores, teams and statistics.','Settings → Abilities','settings','abilities','/search Latest PC hardware news','Requires internet access.'),
    feature('File search & organization','Find, read and organize files in permitted folders.','Settings → Abilities','settings','abilities','/find my resume','Use /organize-preview for proposed moves without modifying files. Review file changes before approving them.'),
    feature('Document backups','Copy selected documents into a dated ZIP in Documents/Athena_Backups; originals remain unchanged.','Chat → /backup-docs','mode','assistant','/backup-docs Documents/School','On demand; no automatic scanning or scheduled document backups.'),
    feature('Knowledge folders','Index local documents and search their contents.','Settings → Abilities','settings','abilities','/docs Summarize my class notes.','Index the relevant folders first.'),
    feature('Image generation & editing','Create or edit pictures using compatible configured image backends.','Settings → Abilities','settings','abilities','/image A gold owl on a navy background','Requires a supported local image backend.'),
    feature('Smart home','Connect to Home Assistant and control configured devices.','Settings → Abilities','settings','abilities','','Requires Home Assistant configuration and authorization.'),
    feature('GitHub integration','Connect an account and publish supported projects with approval.','Settings → Abilities','settings','abilities'),
  ]},
  {name:'Code & study',items:[
    feature('Code mode','Create and debug code, preview websites and work with project files.','Code mode','mode','code','Build a simple HTML calculator.'),
    feature('Verified calculator','Evaluate arithmetic and supported math functions without loading an AI model.','Chat → /calc','mode','study','/calc sqrt(16) + 2^3'),
    feature('Game builder and dashboards','Generate interactive self-contained HTML previews with controls, score and restart for games.','Code → chat','mode','code','/game avoid falling rocks'),
    feature('Translation','Translate supplied text using your existing local model.','Chat → /translate','mode','assistant','/translate to French: Good morning'),
    feature('Superpowers · Engineering','Use /superpowers for a separate planning pass and a review of actual test output in Code; the main workspace agent implements changes through existing approvals.','Code mode','mode','code','/superpowers Debug this project and verify the fix.'),
    feature('UI design workflow','Design original, accessible, responsive interfaces while keeping existing style and controls.','Code mode → /ui-design','mode','code','/ui-design Improve my existing dashboard without changing its layout.'),
    feature('Official API documentation','Research version-specific APIs using the existing online or offline research pipeline.','Chat → /api-docs','mode','assistant','/api-docs FastAPI StreamingResponse','Only public topics; offline sources may be outdated.'),
    feature('Open code project','Choose a real project folder, review changes and use code tools.','More → Open code folder','button','folderBtn','','Only open folders you intend to let Athena inspect.'),
    feature('Study mode','Open Study Center for generated interactive flashcards, Learn, matching, practice tests and saved study guides.','Study mode','mode','study','Quiz me on cellular respiration.'),
    feature('Learning paths','Save a course outline, launch each lesson with Athena, and track completion locally.','Study → Learning paths','drawer','openDecks','/teach Teach me Python from scratch.'),
    feature('Flashcard decks','Open saved decks and review due flashcards.','More → Study & decks','drawer','openDecks','/review'),
  ]},
  {name:'Appearance',items:[
    feature('Themes, layout & backgrounds','Change themes, accent colors, visual effects, unified or classic layout and text size.','Settings → Appearance','settings','appearance'),
    feature('Accessibility & motion','Reduce animations, change text size, compact mode and sound effects.','Settings → Appearance','settings','appearance'),
  ]},
];

export function searchGroups(query='') {
  const terms=String(query).toLowerCase().trim().split(/\s+/).filter(Boolean);
  return groups.map(g=>({...g,items:g.items.filter(f=>{
    const hay=[g.name,f.title,f.description,f.where,f.example,f.note].join(' ').toLowerCase();
    return terms.every(t=>hay.includes(t));
  })})).filter(g=>g.items.length);
}

export function installHelp({navigate, draft}) {
  const dialog=document.getElementById('helpGuide');
  const search=document.getElementById('helpSearch');
  const root=document.getElementById('helpResults');
  const count=document.getElementById('helpCount');
  const clear=document.getElementById('helpClear');
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;return n;};
  const button=(text,cls,action)=>{const b=el('button',text,cls);b.type='button';b.onclick=action;return b;};
  const descriptions=['Talk, ask questions and choose a reasoning mode.','Create files, write and organize your day.','Talk hands-free and control your PC.','Gaming performance, privacy and updates.','Find answers, files and connected tools.','Learn a subject or build an app.','Make Athena look and feel like yours.'];
  const iconPaths=[
    'M4 4h16v12H9l-5 4z',
    'M6 3h8l4 4v14H6z M14 3v5h4 M9 12h6 M9 16h6',
    'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z M5 11a7 7 0 0 0 14 0 M12 18v4 M9 22h6',
    'M12 3l8 3v6c0 5-4 8-8 10-4-2-8-5-8-10V6z M9 12l2 2 4-4',
    'M15 15l5 5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0z',
    'M8 6l-6 6 6 6 M16 6l6 6-6 6 M14 4l-4 16',
    'M12 3a9 9 0 1 0 0 18c2 0 2-2 1-3-1-2 1-3 3-3h2c5 0 3-12-6-12z M7 10h.01 M11 7h.01 M16 9h.01'
  ];
  function categoryIcon(i){
    const box=el('span','','help-tile-icon');
    box.setAttribute('aria-hidden','true');
    const ns='http://www.w3.org/2000/svg';
    const svg=document.createElementNS(ns,'svg');
    svg.setAttribute('viewBox','0 0 24 24');
    const path=document.createElementNS(ns,'path');
    path.setAttribute('d',iconPaths[i]);
    svg.append(path);box.append(svg);
    return box;
  }
  let selected=null;
  function showCategory(name){selected=name;search.value='';render();root.scrollTop=0;}
  function render(){
    const query=search.value.trim();
    const found=query?searchGroups(query):selected?groups.filter(g=>g.name===selected):[];
    const n=found.reduce((sum,g)=>sum+g.items.length,0);
    count.textContent=query?n+' matching features':selected?selected:'Choose a category';
    clear.hidden=!query;
    root.replaceChildren();
    if(!query&&!selected){
      root.append(el('h3','What would you like to do?','help-home-title'));
      const home=el('div','','help-home');
      groups.forEach((g,i)=>{
        const b=button('','help-category-tile',()=>showCategory(g.name));
        const copy=el('span','','help-tile-copy');
        copy.append(el('strong',g.name),el('small',descriptions[i]));
        const arrow=el('span','›','help-chevron');arrow.setAttribute('aria-hidden','true');
        b.append(categoryIcon(i),copy,arrow);
        home.append(b);
      });
      root.append(home);
      return;
    }
    root.append(button('‹ All categories','help-back',()=>showCategory(null)));
    if(!n){root.append(el('p','No matches. Try “voice”, “Word”, “games” or “privacy”.','help-empty'));return;}
    for(const g of found){
      const section=el('section','','help-category');
      section.append(el('h3',g.name));
      const list=el('div','','help-feature-list');
      for(const f of g.items){
        const details=el('details','','help-feature');
        const summary=el('summary');
        summary.append(el('span',f.title,'help-feature-title'),el('span','›','help-feature-chevron'));
        const body=el('div','','help-feature-body');
        body.append(el('p',f.description),el('p',f.where,'help-location'));
        if(f.note)body.append(el('p',f.note,'help-note'));
        const actions=el('div','','help-feature-actions');
        actions.append(button('Open feature ↗','help-open-feature',()=>{dialog.close();navigate(f);}));
        if(f.example){const b=button('Try example','help-example',()=>{dialog.close();draft(f.example);});b.title=f.example;actions.append(b);}
        body.append(actions);details.append(summary,body);list.append(details);
        details.addEventListener('toggle',()=>{if(details.open)for(const other of root.querySelectorAll('details[open]'))if(other!==details)other.open=false;});
      }
      section.append(list);root.append(section);
    }
  }
  function open(){if(dialog.open)return;selected=null;search.value='';render();dialog.showModal();root.scrollTop=0;document.getElementById('helpClose').focus({preventScroll:true});}
  search.addEventListener('input',()=>{selected=null;render();root.scrollTop=0;});
  clear.onclick=()=>{showCategory(null);search.focus();};
  document.getElementById('helpClose').onclick=()=>dialog.close();
  for(const id of ['openGuide','settingsHelp','topHelp']){
    document.getElementById(id).addEventListener('click',e=>{e.preventDefault();open();});
  }
  return open;
}
