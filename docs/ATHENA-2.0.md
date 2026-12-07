# Athena AI 2.0 development roadmap

## Current state
The original 130-file application was imported as an exact baseline. GameGuard, Echo and Studio have an integrated development preview plus starter tests. Do not assume GameGuard fully protects games until Windows and hardware tests are complete.

Use a separate install directory and separate data. Do not run both versions on the same port. Avoid self-updates until the 2.0 installation is verified.

## Phase 1: reliable, efficient foundations
- GameGuard: measure CPU/RAM/VRAM, detect games and Discord calls, defer inference and release idle GPU models. Never terminate games or calls. Benchmark FPS and frame-time distributions on the target Radeon PC.
- Mind: benchmark candidate local models at comparable quality; keep a fast tier, everyday tier and optional deep tier. Avoid simultaneous model residency. Preserve shared memory and identity.
- Core and Voice: persistent character, configurable warmth and humor, interruption and wake-word testing.
- Echo: SQLite persistent jobs, schedules, review for ambiguous completion, scoped tools, cancellation, logs, resource limits. Only authorized actions. No background work when the local service is stopped.
- Studio: typed artifact specs, editable DOCX/PPTX/XLSX/PDF, preview and revision, safe output paths; add rich formatting and validation.
- Add integration tests and regressions before expanding existing UI.

## Phase 2: expand the existing experience
- Nexus, Presence, Pulse: retain dark/gold design and existing brain, orb and monitoring; visualize actual events, not invented reasoning.
- Spectre and Vision: opt-in screen/image awareness, indicator and permission boundaries.
- Forge and Evolution: project-based coding, sandboxed tests, review, rollback, isolated updates.
- Dream and Recall: idle-only memory maintenance, retrieval, provenance, correction and deletion.
- Vault and Connect: encrypted storage and opt-in, least-privilege integrations; no secrets in source.
- Canvas and Horizon: interactive diagrams and optional cloud inference with explicit data-sharing controls.
- Mortalize and Oracle: fidelity and style editing; validate detector on labeled data and show uncertainty, never guarantee detection results.

## Standalone module tests
Install requirements-v2.txt, then run python -m unittest discover -s tests -v from the repository root. These tests do not validate live AI, Discord or game performance.

## Integrated development preview

Echo & Studio is now accessible from the original sidebar. Queue quiet reminders, generate basic Office/PDF files from supplied content, or schedule text drafts using an installed local chat model up to 8 GB. Jobs and outputs persist under data/. GameGuard defers new demanding Echo jobs for fullscreen apps, manual protection, a running Discord desktop app, high CPU/RAM, foreground POST requests, and insufficient/unknown GPU memory for AI drafts. Nightly reflection uses the same protection check. A running draft is cancelled on a best-effort basis and requeued when protection changes. GameGuard shortens idle model residency during protection: the built-in engine checks every ten seconds and releases only when no inference request is active and it has been idle for at least fifteen seconds; ordinary Ollama requests use a ten-second keep-alive when protected. A model loaded before gaming via external Ollama may remain resident until its original keep-alive expires. This does not guarantee zero gaming impact. Discord call-state, windowed-game detection, end-to-end tests, rich templates, tool-using autonomous agents and the other roadmap features remain future work. The PC and Athena service must remain running.

## Voice integration preview
Existing voice features retained. Added optional protected wake listening, quiet alerts/reminders, automatic briefing deferral, suppression of background model prewarm during protection, and expiring voice-session leases to defer demanding Echo jobs while conversation is open. No real-time voice-to-voice model or Discord call-state detection yet. Local speech recognition and synthesis still require their existing add-ons. Full replies may use significant GPU/CPU; no FPS claim until benchmarked.

## Persistent Echo profiles
Added named repeating profiles stored in the existing SQLite database, editable memory, bounded previous draft context, pause/resume/run-now/delete and a profile dashboard. At most 30 profiles, one outstanding occurrence per profile, up to 100 pending jobs total, and one job executing globally. Failed/review occurrences pause future work until the user resumes explicitly. Missed intervals coalesce rather than catch up in a burst. Pause/delete cancels queued occurrences, but not an in-flight job. Echo remains scoped to local drafts, reminders, and document rendering; connected services, proactive research and generalized tool execution are not implemented in this release.

## Gaming-first performance and capability update
Auto mode is the default. Installed built-in brains start unloaded; missing setup downloads wait while protected. New installations default to 8K context and 2-minute residency with preloading disabled. The 8B built-in brain is no longer promoted automatically to 30B. Windows inference runs below-normal CPU priority; GPU priority is not guaranteed. Configurable game executables protect windowed games; Discord-open detection remains conservative. Protected idle release targets five seconds with five-second polling; active inference is not forcibly stopped. Stars and brain drawing pause on GameGuard status; automatic learning/backup/prewarm are suppressed during protection (learning attempts are skipped, not replayed). Recall uses bounded lexical selection, Core has identity guidance, Mind prefers smaller installed models for ordinary chat/voice, Nexus shows actual queue counts. Echo supports CPU/RAM reports and read-only public search snippets (no external commands or automatic page browsing). Original Forge, Spectre, Vision, Link, Canvas, Pulse, Sentinel, Connect, Dream and Evolution abilities remain available as inherited, not newly rewritten. Full collaboration, encrypted Vault, real-time screen streaming/voice-to-voice, cloud inference, richer artifacts and comprehensive Windows benchmarks remain unfinished. All background agents share a single scheduler. No promise of zero frame-rate loss.

