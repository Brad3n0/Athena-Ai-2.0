# Changelog

What's new in Athena, newest first.

## December 2026 — intelligence, live activity and resource refinements

- Explicit, lasting preferences can be updated atomically without extra model inference, including while GameGuard is active. Manual memories remain intact, and learning/memory opt-outs remain authoritative.
- Research selects bounded, exact, query-relevant page excerpts instead of invoking the local model for each source. Duplicate tracking URLs are filtered, and live access is rechecked between research stages. Snippets remain identified separately from retrieved pages.
- Live specialist activity now has observed transition timestamps, pending tool results and stricter completion reporting. The monitor refreshes only on meaningful changes; specialist inference still uses one local slot.
- Targeted Windows typing and shortcuts verify the intended foreground window before sending input. Screen analysis checks permission again and rejects incomplete responses; closing native voice capture discards late transcripts.
- GameGuard mode switching preserves independent Discord protection. A one-shot resource check in GameGuard measures the server process tree and system resource use; GPU adapter sampling is skipped during protection. It performs no model inference and starts no background sampler.
- Existing themes, Hub, navigation, chat layout, voice sphere and model settings are retained.

## December 2026 — premium themes and desktop appearance refinements

- Refined Night Sky dark, OLED black and Porcelain light surfaces, with consistent semantic colors, panel layering, native controls and readable accents across all 11 existing color schemes. Preserved Marble, System mode, the original voice sphere and visual-effects preferences.
- Added Athena Hub, a searchable feature launcher with up to four locally saved toolbar shortcuts. Launches existing features instead of adding duplicate services.
- Moved the full GameGuard performance selector and live profile status into the top toolbar, including a direct shortcut to performance settings. The sidebar no longer contains the bulky performance card; all navigation stays visible.
- Refined the familiar unified layout with a rounded desktop workspace, compact navigation, accent-tinted selected states, soft chat bubbles, matching native selectors and a clearer composer. Preserved the existing theme options, voice sphere, Brain, Classic layout and all capabilities.
- The toolbar wraps on smaller displays without hiding the performance selector. No new background animations or model workloads.

## December 2026 — desktop polish and smoother live replies

- Refined existing sidebar, search, toolbar, chat controls and focus states without changing Athena's palette, themes, layout choices, Brain or voice sphere.
- Live answers update independently from source links, tool activity, research, generated images and agent cards. Unchanged sections stay mounted, preserving open cards and reducing repeated DOM parsing.
- Long buffered replies catch up without a lengthy typing backlog; scrolling up pauses auto-follow. Interrupted streams preserve partial answers and no longer trigger success sounds or automatically apply incomplete artifacts.
- Tool and agent status distinguish denied actions, failures and pending jobs from returned results. Minimal effects and GameGuard keep decoration lightweight.

## December 2026 — reliability and response efficiency

- Long Reflex/Cognition conversations use request-local relevant history and exact excerpts instead of an extra model summary. Full saved history remains untouched; Deep mode retains its existing summarization workflow.
- Incomplete or malformed local model responses no longer execute pending tools, silently report completion, or cache unfinished research. The built-in engine adapter validates upstream completion too.
- Per-request tool replay protection prevents duplicate side effects and repeated denied actions. Recognized project tests/builds can run again after a successful source edit. Live permissions and action limits are checked before execution.
- Agent teams remember unsupported thinking options for the rest of a run and preserve evidence from later specialists. Echo inbox keeps notification baselines through temporary failures and discards stale refresh results.
- No interface redesign, additional model downloads, or new background GPU workloads.

## December 2026 — Live specialist workspace

- Specialists can request bounded project source listing, reads, literal search, static Python/JSON syntax checks, numeric calculation and explicit public search snippets. Actual results are fed back to the specialists and Athena.
- Added a live, theme-matched workspace with selectable agent cards, action results and cancellation. One local inference slot and existing approvals remain unchanged.

## December 2026 — Athena agent teams

