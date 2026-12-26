# Token Log Gaps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `draft tokens show` charges a draft the right tokens after
`book assemble`, a resumed expansion, a webapp turn, and a Codex run with
subagents.

**Architecture:** start lines come from commands and turns that already
exist, through `core/tokens/_run_mark.py`. The Codex reader sums a root
thread's tree and names the calling subagent, so `_walk.py` needs no
change.

**Tech Stack:** Python 3, pytest, Vue 3 and vitest for one text constant.

**Spec:** [1659-token-log-gaps-design.md](1659-token-log-gaps-design.md)

## Global Constraints

- No new command, hook, policy row, route or skill edit.
- A start line's failure is a note or a log warning, never a failed
  command or turn.
- Count rather than drop: an uncertain case may overstate a draft, never
  leave out a subagent.
- At most 25 statements a function and 250 code lines a module.
  `webapp/agent/session.py` is at 243: put webapp code in `_turn_marks.py`.
- Tests carry no docstrings and no full-line comments. Comments elsewhere
  only for a binding constraint. No issue numbers in `docs/`.
- 100% line and branch coverage.
- One PR, a PATCH bump (9.52.1, or the next free one at merge), no
  release.

## Review Focus

1. A second `book assemble` after a stop: the first run's spend stays on
   the book (Task 1).
2. A person clicks Assemble in a webapp started from inside an agent
   session: no start line lands in that agent's session (Task 1).
3. A subagent marks a draft during a webapp turn: the turn itself is still
   marked (Task 2).
4. A Codex subagent whose rollout holds its parent's `session_meta` as a
   second row: it is read as the subagent, not the parent (Task 3).
5. A Codex session that runs past midnight: subagents in the next day's
   folder are counted (Task 3).

---

### Task 1: Start lines from `book assemble` and a resumed expansion

**Files:**

- Modify: `chitragupta/core/tokens/_log.py`,
  `chitragupta/core/tokens/_run_mark.py`,
  `chitragupta/core/draft/book/_run.py`,
  `chitragupta/core/draft/dossier/_stage_command.py`,
  `chitragupta/webapp/_jobs.py`, `docs/CLI.md`
- Test: `tests/core/tokens/test_run_mark.py`,
  `tests/core/draft/test_book_run.py`,
  `tests/core/draft/test_dossier_stage.py`, the tests of `_jobs.py`

**Interfaces:**

- Produces: `_log.open_start(harness: str, session: str, agent: str | None,
  target: Path | None = None) -> str | None`, the draft of the newest
  `mark` or `start` row of that harness, session and agent when it is a
  `start`, else None.
- `start_line(draft, environ, root) -> None` keeps its signature.

- [ ] **Step 1: Write the failing tests** in `test_run_mark.py`

```python
def test_a_second_start_for_the_same_draft_is_not_written(project):
    for _ in range(2):
        start_line(project / DRAFT, _in_session(project), project)
    assert [row["kind"] for row in _rows()] == ["start"]


def test_a_start_after_that_drafts_mark_is_written(project):
    environ = _in_session(project)
    start_line(project / DRAFT, environ, project)
    tokens.mark_run("claude-code", "cc1", DRAFT, environ, project, 0)
    start_line(project / DRAFT, environ, project)
    assert [row["kind"] for row in _rows()] == ["start", "mark", "start"]


def test_a_start_for_another_draft_is_written(project):
    start_line(project / DRAFT, _in_session(project), project)
    start_line(project / "content/drafts/b.md", _in_session(project), project)
    assert [row["draft"] for row in _rows()] == ["a.md", "b.md"]
```

- [ ] **Step 2: Run them.** `.venv-full/bin/python -m pytest
  tests/core/tokens/test_run_mark.py -q`. Expected: the first fails with
  two rows; the other two pass.
- [ ] **Step 3: Implement `open_start` in `_log.py`** over `rows()`, and
  skip in `start_line` when it returns the draft's logged name. Compare
  with `got.agent`, so the check follows the read.
