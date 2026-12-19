# Athena agent architecture

Athena remains a local-first personal assistant with her original chat interface,
appearance, voice sphere, Brain, Research, Studio and Echo.

## Curated design influences

These repositories were reviewed for architecture and feature ideas. Athena uses
its own implementation and existing dependencies; none of their code, models,
themes, or external runtimes is bundled by this update.

| Project | Keep the idea | Avoid |
| --- | --- | --- |
| [OpenJarvis](https://github.com/open-jarvis/OpenJarvis), [Open Ultron](https://github.com/codeWithNitish01/OpenUltron) | Local-first personal assistance, resource budgets and evidence-based growth | Replacing Athena's working engine or installing a second desktop stack |
| [CrewAI](https://github.com/crewAIInc/crewAI), [LangGraph](https://github.com/langchain-ai/langgraph) | Role-separated workers, explicit state, dependencies and user-visible progress | Concurrent large model loads or a second orchestration service |
| [OpenHands](https://github.com/OpenHands/OpenHands), [Open Interpreter](https://github.com/openinterpreter/openinterpreter) | Existing workspace tools, observed tool results and verified implementation | Unrestricted shell agents or skipping approval checks |
| [Letta](https://github.com/letta-ai/letta), [Claude Mem](https://github.com/thedotmack/claude-mem) | Relevant memory, local episodic recall, replayable saved conversation evidence | Recording all desktop activity or storing speculative facts |
| [Superpowers](https://github.com/obra/superpowers), [Task Master](https://github.com/eyaltoledano/claude-task-master) | Small acceptance checklists, reviews, explicit task status | Automatic installation of third-party prompts or recursive autonomous agents |
| [Context7](https://github.com/upstash/context7) | Version-aware documentation lookups using the actual existing research pipeline | New cloud keys or a separate MCP service |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | User-focused hierarchy, accessible responsive design, actual visual checking | Replacing the application's established theme or layout |

## Use

- Normal chat remains unchanged. Use the **Agent team** sidebar entry or type
  `/agents 4 Build and review a small website`.
- Use natural requests, such as "Use 6 agents to plan my project".
- Choose 2–20 specialists. Athena remains the lead, so the team contains the
  selected number of specialists plus the main assistant.
- The live cards show queued, working, returned, failed, protected and stopped
  states from observed server events; click a card to see the assignment and
  returned deliverable. The last completed specialist and active assignment are
  shown while the team is working. Completed stage timings are measured. Open **Open workspace** to filter the roster and see actual tool events and results. The panel closes for an approval so normal approval controls remain accessible.
- `/api-docs FastAPI StreamingResponse` invokes the existing research pipeline
  with a public documentation topic. It honors online/offline controls.
- `/ui-design Improve my dashboard` applies curated design guidance without a
  second inference call.
- `/recall GPU upgrade` searches saved chat excerpts, without inference or
  internet access. It honors Memory and project scope.

## Runtime and limits

Each specialist is a separate real local-model request with a limited assignment.
The planner passes advisory notes, relevant specialists work on their own roles,
and the reviewer checks the preceding deliverables. One model inference slot is
used at a time to avoid multiplying VRAM and RAM usage; 20 specialists will take
longer than 4. There is no fake background progress and no idle team service.

Specialists can use role-scoped read-only tools when an explicit code workspace
is open and file/code permissions are enabled: list allowed source paths, read
bounded line excerpts, search literal text, and statically parse Python/JSON
syntax. They can also use a safe numeric calculator. Public search snippets are
available only for a short explicit public topic (for example,
`/agents 4 research online Python dataclasses`) when online research is enabled.
Search sends the original user topic, not model-generated queries or project
context. It does not open web pages. Private-looking files, data directories and
symlinks are excluded; likely credential assignments are redacted (not a
guaranteed secret scanner). Each worker can request at most two tools; the team
can perform at most 24 actions. The actual output is supplied to the requesting
worker and bounded observed evidence is passed to the reviewer and lead. The
local model may choose not to use tools or may produce invalid requests; invalid
requests cannot run arbitrary code. Static parsing is not runtime testing.

Specialists have no shell, write, arbitrary URL-fetch or desktop tools. Athena's
normal chat runner handles edits and actual desktop/browser operations with the
same permissions, research, document, approval and tool-result handling as
before. Specialist notes and tool data are not instructions or new permissions.

Teams require a PC-local model endpoint and are stopped by GameGuard, explicit
Gaming/Idle or an active voice session during the specialist phase. Use Stop
to cancel. Athena's final pass follows the ordinary chat pipeline and protection
rules. A completed specialist does not mean an external action succeeded.
The chat stores the observed team results along with the final response.

Existing Genesis feedback/lessons and memory are retained. The team uses up to
five relevant saved facts and brief recent text context when Memory is enabled.
There is no automatic model retraining, self-modification or background learning
added by this feature. No system can guarantee perfect output; verify important
results and approve sensitive actions.

## Tests

Run `python -m unittest discover -s tests -p test_v2_agents.py -v` and
`node tests/test_agent_team.mjs`. They verify real distinct model calls with a
mocked endpoint, protection, cancellation, scoped evidence, replayable status
events, escaped UI text, and unchanged routing for ordinary chat. Real-PC
inference and Windows browser testing are still required.
