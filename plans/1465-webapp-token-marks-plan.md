# Webapp agent runs mark their draft: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** at the end of each webapp agent turn with a draft bound, append a
`mark` line naming that draft to `content/tokens.jsonl`, unless a skill already
marked the turn.

**Architecture:** a core function `tokens.mark_run` looks up the named harness
session in a given environment and appends the mark. Each webapp adapter exposes
the environment it gave its harness. `Session` records the log's size at each
prompt and, at turn end, submits `mark_run` to the core executor in the
background.

**Tech Stack:** Python 3.13, asyncio, pytest, FastAPI webapp.

**Spec:**
[plans/1465-webapp-token-marks-design.md](1465-webapp-token-marks-design.md)

## Global Constraints

- No new HTTP route. `draft tokens mark` (CLI and its `build_tokens_mark`) is
  unchanged.
- A mark line has the exact shape `build_tokens_mark` writes, with `"skill":
  None`.
- The webapp's mark never blocks, delays or fails a turn; a failure is logged at
  WARNING on `chitragupta.webapp.agent.session` and dropped.
- Core work runs on the one core executor (`Sessions.run`), except
  `tokens.log_size()`, which is one `os.stat` run inline at prompt time so it
  cannot be queued behind other reads.
- Line and branch coverage stays at 100%. No comments in tests; comments in code
  only for critical constraints.
- No citekey anywhere in fixtures.
- One MINOR bump: 9.16.1 → 9.17.0 in `pyproject.toml` and `uv.lock`. Merge on
  green CI; no release without the owner's say-so.
- Before running tests in this worktree: `cp config.toml.example config.toml`.

## Review Focus

1. **Codex/OpenCode under the webapp's own home:** a mark for a Codex run must
   find the rollout under the webapp's `CODEX_HOME`, and an OpenCode mark the DB
   under the webapp's `XDG_DATA_HOME`. Pinned in Task 2.
2. **Hook-less harness, many turns:** turn 1's webapp mark must not suppress
   turn 2's. Pinned in Task 1 (`after` offset) and Task 3.
3. **No session id yet / no draft bound:** nothing is submitted. Pinned in Task
   3.
4. **Tab closed while a mark is in flight:** `close()` waits for it, so the
   server stops cleanly. Pinned in Task 3.
5. **Log missing or truncated since the turn started** (`after` > file size):
   treated as "no mark since", and the mark is written. Pinned in Task 1.

---

### Task 1: Core `mark_run` and `log_size`

**Files:**

- Modify: `chitragupta/core/tokens/_session.py` (`named` takes `environ`)
- Modify: `chitragupta/core/tokens/__init__.py` (`checkpoint` passes
  `os.environ`; export `mark_run`, `log_size`)
- Modify: `chitragupta/core/tokens/_log.py` (add `size`, `marked_since`)
- Create: `chitragupta/core/tokens/_run_mark.py`
- Test: `tests/core/tokens/test_run_mark.py`, `tests/core/tokens/test_log.py`,
  `tests/core/tokens/test_session.py`

**Interfaces:**

- Produces:
  - `_session.named(harness: str, session_id: str, transcript: str | None, root:
    Path, environ: Mapping[str, str]) -> Session | None`
  - `_log.size(target: Path | None = None) -> int`: the file's size, 0 if it
    does not exist.
  - `_log.marked_since(harness: str, session: str, after: int, target: Path |
    None = None) -> bool`: True when a line at byte offset ≥ `after` is `kind ==
    "mark"` for that harness and session. If `after` exceeds the file size, read
    from 0. Unparseable lines are skipped.
  - `tokens.log_size() -> int` (= `_log.size()`)
  - `tokens.mark_run(harness: str, session_id: str, draft: str, environ:
    Mapping[str, str], root: Path, after: int) -> bool`: `harness` is a
    token-log name (`claude-code`, `codex`, `opencode`); `draft` is
    project-relative (`content/drafts/a.md`). Returns False without writing when
    `marked_since(...)` is true or `named(...)` is None. Otherwise appends
    `{"kind": "mark", "harness", "session", "model", "draft": _under_drafts(root
    / draft), "skill": None, "usage"}` and returns True. Errors propagate (the
    webapp catches them).

- [ ] **Step 1: Write the failing tests**

`test_log.py`: `test_size_is_zero_without_a_log`;
`test_marked_since_sees_only_lines_after_the_offset` (a mark for
`("codex","t1")` before the offset → False; one after → True);
`test_marked_since_ignores_other_sessions_and_checkpoints`;
`test_marked_since_reads_from_the_start_when_the_log_shrank` (`after=10_000` on
a short file containing a matching mark → True).