- [ ] **Step 4: Run them again.** Expected: PASS.
- [ ] **Step 5: Write the failing tests for the two callers.** Patch
  `start_line` or read `tokens.jsonl` under a fake Claude session, as each
  file's fixtures allow:
  - `test_assemble_starts_a_run_naming_the_books_tex`: one `start` row
    whose `draft` is `content/rendered/<book>/book.tex`, though the run
    stops at step 1 and no `book.tex` exists.
  - `test_a_second_assembly_adds_no_start`: still one row.
  - `test_assemble_outside_a_session_writes_no_start`: no log file.
  - `test_expanding_again_in_a_later_session_starts_a_run`: a draft at
    `expanding`, a new session id, one `start` row for that session, and
    the payload's `snapshot` unchanged.
- [ ] **Step 6: Run them.** Expected: FAIL, no `start` row.
- [ ] **Step 7: Implement both callers.**
  - `build_book_assemble`: call `start_line(book_tex(path), os.environ,
    config.PROJECT_ROOT)` right after `read_plan`, so an outline that does
    not parse starts nothing.
  - `_to_expanding`: in the `edited and stage == "expanding"` branch, call
    `mark_run(draft, "start", None, run_session())` before returning.
- [ ] **Step 8: Keep the webapp's jobs out of an agent's session.** Test
  `test_a_job_does_not_inherit_an_agents_session`, parametrized over
  `CLAUDE_CODE_SESSION_ID`, `CODEX_THREAD_ID` and `OPENCODE`: set in
  `os.environ`, absent from `_jobs.environment()`. Then drop the three in
  `environment()`.
- [ ] **Step 9: Update `docs/CLI.md`'s start-line paragraph** (under
  `chitragupta draft tokens`): add `book assemble` and a resumed
  `dossier stage … expanding`, and say a repeated start is not written.
- [ ] **Step 10: Run the four test files.** Expected: PASS.
- [ ] **Step 11: Commit** as "Start a token run from book assemble and a
  resumed expansion".

### Task 2: Webapp turns write a start line

**Files:**

- Modify: `chitragupta/core/tokens/_run_mark.py`,
  `chitragupta/core/tokens/__init__.py`, `chitragupta/core/tokens/_log.py`,
  `chitragupta/webapp/agent/_turn_marks.py`,
  `chitragupta/webapp/agent/session.py`, `docs/CLI.md`,
  `docs/HARNESS.md`, `docs/FEATURES.md`
- Test: `tests/core/tokens/test_run_mark.py`,
  `tests/core/tokens/test_log.py`, `tests/core/tokens/test_show.py`,
  `tests/webapp/agent/test_session_tokens.py`

**Interfaces:**

- Produces: `tokens.start_run(harness: str, session_id: str, draft: str |
  None, environ: Mapping[str, str], root: Path) -> None`, exported in
  `__all__`. It appends a `start` row with `draft` null when None, and
  writes nothing for a session it cannot find. It raises what `_session.read`
  and `_log.append` raise.
- Produces: `TurnMarks._start_turn() -> None`, async, awaited in
  `Session._ready` after the authorship start and followed by
  `self._still(adapter)`. It uses a new attribute
  `_marked_draft: str | None`, set in `Session.__init__` to None.

- [ ] **Step 1: Write the failing core tests**
  - `test_run_mark.py`, `test_a_turn_start_is_logged_with_its_draft_or_null`:
    `start_run` with `DRAFT`, then with None, gives drafts
    `["a.md", None]`, both of kind `start`.
  - `test_run_mark.py`, `test_a_turn_start_for_an_unknown_session_writes_nothing`.
  - `test_log.py`, `test_a_subagents_mark_is_not_the_sessions`: a `mark` row
    with `agent: "a1"` makes `marked_since` return False.
  - `test_show.py`, `test_a_turn_after_draftless_turns_is_charged_alone`:

```python
    log(_line(1, 500), _line(2, 500, "start"), _line(3, 520, "mark", B))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {B: 20}
    assert payload["unattributed"]["total"] == 500
```

- [ ] **Step 2: Run them.** Expected: `start_run` missing and
  `marked_since` True. The `show` test passes already: it pins what the
  webapp relies on.
- [ ] **Step 3: Implement** `start_run`, and make `_is_mark` need
  `row.get("agent") is None`.