- Opt-in teams of 2–20 specialists with real local model calls, visible assignments, measured stage durations, results, cancellation and one shared inference slot.
- Athena remains the lead; existing tool permissions and approvals remain in force. Local project excerpts are bounded and sensitive-looking paths are excluded. GameGuard stops protected specialist work.
- Added explicit local past-chat recall, official API documentation research and scoped UI design guidance.
- Kept the existing theme, chat layout, voice sphere, Brain and normal chat behavior. No third-party agent framework or new model download required.

## December 2026 — watch research in Edge from chat

- Explicit watch requests now route straight to visible browsing, even in Reflex. Athena can reuse the previous research question or ask for a topic.
- Requests naming Edge use a separate visible Edge window. If a setting, browser launch or search blocks the request, Athena reports it directly.
- Added chat routing tests and a Windows-only Edge interaction check with local test pages.

## December 2026 — faster research and more reliable answers

- Quick lookups publish completed page reads immediately. Research starts without a separate chat summarization call and skips duplicate queries. Explicit research-to-document requests support Watch browser.
- Browser diagnostics now launch a headless local test with the same browser selection as Research. No external page is needed for the browser check.
- Arithmetic supports percentages and short follow-ups that recheck the previous answer. Ordinary decimal calculations preserve precision until the final result.
- Automatic facts must match user-provided sentences. Recall handles accents and short terms such as PC and VR. Courtesy messages skip the tool catalog.
- Tool failures stay associated with their original arguments. Offline quick lookups cannot request web results.

## December 2026 — reliability and intelligence refinements

- Research avoids blocked/interstitial pages, bounds page reads, checks citation numbers and avoids duplicate retrieved URLs.
- Explicit research-then-document workflows attach actual evidence and provenance; offline work is labeled.
- Automatic memory skips temporary, secret-like and question messages; narrow direct preferences are saved without model inference and updated when corrected.
- Failed tool actions and invalid citations remain visible. On-demand screen questions are local-only.
- Word exports gain clearer headings, margins and lists. Settings → Capabilities → Diagnostics checks engine, live search, browser installation and real temporary Office/PDF exports without recording your screen or microphone.
- Existing appearance, voice orb, models and update behavior are unchanged.


## December 2026 — easier email connections

- Connection questions and address-only follow-ups in email setup bypass the model and contact tools. Athena never needs its own mailbox or forwarding rules.
- Chat shows a direct Connect email accounts action; Echo can open classic Outlook and enable checks for signed-in accounts in one explicit step. Direct Gmail remains available.
- Connected status depends on an actual inbox check. Native Gmail/Microsoft OAuth would require app registrations; existing provider-authenticated accounts and optional Gmail app passwords are currently supported.

## December 2026 — real browser research automation

- Replaced browser mirroring with Playwright controlling installed Chrome or Edge. Real wheel input, visible Google searches, link clicks into new tabs, and rendered evidence retrieval in the dedicated research window.
- Explicit Deep Research defaults to a visible browser; automatic GameGuard/Discord detection no longer suppresses foreground research. Manual protection and offline settings still apply.
- Browser activity reports real interactions. Independent web providers remain fallback only. Added Windows Chromium integration test.

## December 2026 — resilient research, organized sidebar and Echo inboxes

- Independent DuckDuckGo, Bing and Wikipedia web providers, visible search-provider diagnostics and evidence fallback.
- Deep Research opens its browser before planning, visits search pages, scrolls and uses rendered page contents when available. Research activity remains expanded after completion.
- Sidebar tools and performance controls above chat history.
- Echo supports multiple authenticated classic Outlook accounts and optional personal Gmail via Windows Credential Manager, watched-email notifications and read-only inbox briefings.

## December 2026 — visible research and automatic sources