`test_session.py`:
`test_named_finds_a_codex_rollout_under_the_given_codex_home`, where
`environ={"CODEX_HOME": str(tmp/"webapp-home")}` differs from `os.environ` and
the rollout exists only there.

`test_run_mark.py` (reuse `test_mark.py`'s `_transcript` fixture pattern with
`CLAUDE_CONFIG_DIR` in the passed environ):

- `test_a_run_is_marked_with_its_draft_and_no_skill`: returns True; last line
  has `kind=="mark"`, `draft=="a.md"`, `skill is None`,
  `harness=="claude-code"`.
- `test_a_run_a_skill_already_marked_is_not_marked_again`: append a skill mark
  for the same session after `after` → returns False, line count unchanged.
- `test_an_earlier_turns_mark_does_not_stop_this_one`: the mark sits before
  `after` → True.
- `test_an_unknown_session_writes_nothing`: returns False.

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest tests/core/tokens -q`
Expected: failures naming `mark_run`, `log_size`, `size`, `marked_since`, and
`named()` taking no `environ`.

- [ ] **Step 3: Implement**

`named` uses the passed `environ` in place of `os.environ`. `checkpoint` passes
`os.environ`. `marked_since` opens in binary, seeks to `after` (or 0 if past
EOF) and parses each line. Move `_under_drafts` from `_mark.py` into
`_run_mark.py` and import it back into `_mark.py`, so both share one copy.

- [ ] **Step 4: Run them and see them pass**

Run: `python -m pytest tests/core/tokens tests/test_hook_modules.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**: `Add a core mark for a named session, skipped when the
      turn was already marked (#1465)`

### Task 2: Each adapter says what environment its harness runs in

**Files:**

- Modify: `chitragupta/webapp/agent/adapter.py` (`Adapter` protocol:
  `environment` property)
- Modify: `chitragupta/webapp/agent/claude.py`, `codex.py`, `opencode.py`
- Test: `tests/webapp/agent/test_claude_adapter.py`, `test_codex_adapter.py`,
  `test_opencode_adapter.py`; update fakes in
  `tests/webapp/agent/test_session.py` (`Scripted`) and any other `Adapter`
  fakes that `pyright`/tests flag

**Interfaces:**

- Produces: `Adapter.environment -> Mapping[str, str]` (property).
  - Claude: `os.environ`.
  - Codex: `{**os.environ, "CODEX_HOME": str(self._home)}`. Use the same mapping
    in `start` for the subprocess `env` (plus the scope `VARIABLE`), so the two
    cannot drift.
  - OpenCode: `opencode_home.environment(self._home, os.environ)` once `_home`
    is prepared, else `os.environ`.

- [ ] **Step 1: Write the failing tests**: one per adapter.
      `test_codex_environment_names_the_webapps_codex_home` asserts
      `adapter.environment["CODEX_HOME"] == str(home)`.
      `test_opencode_environment_names_the_webapps_data_home` asserts
      `["XDG_DATA_HOME"] == str(opencode_home.data_home(home))` after start.
      `test_claude_environment_is_the_servers`.
- [ ] **Step 2: Run and see them fail**: `python -m pytest
      tests/webapp/agent/test_claude_adapter.py
      tests/webapp/agent/test_codex_adapter.py
      tests/webapp/agent/test_opencode_adapter.py -q`, which fails with
      `AttributeError: environment`.
- [ ] **Step 3: Implement** the property on each adapter and on the protocol.
- [ ] **Step 4: Run and see them pass**: the same command, then `python -m
      pytest tests/webapp/agent -q`.
- [ ] **Step 5: Commit**: `Let each webapp adapter say which environment its
      harness runs in (#1465)`

### Task 3: `Session` marks the bound draft at each turn end

**Files:**

- Modify: `chitragupta/webapp/agent/session.py`
- Modify: `chitragupta/webapp/agent/sessions.py` (pass `run=self._submit` to
  `Session`)
- Test: `tests/webapp/agent/test_session.py`

**Interfaces:**

- Consumes: `tokens.mark_run`, `tokens.log_size` (Task 1); `Adapter.environment`
  (Task 2); `Binder.state()` (existing; `.draft` is project-relative).
- Produces: `Session(spawn, scope_file, layout, binder=None, run: Run =
  inline)`; module constant `TOKEN_HARNESS = {"claude": "claude-code", "codex":
  "codex", "opencode": "opencode"}`.

