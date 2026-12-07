# Athena AI 2.0 development roadmap

## Current state
The original 130-file application was imported as an exact baseline. GameGuard, Echo and Studio have standalone starter modules and unit tests. They are not connected to the server or interface yet. Do not assume GameGuard is actively protecting games until integration and hardware tests are complete.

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
