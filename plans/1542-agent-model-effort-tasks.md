# Agent Model and Effort Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Choose the webapp agent's model and effort per conversation, and
record effort in the token log.

**Architecture:** The three log readers in `core/tokens/` report effort, so
every writer records it. Each adapter offers its agent's own model list and
applies a choice that `Session` checks against that list. One new stream
event, `models`, carries the list, the choice and the reported model.

**Tech Stack:** Python 3 and FastAPI; Vue 3, Pinia and vitest.

**Spec:** [1542-agent-model-effort.md](1542-agent-model-effort.md)

## Global Constraints

- One issue (#1542), one PR, MINOR version 9.31.0. #1533 holds 9.29.0 and
  #1540 holds 9.30.0; take the next free MINOR if they have not merged.
- No model name or effort level is written in the code. Fakes use invented
  names (`model-a`, `model-b`).
- With nothing chosen, each agent gets exactly the arguments it gets today.
- Copy: "Agent's own setting", "not recorded", "To change these, start a new
  conversation.", "You chose X. The agent is using Y."
- The picker loads on first open; initial JS stays within `npm run size`.
- Comments only for critical constraints, and none in tests.

## Review Focus

1. The saved choice is no longer offered after an agent update: the prompt
   is refused once, the page drops the choice, and the next send works.
   (Tasks 2 and 6)
2. The first prompt arrives before Claude Code's list does: it waits for the
   list and is not refused. (Task 3)
3. The agent never sends a list: a prompt with no choice still runs. (Task 2)
4. A subagent runs on another model: no mismatch notice. (Tasks 3 to 5)
5. A log line from before this change, or an effort that is not text, still
   reads. (Task 1)

---

### Task 1: Effort in the token log

**Files:** Modify `chitragupta/core/tokens/{_usage,_claude,_codex,_opencode,__init__,_mark,_run_mark,_attribute,_show}.py`,
`frontend/src/tokens/TokensPanel.vue`, `docs/CLI.md`. Test
`tests/core/tokens/test_{readers,mark,run_mark,log,show}.py`,
`tests/cli/draft/test_tokens_cli.py`, `frontend/tests/tokens-draft.test.ts`.

**Interfaces:** Produces `Reading(usage, model, effort: str | None = None)`,
log key `"effort"`, and `TokensRow["effort"]: str | None` (set only for
`--by session`).

- [ ] Failing tests: each reader returns the last main-agent effort. Claude
  Code ignores subagent rows; Codex reads `turn_context.effort`; OpenCode
  reads `variant` and gives `None` for `default`.
- [ ] Failing tests: `tokens mark`, `mark_run` and `checkpoint` each write
  `effort`; a line without the key, or with a number there, reads as `None`.
- [ ] Failing tests: `--by session` prints
  `ended | harness | model | effort | skills`, with `not recorded` for `None`.
- [ ] Implement, regenerate schemas, run the tests, commit.

### Task 2: The choice in the session and its routes

**Files:** Modify `chitragupta/webapp/agent/{adapter,events,session,_session_kit,routes}.py`.
Test `tests/webapp/agent/test_session.py`, `test_agent_routes.py`.

**Interfaces:** Produces, in `events.py`:

```python
class ModelOption(TypedDict):
    id: str
    name: str
    resolved: str | None
    efforts: list[str]

class Choice(TypedDict):
    model: str | None
    effort: str | None

class ModelsEvent(TypedDict):
    kind: Literal["models"]
    seq: int
    agent: str | None
    options: list[ModelOption]
    choice: Choice
    fixed: bool
    running: str | None
```

In `adapter.py`: `Reported(model: str)` joins `Item`, and `Adapter` gains
`async def models(self) -> list[ModelOption]` (waits for the list, at most
10 s; `[]` when there is none) and `async def choose(self, choice: Choice) -> None`.
`Session.prompt(text: str, choice: Choice = NONE) -> int`.

- [ ] Failing tests for `prompt`: a listed pair reaches `adapter.choose`
  before `adapter.send`; no choice never calls `choose` or `models`.
- [ ] Failing tests for refusals: `NotListed` (422) for an unlisted model, an
  effort its model lacks, or an effort with no model; `ChoiceFixed` (409) for
  a different choice when `turn > 0`; the same choice again is accepted. A
  refusal leaves `running` false and the turn count unchanged.
- [ ] Failing tests for the event: sent on attach once the list is known, on
  the first prompt with `fixed: true`, and when `Reported` changes `running`.
  It is never kept in the replay buffer. `renew` sets `fixed` to false.
- [ ] Implement, with `PromptBody` gaining `model` and `effort` (each at most
  200 characters); regenerate schemas, run the tests, commit.

### Task 3: Claude Code

**Files:** Modify `claude.py`, `_claude_messages.py`, `tests/webapp/agent/fake_claude.py`.
Test `test_claude_adapter.py`, `test_claude_messages.py`.

**Interfaces:** Consumes Task 2's types.

- [ ] Failing tests: `models()` maps `value`, `displayName`, `resolvedModel`
  and `supportedEffortLevels` from the `initialize` reply, and waits when the
  reply is late.
- [ ] Failing tests: after `choose`, argv ends with `--model M --effort E`;
  the restart yields no error item; a resumed conversation keeps `--resume`;
  a restart after a crash passes both again.
- [ ] Failing tests: a main-agent `assistant` message yields `Reported`; a
  subagent's, or `<synthetic>`, does not.
- [ ] Implement, run the tests, commit.

### Task 4: Codex

**Files:** Modify `codex.py`, `_codex_messages.py`, `tests/webapp/agent/fake_codex.py`.
Test `test_codex_adapter.py`, `test_codex_messages.py`.

- [ ] Failing tests: `models()` reads every page of `model/list`, and gives
  `[]` when the call is refused.
- [ ] Failing tests: every `turn/start` carries `model` and `effort` once
  chosen, and neither key when nothing is.
- [ ] Failing tests: the thread-start answer's `model`, and `model/rerouted`
  for the session's own thread, yield `Reported`; a child thread's does not.
  (Codex 0.173.0 sends no `thread/settings/updated` for a turn's choice.)
- [ ] Implement, run the tests, commit.

### Task 5: OpenCode

**Files:** Modify `opencode.py`, `_opencode_messages.py`, `tests/webapp/agent/fake_opencode.py`.
Test `test_opencode_adapter.py`, `test_opencode_messages.py`.

- [ ] Failing tests: `models()` lists `provider/model` ids from
  `GET /config/providers`, with `variants` as efforts. A model id that itself
  holds a `/` splits at the first one only.
- [ ] Failing tests: every `prompt_async` body carries `model` and `variant`
  once chosen, and neither key when nothing is.
- [ ] Failing tests: the session's own assistant message yields `Reported`; a
  child session's does not.
- [ ] Implement, run the tests, commit.

### Task 6: The control beside Send

**Files:** Create `frontend/src/agent/ModelControl.vue`, `ModelPicker.vue`
(loaded on first open), `modelChoice.ts`. Modify `PromptBox.vue`,
`stores/agent.ts`, `api/agent.ts`, `agent/reduce.ts`, `agent/tab.ts`. Test
`frontend/tests/agent-model.test.ts`, `agent-store.test.ts`.

**Interfaces:** Consumes `ModelsEvent`. `sendPrompt(tab, text, choice)`.

- [ ] Failing tests: the four states in the approved wireframe; Effort hidden
  for a model with no levels; changing the model clears an effort it lacks.
- [ ] Failing tests: the choice survives a reload and a new conversation, is
  sent with every prompt, and is dropped after a 422 with the notice shown.
- [ ] Failing test: the notice compares `running` with `resolved ?? id`.
- [ ] Implement, run `npm run lint`, `typecheck`, `test`, `size`, commit.

### Task 7: Real agents, docs and release

**Files:** Modify the webapp docs, `docs/HARNESS.md`, `docs/MIGRATION.md`,
`docs/FEATURES.md`, `pyproject.toml`.

- [ ] In the real webapp, run two model and effort pairs per agent, on the
  first prompt, after killing the agent process and after a reload. Codex
  needs a login, or the recording stand-in server.
- [ ] Document the control and the Effort column; bump to 9.31.0.
- [ ] `bash scripts/check_local.sh`, then the PR with `Closes #1542`.
- [ ] Merge when CI is green. Tag the release only after the owner says so.
