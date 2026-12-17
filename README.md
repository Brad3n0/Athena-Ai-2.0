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
- **Voice:** Open Settings → Voice to enable "Hey Athena."
- **Performance:** Choose Auto, Gaming, Productivity or Idle from the sidebar.
- **Research:** Choose Online or Offline in Settings → Capabilities → Research mode, then use Research in chat. Online refreshes source notes on demand; Offline mode and disabled Web access always take priority. Ordinary factual questions also use a lightweight automatic web lookup with rotating source icons (toggle Automatic web lookup). Online tries DuckDuckGo, then independent Bing and Wikipedia results if needed. Deep Research opens a real Edge/Chrome window by default, searches Google (then Bing or DuckDuckGo if needed), scrolls search results, clicks links into new tabs, and reads rendered page text. It uses independent HTTP providers only if the visible browser cannot retrieve sources. Choose Background research in Settings → Capabilities → Deep Research browser to hide the browser. Explicit Gaming/Idle/manual protection and offline settings still pause visible browsing.
- **Updates:** Open Settings → Privacy & system → Updates, or run `update.bat`.

## Development status

Athena is actively being developed. Some features, including Windows voice activation, document exports, the latest interface changes and gaming performance, still need real-PC testing. Atlas stores reference links rather than entire websites, and Genesis does not automatically retrain models or rewrite its own code.

**Email:** Ask “How do I connect my emails?” to open Echo's connected accounts panel. Athena never needs its own email address. Use Connect Google or Connect Microsoft to sign in with the provider's real browser consent screen. These buttons require a one-time Athena developer registration (below); no Outlook installation or account password is required for OAuth. Classic Outlook and personal Gmail app passwords remain optional legacy methods.

**One-time OAuth registration (app developer only):**

- **Google:** Create a project in [Google Cloud Console](https://console.cloud.google.com/), enable Gmail API, configure the OAuth consent screen and add yourself as a test user when appropriate. Add the `https://www.googleapis.com/auth/gmail.metadata` scope. Make an OAuth client of type **Desktop app** and download its JSON. Import it in Echo → Connected email accounts → Developer setup. Google test-mode refresh tokens for Gmail may expire after seven days; broader distribution may require restricted-scope verification.
- **Microsoft:** In [Microsoft Entra](https://entra.microsoft.com/), register Athena as an app supporting organizational and personal accounts. In Authentication configure Mobile and desktop applications with `http://localhost` redirect. Use delegated Graph permissions **Mail.ReadBasic** and **User.Read**; the sign-in flow requests offline access for refresh tokens. Enter the Application (client) ID in Echo Developer setup; do not create or share a client secret. School administrators may restrict consent.
- After registration, click the provider button, choose your account and approve consent. Echo obtains the actual mailbox address and stores refresh tokens and registration data encrypted locally with per-user Windows DPAPI. Only unread subject/sender/date metadata is requested; no message bodies, send, delete, or write access. Disconnect removes local access; revoke the app in provider security settings if desired.

Live web research, updates and connected online services require internet access. Offline research uses local evidence and model knowledge, which may be outdated. Supported sensitive PC actions and self-edits retain approval controls.

Found a bug or have an idea? Please share it through the repository's available feedback channels.

## Documentation

- [Detailed features and setup guide](README-DETAILED.md)
- [Athena 2.0 development roadmap](docs/ATHENA-2.0.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE)

---

© 2026 Brad3n0. All rights reserved. See the [license](LICENSE) for usage terms.