- [ ] **Step 4: Write the failing webapp tests** in
  `test_session_tokens.py`. Make `Recorder` also record `tokens.start_run`,
  and filter the existing assertions to `mark_run`:
  - `test_a_turn_on_a_bound_draft_starts_before_the_prompt_is_sent`: the
    `start_run` call has args `("codex", "s1", DRAFT, ENVIRON, tmp_path)`
    and comes before the adapter's `send`.
  - `test_a_turn_with_no_draft_starts_with_none`.
  - `test_a_second_turn_on_the_same_draft_writes_no_start`: two turns, one
    `start_run`.
  - `test_a_turn_after_another_drafts_turn_starts`: change `Bound.draft`
    between turns, two `start_run` calls.
  - `test_a_turn_after_a_draftless_turn_starts_again`: DRAFT, None, DRAFT,
    three calls.
  - `test_a_turn_with_no_session_id_writes_no_start`.
  - `test_a_start_waits_for_the_previous_turns_mark`: gate the mark; the
    start is recorded only after it is released.
  - `test_a_failing_start_is_logged_and_the_prompt_is_sent`: the warning is
    `starting the token log failed (OSError)`.
  - `test_a_renewed_conversation_forgets_the_last_marked_draft`.
- [ ] **Step 5: Run them.** Expected: FAIL.
- [ ] **Step 6: Implement `_start_turn`.** Return when `session_id` is None,
  or the bound draft is not None and equals `_marked_draft`. Otherwise await
  `_last_mark`, then `self._run(tokens.start_run, …)`, catching `Exception`
  as `_mark` does. `_mark_turn` sets `_marked_draft` to the bound draft or
  None; `renew` resets it.
- [ ] **Step 7: Run both groups.** Expected: PASS.
- [ ] **Step 8: Update the docs.** `docs/CLI.md`: `start` rows from webapp
  turns, a null `draft`, and the first-turn `*` limit; delete "It is never
  written in the webapp's agent pane". `docs/HARNESS.md` and
  `docs/FEATURES.md`: the webapp marks where a turn starts and ends.
- [ ] **Step 9: Commit** as "Bound each webapp turn's tokens with a start
  line".

### Task 3: Codex readings include subagent threads

**Files:**

- Modify: `chitragupta/core/tokens/_codex.py`,
  `chitragupta/core/tokens/_session.py`,
  `chitragupta/core/tokens/_usage.py`,
  `chitragupta/core/tokens/_run_mark.py`,
  `chitragupta/core/tokens/__init__.py`,
  `chitragupta/core/tokens/_attribute.py`,
  `chitragupta/core/tokens/_walk.py`, `chitragupta/core/tokens/_show.py`,
  `frontend/src/tokens/format.ts`, `docs/CLI.md`
- Test: `tests/core/tokens/test_readers.py`,
  `tests/core/tokens/test_session.py`, `tests/core/tokens/test_show.py`,
  `tests/core/tokens/test_run_mark.py`, `tests/test_token_hook.py`,
  `frontend/tests/tokens-*.test.ts`

**Interfaces:**

- `Reading` gains `subagents: bool = True`: every subagent's spend is in
  `usage`. Only the Codex reader ever sets it False.
- `Session` gains `thread: str | None = None`: the Codex subagent thread
  this process runs in, None on the root thread.
- `_codex.Meta(NamedTuple)`: `id: str`, `root: str | None`,
  `parent: str | None`. `_codex.meta(rollout: Path) -> Meta | None` reads
  the first `session_meta` row only: `id`, `session_id`,
  `parent_thread_id`.
- `_codex.reading(rollout: Path, thread: str | None = None) -> Reading`.
- Each log line gains `"subagents": bool`. `Entry` and `Chunk` gain
  `subagents: bool = True`; a Codex row without the field reads as False.

- [ ] **Step 1: Write the failing reader tests** in `test_readers.py`, with
  a helper `_rollout(folder, thread, root, parent, out)` that writes
  `rollout-<date>-<thread>.jsonl` holding a `session_meta` row and
  `_token_count(100, 50, out)`:
  - `test_codex_adds_the_threads_of_its_tree`: root 5, child 7, grandchild
    2, another session 90: `output == 14`, `fresh == 150`,
    `cache_read == 150`, `subagents is True`, `agent is None`.
  - `test_codex_reads_a_child_by_its_first_meta_row`: the child has the
    root's `session_meta` as its second row; the result is the same.
  - `test_codex_counts_a_child_in_the_next_days_folder`: root under
    `sessions/2026/12/31/`, child under `sessions/2027/01/01/`.
  - `test_codex_names_the_calling_thread_and_its_subtree`:
    `reading(root, thread="child")` gives `agent == "child"`,
    `own["output"] == 9`, `usage["output"] == 14`.
  - `test_codex_keeps_the_roots_model_and_effort`.
  - `test_codex_without_a_session_id_says_subagents_are_unknown`:
    `subagents is False`, and only its own total.
  - `test_codex_a_child_that_vanishes_leaves_subagents_unknown`: patch the
    child's read to raise `FileNotFoundError`; `subagents is False`, the
    root's total stands.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement in `_codex.py`.** Search from the `sessions`
  folder above `YYYY/MM/DD`, or the rollout's own folder when it is not in
  that layout. Skip day folders more than one day older than the root's, so
  a hook does not open every rollout the user has. Read only each file's
  first `session_meta` row to match `root`, then total the matches.