Behaviour:

- `prompt()` sets `self._log_at = tokens.log_size()` before `adapter.send`.
- On `turn_end`, or a fatal `error` (both in `_event` and in `_read`'s exception
  path), call `self._mark_turn()`. If `binder.state()` and `adapter.session_id`
  are both set, it starts a task that awaits `self._run(tokens.mark_run,
  TOKEN_HARNESS[adapter.harness], session_id, binding.draft,
  adapter.environment, config.PROJECT_ROOT, self._log_at)`, and keeps the task
  in `self._marks`. Each task catches `Exception` and logs `log.warning("marking
  the token log failed (%s)", type(exc).__name__)`. The draft and session id are
  read when the turn ends, before the task starts.
- `_end()` awaits every task in `self._marks` (`asyncio.gather`) before
  `adapter.stop()`.

- [ ] **Step 1: Write the failing tests** with `Scripted` plus a recording `run`
      stub:
  - `test_a_turn_end_with_a_draft_bound_marks_it`: the stub saw `mark_run` with
    `("claude-code", "s1", "content/drafts/a.md", <env>, root, <offset>)`.
  - `test_a_turn_end_with_no_draft_bound_marks_nothing`
  - `test_a_turn_end_before_the_session_id_is_known_marks_nothing`
  - `test_a_fatal_error_marks_the_bound_draft`
  - `test_the_offset_is_the_log_size_when_the_turn_started`: log size 0 at
    prompt 1, 120 at prompt 2 → offsets `0` then `120`.
  - `test_a_failing_mark_is_logged_and_the_turn_still_ends` (`caplog` WARNING;
    `turn_end` was published; `running is False`).
  - `test_close_waits_for_a_mark_in_flight`: the stub blocks on an event;
    `close()` does not return until it is set.
- [ ] **Step 2: Run and see them fail**: `python -m pytest
      tests/webapp/agent/test_session.py -q`
- [ ] **Step 3: Implement** as above.
- [ ] **Step 4: Run and see them pass**: `python -m pytest tests/webapp/agent
      -q`
- [ ] **Step 5: Commit**: `Mark the bound draft in the token log at the end of
      each webapp agent turn (#1465)`

### Task 4: Parity census, docs, version

**Files:**

- Modify: `tests/feature-parity/_parity_exclusions.py` (row 109)
- Modify: `tests/feature-parity/test_parity_census.py` (`"CLI_ONLY": 5`, no
  `"POSTPONED"` key)
- Modify: `tests/feature-parity/test_parity_doc.py:41` (expected rendered line)
- Modify: `docs/CLI.md` (regenerated census table row), `docs/TOKENS.md` ("Free:
  the session transcript…" section), `docs/web/README.md` (~line 227,
  "unattributed"), `docs/FEATURES.md` (~line 360)
- Modify: `pyproject.toml`, `uv.lock` (9.17.0)
- Modify: `plans/1465-webapp-token-marks-design.md` (Status line → built, PR
  number added at merge)

- [ ] **Step 1: Update the test expectations first**: row 109 becomes
      `NoRoute("CLI_ONLY", "a harness session runs it, and the webapp marks its
      own agent runs at each turn end")`. The doc test expects `"| \`draft
      tokens mark\` | authored content, after a confirmation | CLI only: a
      harness session runs it, and the webapp marks its own agent runs at each
      turn end"`.
- [ ] **Step 2: Run** `python -m pytest tests/feature-parity -q` and see the doc
      test fail on `docs/CLI.md`.
- [ ] **Step 3: Regenerate or edit** the `docs/CLI.md` row to match. In the
      three prose docs, add one sentence each: a webapp agent turn that ends
      with a draft bound is marked to that draft (`skill` empty) unless a skill
      already marked it; only turns with no draft bound show as unattributed. In
      `docs/TOKENS.md`, also say whether the webapp's harnesses write checkpoint
      lines (check the Codex webapp home's hook state in `codex_home.py:140-150`
      and the OpenCode webapp home's plugins). Bump the version and run `uv
      lock`.
- [ ] **Step 4: Full check**: `python -m pytest -q -p no:randomly` in two halves
      if needed (see the project's split full-suite runs), then `python
      scripts/check_local.py` (or the repo's coverage command). Expected: all
      pass, 100% line and branch coverage, help bundle under its cap.
- [ ] **Step 5: Commit**: `Record the webapp's own token marks in the parity
      census and docs; 9.17.0 (#1465)`
