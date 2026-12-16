# ✦ Athena AI 2.0

### An evolving AI that's private, offline, and running entirely on your PC.

Athena is an evolving personal AI assistant that lives on your computer, not in the cloud. The more you use her, the more she becomes *yours*. She talks, listens, learns who you are, and takes real action on your PC: opening apps, sending messages, writing code and helping with homework. Your conversations never leave your machine, and once she's set up she keeps working with the internet unplugged (only web search, sports and updates need it).

| | |
|---|---|
| 🧠 **A mind of her own** | Runs her own AI brain on your graphics card. No subscriptions, no accounts, and your chats never leave your PC. |
| 🌌 **See her think** | A holographic 3D map of her mind that lights up live as she thinks, remembers and learns. |
| 🎙️ **Hands-free voice** | Talk naturally and she answers out loud. Say *"Hey Athena"* from across the room, interrupt her mid-sentence, or just chat when you're bored. |
| 🖥️ **Runs your PC** | *"Open Discord and Spotify"*, *"message Jake I'm on"*, *"snap Chrome left"*, *"goodnight"*: apps, windows, music, messages and routines on command. |
| 🧬 **An evolving AI** | She grows with you: remembers what matters to you, learns lessons from your feedback, builds a library of everything she looks up, reflects on her day each night to improve, and upgrades to smarter brains as they come out, keeping everything she's learned. |
| 🧑‍💻 **A real developer** | Builds websites, apps and games from scratch, runs them live in the chat, checks her own work and fixes what's broken. |
| 📘 **Your study partner** | Turns your notes into study guides, flashcards that adapt to you, and clickable quizzes with step-by-step explanations. |
| 🎨 **Creative tools** | Edits your photos, makes new pictures, and helps you write essays, emails and stories. |
| 🛡️ **Private by design** | Asks before she moves a file or sends a message, and keeps everything in one folder on your PC. |
| 🔮 **Mortalize & Oracle** | Mortalize rewrites text to sound more human, and the Oracle scans it to check if a text is AI. |
---

## Setup (needs internet once)