- Automatic factual web lookup in normal chat, with genuine source icons rotating during the answer, and offline fallback.
- Optional Watch Deep Research opens source pages and scrolls in a dedicated browser window, without touching your personal browser or mouse. GameGuard, offline mode and remote-device restrictions are respected.
- Source logos are fetched from actual source origins when available, with local brand or letter fallbacks.

## December 2026 — hybrid research

- Online and Offline Research modes in Settings → Capabilities. Online automatically falls back when the search provider or useful web sources are unavailable.
- Source-specific research notes are saved to Athena's existing library (when enabled) and refreshed on subsequent live research. Offline research also searches indexed documents without loading an embedding model.
- Live sources, dated saved evidence and unsupported model knowledge are clearly distinguished; global Offline mode and Web access settings are respected.

## December 2026 — assistant foundation and help

- Fixed single-element selector errors that could leave a sent message or mode change incomplete. Stream updates now locate the mounted reply and flush the complete response immediately on finish.
- Smoother chat text reveal and a small unobtrusive streaming indicator; respects reduced motion and GameGuard.
- Searchable Help & Guide (45 capabilities), question-mark shortcuts, clickable destinations and unsent example prompts.
- Chat-facing Studio jobs, verified completion/download links, dark and navy-gold PowerPoint themes, assistant status and a pause for new Echo tasks.
- Added regression checks; the existing brain visualization and theme options are unchanged.

## October 2026

- **Smarter ATH-X**: ATH-X is now built on Qwen3-VL 30B, about 4× bigger and much smarter, and still sees pictures. PCs with a 12 GB+ graphics card and 32 GB of memory get a one-click upgrade; the engine fits it on the graphics card with the rest in memory. The 8B brain is now ATH-X Lite.
- **Full code check**: if her engine can't start she answers with Ollama meanwhile (when it's installed); Health check has a new **Graphics card** check and shows her brain by name; screenshots fail with a clear message instead of an error; the engine log no longer grows forever.
- **Engine start-up fixes**: nothing can stop her brain while it's still loading (this caused "the engine stopped while loading her brain", mostly right after a PC restart); opening Athena twice shows the one that's running; she uses the tested engine version, repairs a crashing one, and falls back to the processor if the graphics driver crashes.
- **ATH-X**: Athena's brain has its own name, shown under her replies, in the model menu, in Settings and in Athena's Brain view.
- **Engine download** is more reliable: it uses the newest release that has your PC's file, remembers the lookup, and works even when GitHub's API is busy.
- **Security fixes** from GitHub's code scanning: safer chat and picture file paths, a stricter search link check, no error details sent to the page, faster text matching, and a safety net on the writing canvas.
- **Updates** use the branch's new name, `Athena-Ai`.
- **README** rewritten shorter, with the newer features added.
- **Athena's Brain view**
  - A 3D, Jarvis-style map of her mind in gold and night blue.
  - A see-through energy core with turning layers.
  - Lines coloured by section, with sparks drifting along them.
  - New memories always join the web of links.
  - It pauses while you're in another window or a game.
  - It's centred properly on phones and scaled screens.
- **Athena grows**
  - A library of everything she looks up.
  - Nightly reflection that writes her own lessons.
  - One-click brain upgrades.
- **Athena's own engine**
  - A built-in llama.cpp engine runs her brain, so Ollama isn't needed.
  - One brain model (Qwen3-VL 8B) handles chat, code and pictures.
  - Athena.exe opens her with no command windows.
- **Phone away from home**
  - A Tailscale address that works anywhere.
  - A clear "can't reach your PC" message.

## September 2026

- **Sports research**: scores, stats and pick checks (`/scores`, `/pick`).
- **Reliable picture making** and photo editing.
- **Self-editing** that can change her own UI, like adding a Settings section.
- **Game-safe hotkeys**: the desktop shortcut never pops up during games.
- **New features**: offline mode, emotion tracking, adaptive voice, an auto task manager and live code error checking.
- **Companion personality**: improved, and lessons stay with the personality they were learned in.
- **Read aloud**: more reliable.


