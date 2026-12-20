# ✦ Athena AI 2.0

**Your personal AI assistant, built to learn, help and run locally on your PC.**

Athena is a JARVIS-inspired assistant that can chat, talk, help with school and work, control your computer, and assist with coding. She remembers your preferences and learns from feedback over time.

Designed for privacy, everyday productivity and gaming.

## Main features

| Feature | What it does |
| --- | --- |
| **ATH-X** | Local AI for conversations, reasoning, coding and image understanding. |
| **Genesis** | Learns from your feedback, remembers lessons and tracks her progress. |
| **Atlas** | Finds useful programming resources, technical guides and reference links. |
| **GameGuard** | Reduces background activity and frees unused model memory while gaming. |
| **Echo** | Scheduled reminders, tasks, connected inbox monitoring and daily briefings. |
| **Studio** | Creates Word, PowerPoint, Excel and PDF files. |
| **Agent team** | Run 2–20 local specialists on demand; watch actual scoped tools, assignments and results in a live workspace. |
| **Superpowers** | Helps plan, debug, test and review code. |
| **Voice assistant** | Talk naturally, use "Hey Athena" and open the voice orb. |
| **PC control** | Open apps, manage windows, find files and run routines. |
| **Study Center** | Create flashcards, quizzes, study guides and learning paths. |
| **Hybrid research** | Live web research with clickable sources and automatic offline fallback to saved knowledge and indexed documents. |

## What makes Athena different?

- **Local AI:** The main AI models run on your computer. Many features work offline after setup.
- **Personalized learning:** Memory, lessons and nightly reflections help Athena improve her responses without retraining the AI model.
- **Knowledge discovery:** Atlas indexes curated resources from [Awesome](https://github.com/sindresorhus/awesome) and [The Book of Secret Knowledge](https://github.com/trimstray/the-book-of-secret-knowledge).
- **Gaming-friendly:** Adaptive performance modes and GameGuard limit background work. Active AI requests can still use CPU, RAM and GPU resources.
- **Your choice:** Customize her appearance, personality, AI model, voice and response length.

## Things you can ask Athena

- "Hey Athena, open Discord."
- "Create a PowerPoint about the evolution of GPUs."
- "Help me study for my biology exam."
- "Search Atlas for Python resources."
- "Build a simple game and test the code."
- "Use 4 agents to build and review a website."
- "/api-docs FastAPI StreamingResponse"
- "/recall GPU upgrade"
- "Remember that I prefer shorter answers."

## Installation

### Windows

1. Install [Python 3.10 or newer](https://www.python.org/downloads/) and select **Add Python to PATH**. Python 3.12 is recommended.
2. Click **Code → Download ZIP** on GitHub, then extract the folder.
3. Double-click **start.bat** and complete the initial setup.
4. Once installed, open **Athena.exe** or use the launcher.

The first setup requires internet access to download dependencies and a local AI model. Standard Windows voice setup is included. Linux and macOS users can see the [detailed guide](README-DETAILED.md); desktop-control features are primarily for Windows.

### System requirements

| | Minimum | Recommended |
| --- | --- | --- |
| OS | Windows 10 (64-bit) | Windows 11 |
| CPU | 4 cores | 6–8 cores |
| RAM | 16 GB | 32 GB |
| GPU memory | 8 GB VRAM | 12–16 GB VRAM |
| Storage | 15 GB free | 40 GB free on SSD |

These are approximate targets. AMD and NVIDIA GPUs are supported by the built-in Windows engine. CPU-only inference is slower. ATH-X Lite (8B) is the default built-in brain; larger models need more memory and storage.

## Getting started

- **Brain:** View your memories, lessons and Genesis progress.
- **Atlas:** Open Brain → Vitals → Atlas → Refresh sources to build the local resource index.
- **Agent team:** Choose Agent team from the sidebar, or type `/agents 4 task`. Specialists run in turn on one installed local model. When a project is open they can list/read/search permitted source files and check Python/JSON syntax; they can calculate and search an explicitly provided public topic (e.g. `/agents 4 research online Python dataclasses`). Athena handles changes and approvals. Select **Open workspace** to watch actions, filter specialists and inspect results. Larger teams take longer; GameGuard protects gaming and idle sessions.
- **Voice:** Open Settings → Voice to enable "Hey Athena."
- **Performance:** Choose Auto, Gaming, Productivity or Idle from the top toolbar (or the Classic layout controls). Open **Performance → GameGuard → Measure resources** for a one-shot CPU/RAM sample; GPU adapter sampling is skipped during protection. Athena process figures cover the server and visible descendants, not necessarily external model services or the desktop browser.
- **Watch in Edge:** In regular chat, type “Research UNO Splash in Edge” or “Let me watch you do the research on Edge” after a factual question. Athena uses a separate visible Microsoft Edge window on the local PC. If the topic is unclear, type it when asked. Explicit watch requests stop with an explanation if visible browsing is unavailable. They do not silently switch to a background search.
- **Research:** Choose Online or Offline in Settings → Capabilities → Research mode, then use Research in chat. Online refreshes source notes on demand; Offline mode and disabled Web access always take priority. Ordinary factual questions also use a lightweight automatic web lookup with rotating source icons (toggle Automatic web lookup). Online tries DuckDuckGo, then independent Bing and Wikipedia results if needed. Deep Research opens a real Edge/Chrome window by default, searches Google (then Bing or DuckDuckGo if needed), scrolls search results, clicks links into new tabs, and reads rendered page text. It uses independent HTTP providers only if the visible browser cannot retrieve sources. Choose Background research in Settings → Capabilities → Deep Research browser to hide the browser. Explicit Gaming/Idle/manual protection and offline settings still pause visible browsing.
- **Reliability:** Ordinary long chats use task-relevant context without a separate model summary. Pending tools are discarded if a model response is interrupted. Duplicate actions and retries of declined actions are blocked within a request; use a new explicit request when you intentionally want to repeat an action. Model accuracy and real PC performance still depend on the installed model and hardware.
- **Updates:** Open Settings → Privacy & system → Updates, or run `update.bat`.

## Development status

Athena is actively being developed. Some features, including Windows voice activation, document exports, the latest interface changes and gaming performance, still need real-PC testing. Atlas stores reference links rather than entire websites, and Genesis does not automatically retrain models or rewrite its own code.

**Email:** Ask “How do I connect my emails?” to open the connected accounts panel, or open Echo → Connected email accounts. Athena does not need its own email address, and contacts are not connected accounts. Click Connect signed-in Outlook accounts to open classic Outlook and enable read-only inbox checks; sign in there and refresh Echo. Microsoft 365/school and other accounts can be added to classic Outlook first; Athena uses its signed-in profile. Optional personal Gmail connects using a Google app password stored in Windows Credential Manager (not settings or chat); Google prefers OAuth when available, and app passwords are not OAuth-scoped. Echo reads unread headers only and never marks messages read or sends mail.

Live web research, updates and connected online services require internet access. Offline research uses local evidence and model knowledge, which may be outdated. Supported sensitive PC actions and self-edits retain approval controls.

Found a bug or have an idea? Please share it through the repository's available feedback channels.

## Documentation

- [Detailed features and setup guide](README-DETAILED.md)
- [Athena 2.0 development roadmap](docs/ATHENA-2.0.md)
- [Agent architecture and project influences](docs/AGENT-ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE)

---

© 2026 Brad3n0. All rights reserved. See the [license](LICENSE) for usage terms.
