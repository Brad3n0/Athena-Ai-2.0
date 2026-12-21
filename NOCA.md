# NVIDIA NOCA browser controller in Athena

Athena uses the real NVIDIA-Labs Open Computer Agent browser controller as the preferred controller for watched browser sessions on Windows. Setup downloads and installs the pinned upstream controller into a separate Python environment automatically. No model change is required. The controller starts only for active browser work and stops with the disposable browser. A verified tab is required before any NOCA action.

The current integration delegates page navigation, tab observation/selection and scrolling to NOCA. Athena retains its Playwright browser owner and precise visible link clicks, the colored cursor and viewport preview, public-source request restrictions, and Stop/GameGuard controls. It does not install NOCA's desktop or terminal controller, use personal browser profiles, or start a second language model. If NOCA cannot connect, Athena reports recovery-browser use; an uncertain NOCA action is not silently repeated.

## Update and verify

1. Quit Athena from the Windows tray, then run `update.bat`.
2. Run `start.bat`. The first launch after this update prepares the separate NOCA environment; this needs an internet connection, Git and Python 3.12 (recommended).
3. In Athena, use online/visible research and try `/agents 3 explore YouTube`. Open the workspace if needed. The activity log should show **NOCA navigation** and **NOCA scroll** when the new controller actually runs.
4. If the log reports recovery browser, NOCA did not start or its tab connection could not be verified. To retry installation, quit Athena and run `.venv\Scripts\python.exe setup_windows.py --repair-noca` in its folder, then restart.

NOCA uses a short-lived loopback HTTPS controller, encrypted transport with a locally trusted per-session certificate, a random bearer token, and an ephemeral isolated Chromium profile. It is not a new model and does not require a second GPU inference process.

The protocol/lifecycle tests and a Windows Chromium integration test are in `tests/test_noca_browser.py`. The Windows GitHub workflow installs the actual pinned controller and checks real navigation and scroll, not just the recovery path.

Upstream: [NVIDIA NOCA](https://github.com/NVIDIA/NOCA) · [browser controller documentation](https://docs.nvidia.com/noca/docs/how-it-works/controllers/browser).

## Agent browser tools

Try `/agents 4 browse Roblox to find a game`, `/agents 3 search YouTube for PC building tutorials`, or `/agents 3 browse the web for graphics card reviews`. Explicit browsing tasks open real browser lanes directly, without asking the language model to decide whether it can browse. Public research specialists can also request the scoped `browse_public_tab` tool when Watch Browser and online access are enabled. Results include observed titles, source URLs and page descriptions, with honest reporting when a result could not be opened.

To verify the actual NOCA controller on Windows (not just the fallback), quit Athena and open Command Prompt in its folder:

```bat
set ATHENA_REQUIRE_NOCA_TEST=1
.venv\Scripts\python.exe -m unittest discover -s tests -p "test_noca_browser.py" -v
```

Look for `test_managed_controller_drives_real_browser ... ok`. That test uses a real isolated browser and deterministic page fixture, verifies NOCA navigation and viewport movement, then confirms controller shutdown. A skipped integration test is not a pass.

Watched browsing uses real Chromium viewport frames (up to 12 per second) when supported, smooth pointer paths, and smaller verified NOCA scroll gestures; a slow controller uses shorter single moves instead of multiplying requests. If live viewport streaming is unavailable, bounded JPEG screenshots remain available. NOCA still owns navigation and scrolling; no extra model or personal browser profile is used.

## Parallel browser teams

For an explicit browser team such as `/agents 4 explore YouTube`, each active specialist owns an isolated browser and its real cursor. Open the Agent Workspace and select All agents to watch separate live viewport tiles; select a specialist to enlarge its browser. Two, three, or four selected specialists can browse simultaneously; larger teams run in waves of up to four to protect PC resources. Normal research retains its single visible desktop browser. If an external single NOCA endpoint is configured, tasks remain serial rather than sharing the controller concurrently.

Each live lane has its own cursor color, faster real pointer movements, and a bounded preview stream (up to 10 frames per second). Each uses a dedicated browser and controller only while working, not a second language model. Stop or GameGuard closes the temporary sessions. The tiles show actual browser viewport frames; they are not multiple Windows system cursors.

The chat and workspace both show the agent grid. The workspace's **All browsers** button restores the grid from a selected specialist. Each active cursor position is reported from successful real browser mouse input independently of viewport frames, so multiple cursors remain visible even if one lane's screenshots are delayed. On successful completion, the open workspace retains the last observed images for inspection until closed; those images are never saved in chats. A failed or waiting lane is labeled instead of pretending to browse.

Each viewport has a normal colored pointer labeled Agent 1, Agent 2, and so on. Click a tile (or focus it and press Enter or Space) for its enlarged live view; use Back to all browsers to return to the full team. The selected browser continues navigating while its view is enlarged.

Browser teams now use distinct discovery strategies: focused scan, deeper discovery, comparing actual rendered alternatives, and fresh perspective. General exploration rotates public topics between runs, while specific search topics remain intact; public web specialists can start on different supported search engines. Result selection considers observed titles, relevance, the agent's strategy and recently observed identities. The bounded rotation memory exists only while Athena runs and is not saved as personal browsing history. Agents never click the same claimed listing in a team; recently seen relevant listings can still be used if there are no suitable new options. These are purposeful browsing behaviors, not simulated human input or site-detection avoidance.