## Adaptive / StorageGuard preview
Foreground executable and Windows idle-time classification with immediate gaming/Discord protection and 15-second release hysteresis. No window titles or app contents are collected. Known game executable list plus custom names; unknown games can use manual protection. Office/developer profiles defer demanding Echo work and developer context can influence ambiguous coding requests. Idle profile does not force heavy jobs to run: CPU/RAM/VRAM checks remain required. Model preference is limited to installed eligible models; no autonomous downloads, no cloud switching, and no automatic replacement of a built-in brain. Storage reserve and model cap are configurable; built-in downloads preserve partial data and check space periodically, extraction and backup check space, Studio has a 2 GiB minimum. Storage figures are measured by the app on demand; scans are blocked during gaming or active AI. Existing data paths are unchanged. External Ollama, optional image models, voice downloads and general user files remain outside the built-in model cap. No automatic deletion added. Full tests and Windows integration are pending.

## Unified Windows installer
`start.bat` now invokes a single environment-local setup script, with voice included and dependency fingerprints to avoid repeated installs. Core and voice stages are separately stamped after successful installation. The existing voice installer remains a repair path. Python 3.10+ is a prerequisite; chat-model setup happens inside Athena. Wake listening remains opt-in and GameGuard defaults remain unchanged. Optional custom voice cloning and external image generation remain separate. Windows installation smoke testing is pending.

## Interface transition polish
Echo & Studio now uses a stable, independently scrolling tabbed workbench (GameGuard, Storage, Studio, Echoes), with keyboard navigation and preserved form values. Unchanged polled lists are not rebuilt; expanded Echo details are retained. Submitting a task opens Echo history. Chat history no longer reanimates each old message; transitions are shorter and disabled during GameGuard protection and reduced-motion settings. Original theme and layout retained. Browser/Windows visual testing remains pending.

## Assistant chat quality
The built-in Assistant persona gets a dedicated response-quality policy in Assistant chat mode, without changing Companion's persona prompt. New replies retain their presentation flag. Readable Markdown, visible action buttons, contextual follow-up chips and actual web tool sources are rendered locally; search results are distinguished from fetched pages. Streaming coalesces to at most 20 Hz (10 Hz while protected), and protected automatic title/learning calls are skipped. No extra inference for the new formatting, sources or suggestions. Quality depends on the local model. Windows UI and model evaluation remain pending.

## Companion personality
Companion has a candid conversational default with configurable playful and relaxed tones, natural humor, mature-topic discussion and user-led banter. Tone affects Companion chat and voice only; Assistant quality policy and existing tool authorization are unchanged. This is a personality prompt, not a guarantee that any model will obey every request. No extra model calls are required. Model behavior and Windows settings still need live testing.

## Lightweight Rich UI
Assistant chat supports at most two bounded athena-ui JSON displays per reply: metrics, comparison bars, tables, temporary checklists, fixed arithmetic calculators and expandable details. Values are validated and escaped; no model-authored scripts or HTML, remote assets, timers, additional inference or WebGL. GameGuard and a user preference switch visuals to text. Assistant automatic HTML previews are disabled; automatic Code previews are suspended during protection. Manual preview controls remain. Windows GPU stability and live integration still need testing; this does not guarantee prevention of GPU resets.

## Appearance refinements
Settings → Appearance adds Minimal, Subtle (default) and Immersive. The Subtle preset uses CSS-only ambient stars and navy shading, a small existing gold logo, active-chat accent, focus-only glow, gentler typing and response indicators and clean menus. Existing themes, accent choices, greeting, brain, voice and feature navigation remain available. Original animated star/seasonal settings apply in Immersive; its canvas loop is suspended when unfocused, hidden, protected or reduced-motion is enabled. GameGuard suppresses the new decoration. The separate Unified navigation mockup remains a proposed layout, not a replacement for the working UI. Browser integration and Windows performance remain untested.

## Unified navigation
The approved design is integrated as the default layout, with Classic available in Appearance. Existing original controls retain their IDs and handlers. Workspace opens the working Studio, writing canvas, PDF viewer, code folders, saved replies, decks and guide; Echo opens its task list, and Performance opens GameGuard. The composer Tools menu contains existing research, thinking, screenshot and project controls plus shortcuts. Home actions use the same existing code paths. The UI remains a browser-based application and needs runtime verification on Windows. The settings dialog retains all existing sections.
