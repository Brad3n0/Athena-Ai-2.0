# NVIDIA NOCA browser controller in Athena

Athena uses the real NVIDIA-Labs Open Computer Agent browser controller as the preferred controller for watched browser sessions on Windows. Setup downloads and installs the pinned upstream controller into a separate Python environment automatically. No model change is required. The controller starts only for active browser work and stops with the disposable browser. A verified tab is required before any NOCA action.

The current integration delegates page navigation, tab observation/selection and scrolling to NOCA. Athena retains its Playwright browser owner and precise visible link clicks, the gold cursor and viewport preview, public-source request restrictions, and Stop/GameGuard controls. It does not install NOCA's desktop or terminal controller, use personal browser profiles, or start a second language model. If NOCA cannot connect, Athena reports recovery-browser use; an uncertain NOCA action is not silently repeated.

## Update and verify

1. Quit Athena from the Windows tray, then run `update.bat`.
2. Run `start.bat`. The first launch after this update prepares the separate NOCA environment; this needs an internet connection, Git and Python 3.12 (recommended).
3. In Athena, use online/visible research and try `/agents 3 explore YouTube`. Open the workspace if needed. The activity log should show **NOCA navigation** and **NOCA scroll** when the new controller actually runs.
4. If the log reports recovery browser, NOCA did not start or its tab connection could not be verified. To retry installation, quit Athena and run `.venv\Scripts\python.exe setup_windows.py --repair-noca` in its folder, then restart.

NOCA uses a short-lived loopback HTTPS controller, encrypted transport with a locally trusted per-session certificate, a random bearer token, and an ephemeral isolated Chromium profile. It is not a new model and does not require a second GPU inference process.

The protocol/lifecycle tests and a Windows Chromium integration test are in `tests/test_noca_browser.py`. The Windows GitHub workflow installs the actual pinned controller and checks real navigation and scroll, not just the recovery path.

Upstream: [NVIDIA NOCA](https://github.com/NVIDIA/NOCA) · [browser controller documentation](https://docs.nvidia.com/noca/docs/how-it-works/controllers/browser).