- [ ] **Step 4: Write the failing session tests** in `test_session.py`:
  - `test_a_codex_subagents_command_belongs_to_the_root_session`:
    `CODEX_THREAD_ID=child` gives `Session("codex", "root", <root rollout>,
    "child")`.
  - `test_a_codex_subagent_whose_root_is_gone_is_its_own_session`:
    `Session("codex", "child", <child rollout>)`, and reading it gives
    `subagents is False`.
  - `test_named_maps_a_codex_child_transcript_to_its_root`: the hook's
    path, whether or not `transcript` is given.
- [ ] **Step 5: Run them, then implement** in `current` and `named`, and
  pass `session.thread` to `_codex.reading` in `read`. Expected: FAIL, then
  PASS.
- [ ] **Step 6: Write the failing log and show tests:**
  - `test_run_mark.py`, `test_a_line_says_subagents_are_counted`:
    `row["subagents"] is True`.
  - `test_token_hook.py`: the checkpoint row carries `subagents` too.
  - `test_show.py`: a Codex mark with `subagents=True` has no `†`; one
    without the field, or with False, keeps it. Edit the two existing `†`
    tests to match.
  - `test_show.py`, `test_a_codex_subagents_mark_is_charged_its_own_total`:
    use `_in_agent` with `harness="codex"`.
- [ ] **Step 7: Implement.** Write the field in `line()` and
  `checkpoint()`; carry it to the chunk a mark closes; `_row` sets
  `subagents_unknown` when a chunk has a draft and not `subagents`. Set
  `SUBAGENTS_UNKNOWN` in `_show.py` to "marked from a Codex session whose
  subagent threads were not counted: what they spent may be missing.", and
  the same words after `†` in `format.ts`.
- [ ] **Step 8: Run** `tests/core/tokens`, `tests/test_token_hook.py`, and
  `npm test` in `frontend/`. Expected: PASS.
- [ ] **Step 9: Update `docs/CLI.md`:** the `subagents` field in the log
  table, the Codex sentences under "By harness", and when the `†` appears.
- [ ] **Step 10: Commit** as "Count Codex subagent threads in a session's
  tokens".

### Task 4: Prove it on real runs, then ship

**Files:**

- Modify: `pyproject.toml`, `uv.lock`, both files in `plans/`

- [ ] **Step 1: Codex smoke test** on the local model, with
  `serve_models.sh` and a proxy that unpacks namespaced tools. The parent
  launches one subagent, then runs `draft tokens mark`. Expected: the mark's
  total is the sum of both rollouts' totals, and `show` prints no `†`.
- [ ] **Step 2: Webapp smoke test** on a copy of the sample project: one
  turn with no draft, then one on a draft. Expected: `tokens show` puts the
  first turn under `unattributed`.
- [ ] **Step 3: Assembly smoke test** on the same copy, inside a Claude Code
  session: `book assemble` twice, then `tokens mark`. Expected: one `start`
  and one `mark`, and no `*`.
- [ ] **Step 4: Bump the version**, run `uv lock`, then the full suite with
  coverage, `bash scripts/check_local.sh`, `uv lock --check`, and the
  Chrome and Firefox e2e runs. Expected: all green, coverage 100.
- [ ] **Step 5: Run `/open-code-review:delegate-review`** and act on it.
- [ ] **Step 6: Open the PR**, closing #1659. Say in it that the start
  command and the `SubagentStop` hook were dropped, and why. Merge with
  `scripts/merge_pr.py` once CI is green; no release. Then stamp both plan
  files with the PR.