1. **Install Python 3.10+** from [python.org](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"**.
2. **Get Athena:** Code → Download ZIP and unzip it, or `git clone` it.
3. **Double-click `start.bat`.** A short setup checks your graphics card and suggests settings. The first time, she downloads her engine and her brain (about 6 GB). Progress shows at the top of your screen.
4. **Voice is included automatically in Windows setup.** No separate voice installation is needed. Click the voice button or enable “Hey Athena” in Settings → Voice. `install-voice.bat` is retained only as a repair option.

After the first run there's an **Athena.exe** in her folder and on your Desktop. Double-click it to open her with no command windows.

Linux/macOS: use `./start.sh` and `./install-voice.sh`.

**Updating:** click **Update now** when Athena says an update is available (or **Settings → Privacy & system → Updates**, or `update.bat`). Your chats, memories and settings are kept.

---

## Athena's Brain

Athena runs her AI herself with a built-in engine that works on AMD and NVIDIA cards. Her brain, **ATH-X**, handles chat, code, tools and pictures in one. On PCs with a 12 GB+ graphics card and 32 GB of memory she runs the full ATH-X (built on Qwen3-VL 30B); smaller PCs get **ATH-X Lite** (built on Qwen3-VL 8B) and can upgrade later. Change it in **Settings → Brain & models → Engine**, or switch to Ollama if you prefer. When a smarter brain comes out, a one-click **brain upgrade** keeps all her memories and settings. Her engine can be updated the same way (**Update engine** in Settings → Brain & models): you choose when, and if a new version doesn't work on your PC she switches back by herself, with **Go back** to undo it later.

**🧠 See her mind:** click **Athena's Brain** in the sidebar for a holographic 3D map of what she knows: memories, lessons, library, reflections and skills, linked where related. It lights up live while she thinks. Drag to turn, scroll to zoom, click a star to read or delete it, and slide the timeline to watch her grow. It pauses while you're in a game.

## She learns and grows

- **Memory:** *"remember my mom's birthday is on June 10th"*. She also picks up things about you on her own.
- **Lessons:** rate answers 👍 / 👎 or correct her, and she follows it in every chat.
- **Library:** everything she looks up is saved, so next time she already knows it.
- **Nightly reflection:** when the PC is idle (never during games), she reviews the day and writes herself lessons.

All of it is on your PC, editable in **Settings → About you**, and never changes her personality.

## Study

- **Flashcards** you can flip and shuffle, saved into **Decks** that bring back the cards you miss (spaced repetition, like Anki).
- **Clickable quizzes** with scores, and **🤔 Explain my mistake** for wrong answers.
- **Math** displays like a textbook, and **graphs** of equations show right in the chat.
- Attach **PDFs, Word, PowerPoint or photos** of your notes. **📄 Cheat sheets** print to one page.
- A daily **🔥 study streak**.

## Code

- Open a project folder (📂) and ask her to explain it, fix bugs or add features. Every change shows as a **diff** and waits for **Allow**.
- She runs tests, **builds websites and apps from scratch**, screenshots them, fixes what looks broken, and can put them on **GitHub**.
- **▶ Run** code blocks; web pages and games **open live in the chat**.
- **Live error check** shows problems as you work.

## Run your PC

Typed or spoken:

- **Apps & web:** *"open Discord and Spotify"*, *"watch (YouTubers name)"*, *"search Amazon for AA batteries"*
- **Windows & keys:** *"snap Chrome left"*, *"minimize everything"*, *"click Subscribe"*, *"type my address"*
- **Music & PC:** *"pause the music"*, *"volume to 30"*, *"lock my PC"*, *"how's my PC doing?"*
- **Messages:** Discord, WhatsApp, Instagram, Snapchat and more: *"message my brother on Discord I'm on"*. You see it and press **Allow** first.
- **Find things:** *"find the folder Crimson Desert is in"* (checks Steam, Epic and Xbox too)
- **Routines:** one phrase, many steps: *"goodnight"* closes apps, lowers the volume and locks the PC.
- **Heads-ups:** she speaks up when a download finishes, memory is full, or a reminder is close.
- **Reminders & timers:** *"remind me at 12pm to call my professor"*, *"set a 10 minute timer"*.

## Pictures

- **Edit photos:** *"crop it square and make it brighter"*, *"remove the background"*, or the **✏️ Edit** button.
- **Make pictures:** *"make a picture of a red fox at sunset"*. Install the free [ComfyUI Desktop](https://www.comfy.org/download) app (works on AMD) and she finds it by herself.

## Sports

Scores, schedules, standings, injuries and past seasons: `/scores NBA tonight`. Check a PrizePicks or Underdog pick: `/pick LeBron over 24.5 points` shows how often he has hit that line. These are facts, not guarantees.

## Voice

- Click the **waveform button** to talk. She replies when you pause; interrupt her just by talking.
- **"Hey Athena"** wake word (Settings → Voice).
- Her voice changes with your mood. Pick from several natural voices, or a **custom voice** from a recording of someone who gave permission.
- Speaks Spanish, French, Japanese and more.

## Use her on your phone

1. Set a PIN in **Settings → Privacy & system**.
2. Tick **Let my phone use Athena** in **Settings → Privacy & system → Desktop app**, then restart Athena.
3. Scan the QR code. Tap **Advanced → Proceed** on the warning (it's your own PC's certificate). Then **Add to Home Screen**.

**Away from home:** install **Tailscale** (free app) on the PC and phone (same account) and use the **🌍 From anywhere** address. Voice works on the phone too.

## She can edit herself (some bugs still getting worked out)

*"Add a section to your settings for my workouts"* or *"fix the send button on my phone"*. She changes her own code, shows each change for **Allow**, checks it works, then restarts. Say *"undo your changes"* to go back.

## More

- **Writing canvas** for essays and emails, with Improve, Shorter, Tone and more.
- **✍️ Mortalize** (the humanizer) in the canvas rewrites stiff, AI-sounding text so it reads like a person wrote it (Light touch, Natural, Strong, or *In my voice* after you save a sample of your own writing). Turn on **🔁 Two passes** and she rereads her rewrite and fixes what still sounds stiff. **🧑‍🏫 Coach me** points out the stiffest sentences with a tip for each, and you do the rewriting. **🔮 Oracle** is an AI detector that works like GPTZero: Athena's own brain reads the text word by word and measures how surprising the words are (**Surprise**, what GPTZero calls perplexity) and how much that changes between sentences (**Variety**, GPTZero's burstiness), then shows an AI %, the most AI-like sentences, and a **🖍️ Highlight** view that marks each sentence and paragraph by how likely it is to be AI, like Turnitin's AI report. It needs the built-in engine; with Ollama it falls back to a quicker style check. All offline. Turnitin and GPTZero use their own trained models, so their numbers will differ.
- **Projects:** chat folders with their own instructions and files.
- **Deep research** with sources, and **Think harder** for tough problems.
- **Your documents:** ask about your own PDFs and notes (Settings → Abilities → Your documents).
- **📄 PDF viewer** next to the chat: open a PDF (or click one you attached) to read it with zoom, search and print, and **Open in canvas** to edit it, Mortalize it or ask the Oracle.
- **Personalities:** Assistant, Companion, Study Buddy, or make your own.
- **Offline mode**, **PIN lock**, **daily backups**, and **Check everything** to test every part of her.
- **Desktop app** in the tray: **Ctrl+Alt+Space** opens her, ignored during fullscreen games.
- Themes, accent colours, chat search (**Ctrl+K**), branch chats and compare models side by side.

All your data stays in the `data/` folder on your PC.

## Project layout

```
athena/        Python server (FastAPI): chat, tools, engine, voice, PC control
  engine.py    Built-in AI engine (llama.cpp) and brain downloads
  library.py   What she's looked up, reflect.py nightly lessons, learning.py memory
static/        The app (plain HTML/CSS/JS, works offline)
  brain3d.js   Athena's Brain 3D view
launcher/      Athena.exe
```

## System requirements

| | **Minimum** | **Recommended** |
|---|---|---|
| **OS** | Windows 10 64-bit | Windows 11 64-bit |
| **Processor** | 4 cores (Ryzen 3 3100 / Core i3-10100) | 6–8 cores (Ryzen 5 5600 / Core i5-12400) |
| **Memory** | 16 GB RAM | 32 GB RAM |
| **Graphics** | 8 GB VRAM (Radeon RX 6600 / GeForce RTX 3050 8 GB) | 12–16 GB VRAM (Radeon RX 9060 XT 16 GB / GeForce RTX 4060 Ti 16 GB) |
| **Storage** | 15 GB free | 40 GB free on an SSD |
| **Network** | Internet for the first setup | Internet for web search, sports and updates |
| **Extras** | | Microphone and speakers for voice chat |

- **AMD and NVIDIA** cards both work. Intel Arc should too, but hasn't been tested.
- **No graphics card?** She still runs on the processor, but replies are much slower.
- **Recommended specs** run bigger brains like Qwen3 14B, and leave room for image generation.
- **Mac:** Apple Silicon (M1 or newer) with 16 GB memory. PC control features are Windows only.

## Athena Ai is not perfect, she is still under construction, so please post any problems or suggestion on the discussions page (https://github.com/Brad3n0/Athena/discussions/1) -Thank You

## License

© 2026 Brad3n0. All rights reserved. You're welcome to download Athena and use her on your own PC, but please don't copy, re-upload or sell the code. See [LICENSE](LICENSE).


## 2.0 development status

This is a separate development repository. See [the 2.0 roadmap](docs/ATHENA-2.0.md). GameGuard, Echo and Studio have an integrated development-preview workspace. Use a separate installation directory. Do not run the original and 2.0 simultaneously on the default port.

### Echo & Studio development preview
Open **Echo & Studio** in the sidebar. Create a basic Word, PowerPoint, Excel or PDF document, schedule a quiet reminder, or queue a draft with an eligible local model. GameGuard prioritizes gaming by deferring new demanding Echo tasks and shortening idle model residency; Discord protection is conservative and treats the running desktop app as a reason to defer. This preview still requires live testing on the target PC. See the roadmap for limitations.

### Voice & GameGuard
Voice keeps the existing offline Whisper/Kokoro voices, voice controls and barge-in. Settings → Voice has options for keeping hands-free recognition active during GameGuard protection (off by default) and quiet alerts (on by default). Wake recognition uses a two-thread CPU worker and requires an explicit greeting when protected. Manual voice chat remains available and reserves foreground priority over new Echo AI work. Hardware and microphone behavior still need Windows testing.

### Persistent Echoes
In Echo & Studio, choose a repeating interval to create a named Echo with its own instructions and editable memory. Each Echo can schedule reminders, document generation or local-model drafts; it retains the previous plain-text result as bounded context for future drafts. Pause, resume, run now, edit memory or delete a profile. The scheduler coalesces missed intervals and prevents overlapping occurrences. GameGuard still admits only one eligible job at a time. This is a local persistent-agent preview, not cloud-hosted or unrestricted tool execution. The PC and Athena service must be running. Tests are included but not yet run on Windows.

### Gaming-first update
Auto mode uses lazy model loading, a smaller default context, compact model preference, idle unload, low-priority Windows inference, cached executable detection, and suppressed protected prewarming/learning/backups. Use Echo & Studio → Gaming priority for manual protection or add your game executable names for windowed detection. Existing Discord protection is conservative; it detects the app, not calls. New lightweight system-report Echoes and exact-query public-search Echoes reuse the persistent queue. Existing Core, Recall, Forge, screen/phone integrations and other original features are preserved; the 2.0 roadmap distinguishes complete features from unfinished work. Full AI replies and manually requested heavy tasks can still compete with games; Windows tests and FPS measurement are required.

### Adaptive and StorageGuard
Automatic foreground app profiles distinguish gaming, Discord quiet mode, Office productivity, developer work, ordinary assistant use and idle autonomous use. Known and custom game processes trigger immediate protection; release waits for a stable observation. Profile-aware routing prefers smaller installed models during protected general/voice chats when available; explicit specialist requests can still consume GPU resources. StorageGuard shows local drive capacity and on-demand folder sizes, defaults to a 20 GiB free-space reserve and 35 GiB built-in brain budget, checks built-in downloads/extraction and backups, and protects Studio from critically low free space. It does not automatically delete or move files, control external Ollama storage, or cap all optional add-ons. Windows runtime and gaming measurements are still required.

### One-install Windows setup
Run `start.bat` once after installing Python 3.10+ (3.12 recommended). It installs core/Studio dependencies, Whisper English and wake-word models, and Kokoro natural voices in the same setup. The built-in chat brain downloads through Athena's normal engine setup. Successful stages are fingerprinted so unchanged requirements do not trigger pip on every launch. Failed setup can be retried using the same entry point. Continuous microphone listening is opt-in; optional custom voice cloning, other languages, and external image-generation services are not installed automatically. The launcher source uses the same setup stamps; an already-built older Athena.exe may need rebuilding. Windows end-to-end installation is not yet tested.

### Assistant chat polish
Assistant mode uses a dedicated direct, context-aware response policy and readable Markdown, source cards from real tool results, contextual follow-up suggestions and batched streaming. Companion retains its personality. No extra inference for formatting and suggestions.

### Companion personality
Choose Candid, Playful or Relaxed in Settings → Personality. Companion supports frank discussion, natural humor and user-directed banter. Assistant remains separate, and PC action approvals remain unchanged.

### Rich displays
Assistant mode can optionally use lightweight cards, bar comparisons, tables, checklists, calculators and details. GameGuard switches them to text. Settings → How she answers controls the preference. No generated JavaScript or 3D rendering is used by these components. Checklist changes are temporary.

### Visual effects
Choose Minimal, Subtle (default) or Immersive in Settings → Appearance. Subtle uses static CSS stars and restrained accents; Immersive retains the original animated sky and seasonal effects. Themes, accent colors and other appearance preferences are preserved. GameGuard reduces effects and the animated sky stops while unfocused or protected.

### Athena Unified
The default layout groups document and project actions in Workspace, opens Echo directly, keeps Athena's Brain and Settings nearby, and puts advanced chat controls in a single Tools menu. The home composer is centered; ongoing chats retain their scrollable conversation. Settings → Appearance → Layout switches back to Classic. All menu entries reuse existing handlers and permissions; no additional model inference or new automatic task execution is introduced.

### Studio exports and files
One-time exports from chat or pasted finished text run immediately when the worker is free; no background model or GameGuard wait is required for these explicit CPU-only operations. Scheduled jobs still respect GameGuard. Studio lists current status, waiting reason, verified downloads and the local path (normally `data/studio`). Use Create now on an eligible older queued export. Files are not automatically deleted. Brain is available directly in the sidebar in either layout.

### Echo day & voice reliability
Echo displays local reminders and, after explicit opt-in, unread message metadata and upcoming events from the running **classic Outlook for Windows** desktop app. It checks every five minutes, pauses while GameGuard is protecting resources, never reads message bodies or sends mail, and does not support new Outlook, direct Gmail or Canvas yet. Enable Start with Windows in Settings → Privacy & system → Desktop app; enable Hey Athena and (optionally) protected wake recognition in Settings → Voice. Select the browser microphone for voice chat and native microphone for wake, then restart for the latter. A wake on a cold launch retains the command briefly and delivers it once. The original orb now has a text field and screen action. Explicit screen capture hides Athena's Windows desktop window temporarily; no continuous screen capture. Foreground vision/chat still require model resources. Windows microphone, Outlook account and gaming latency require real-PC validation.

### Voice diagnostics and Windows appearance
Settings → Voice has independent five-second browser and Windows microphone tests. The browser test shows the selected device, captured bytes and peak level; Windows capture uses the native wake input selector, runs only on the local PC after an explicit click, and keeps audio in memory. In voice chat, **Speak (5s)** provides a manual fallback when browser capture is unreliable. The built-in brain notification is shown once per browser profile for two seconds. On Windows 11, the desktop launcher attempts to apply navy/gold caption colors only to Athena's own browser profile. Older Windows or browsers that override native caption styling may still use the Windows accent color.

### Capabilities and Brain & speed
Settings → Capabilities groups existing permissions into gold switches. Studio exports and routine execution have independent switches; existing downloads remain accessible and queued exports wait when disabled. Background Echo pauses new scheduled work, not explicit exports. Advanced connections stay folded away. Brain & speed exposes the actual retention duration, with a 15-minute default for new settings; existing preferences remain unchanged. Auto respects the selected duration outside protection, and GameGuard still overrides retention when protected. The Brain opens the original Canvas visualization when protected, and falls back to it if 3D rendering fails; animations stop when the window loses focus. The original voice orb is unchanged.

### Verified document requests and desktop standby
Explicit Word/PowerPoint/Excel/PDF creation requests route to a content-only model prompt and deterministic Studio export. Plain-text writing cannot create fake Office files; download/open validates the artifact container. Chat's “open the file” uses the latest Studio job reference in that conversation, not a guessed path. Microsoft Office is launched explicitly if Windows registers it; otherwise Explorer selects the file. To start quietly at Windows sign-in, enable Start with Windows in Settings → Privacy & system → Desktop app; enable Hey Athena and wake recognition during gaming if desired. Direct commands bypass long-chat summarization and speculative voice preloading. Keep model retention longer for responsiveness, or shorter for lower idle RAM/VRAM; GameGuard still overrides during protection. Screen questions take an on-demand screenshot of the primary monitor; exclusive-fullscreen capture may fail. Background wake recognition consumes some CPU/RAM, even without the large model loaded.

Low-resource tray standby (Brain & speed) defaults on for the built-in engine: when no Athena window is connected it releases the large model after 30 seconds since last inference, while the tray and opt-in wake listener remain active. Keep brain ready controls retention with a window connected; GameGuard may shorten either. No background preloading for a voice-only launch. This is not zero-resource operation; wake speech recognition uses CPU/RAM and active vision uses the model.

## Built-in task skills

Athena selects small local workflows for editing, engineering, diagrams, tutoring, document analysis and Echo planning. In chat, try `/humanizer`, `/superpowers`, `/diagram`, `/teach`, `/documents` or `/echo-plan` followed by a request. Studio also supports editable process and comparison slides, and Knowledge indexes PowerPoint and Excel files (re-index existing folders to include them).

These are original Athena workflows inspired by [Humanizer](https://github.com/blader/humanizer), [Superpowers](https://github.com/obra/superpowers), [PPT Master](https://github.com/hugohe3/ppt-master), [Diagram Design](https://github.com/cathrynlavery/diagram-design), [Matt Pocock Skills](https://github.com/mattpocock/skills) and [Paperclip](https://github.com/paperclipai/paperclip). They do not install those projects or add autonomous subagents. Existing approvals, offline settings and GameGuard remain in force.

### Skills expansion

Study stores user-managed learning paths and completion locally. Studio offers editable SVG flowcharts and native PowerPoint fade/push slide transitions. Echo supports optional sequential planner, builder, reviewer and editor passes with the same model and GameGuard. The existing Help guide links to each category. These are native implementations, not installed upstream projects; code execution remains in the existing approved workspace, and no parallel agents are launched.

In Code mode, `/superpowers` optionally runs a read-only planner before the ordinary workspace agent and a read-only reviewer after the first actual test/build command. The same local model runs sequentially; specialists never get tool schemas or approval bypasses. These extra passes are skipped during detected gaming/voice-call protection. Reviewed Echo tasks have a 3,200-character task/memory limit.

### Sidebar performance modes
Auto, Gaming, Productivity and Idle are available from the left sidebar. Gaming protects background resources; Productivity uses your normal keep-alive; Idle shortens unused model residency to 30 seconds. Actual detected games and manual protection remain active in every mode. Selecting a sidebar mode disables Discord-open-only protection, which you can re-enable in GameGuard. Foreground chat can still use the GPU.

## Study Center
Open Study mode → Study Center (or /study). Enter a topic or paste/attach notes, select Flashcards, Learn, Practice test, Match or Study guide, and generate a saved local study set. Learn uses self-assessment. Saved decks and optional learning paths are preserved. Source material is limited to 18,000 characters; split longer chapters. Generated content may need checking against your notes.

### Quick abilities
Use /calc for verified arithmetic without model inference, /game or /dashboard for existing HTML previews, and /translate for local model translation. Self-edit checks now include Python regression tests and .mjs syntax checks, and self-workspace edits still ask for approval even in an auto-approved chat. Document organization, research, memory and voice remain under their existing permissions.

File management: /organize-preview shows planned moves without changing files; /backup-docs creates a dated local ZIP of selected documents, limited to 200 files and 100 MiB. No automatic personal-document backups are enabled; existing daily Athena data backups are unchanged.


### Athena Genesis — evolution foundation
Genesis reuses relevant older persona-scoped lessons alongside recent feedback (at most 25 total), without another model or inference call. Open Athena's Brain → Vitals → Genesis for actual saved correction/feedback/reflection counts, knowledge entries, built-in workflows, and recent guidance. Existing memory and lesson deletion controls still apply; no duplicated memory store, training, autonomous code edits or new background worker. The existing `/superpowers` Code workflow is retained. This is a first evolution foundation, not automatic neural-network improvement; Windows UI and live-model behavior require testing.


### Athena Atlas — reference discovery
Open Athena's Brain → Vitals → Atlas → Refresh sources to index [Awesome](https://github.com/sindresorhus/awesome) and [The Book of Secret Knowledge](https://github.com/trimstray/the-book-of-secret-knowledge). Search the local index from that panel or ask Athena to search Atlas with web tools enabled. Only HTTPS titles, categories and links are stored in a separate `data/atlas.json` knowledge index; no source code or shell recipes are executed, no linked pages are crawled, no personal context is transmitted. Manual refresh is blocked by GameGuard, voice, background pause, offline mode or disabled library/web settings. Each source download is bounded at 1 MB and 2,500 entries; last good cache remains on failed refresh. Search the panel offline or clear the index there. Directory entries are leads, not fact-checked sources. No recurring worker, new model or additional inference is required for indexing. Windows UI and live refresh testing remain pending.


### Rotating source icons
Assistant research answers show a small rotating source icon beside Athena's avatar during streaming, then a clickable stack and expandable source cards. Uses actual web results, retrieved pages, deep research and Atlas references with separate labels. Known brands are bundled locally; unknown sites use an initial. No remote favicon requests or extra model calls. Disable in Settings → How she answers. GameGuard and reduced motion suppress animation. Windows visual testing is pending.
