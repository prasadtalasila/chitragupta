# Retention, agent-run checkpoints and token lines in bundles: implementation plan

<!-- markdownlint-disable MD013 -->

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `review retention` and a Read-view authorship tint (#1487), fed by
`agent-run` snapshots that are hidden from version lists by default, and token
lines carried through `dossier export`/`restore` (#1495).

**Architecture:** run starts and ends become ordinary snapshots in the dossier's
`versions/`, taken by core code the skills and the webapp already run. A new
continuous review aid walks the versions with word-level LCS, carrying a
per-word author label, and reports per-section retention plus tint ranges.
Bundles gain a root `tokens.jsonl` member that restore merges instead of
extracting.

**Tech Stack:** Python 3.12+ (`difflib`, `tarfile`), pytest; Vue 3 + shadcn-vue,
vitest; generated API types (`scripts/gen_schemas`).

**Spec:** [plans/1487-1495-retention-design.md](1487-1495-retention-design.md)

## Global Constraints

- Citekeys in fixtures: only ones the test corpus already has, or none
  (CLAUDE.md).
- `review retention` is **continuous** (R3): never in an agenda, baseline or
  loop; registered per R10.
- One core for CLI and webapp; every new route gets a feature-parity row.
- 100 % line and branch coverage (Python and frontend); minimal comments, none
  in tests; CODE-STANDARDS.md.
- One MINOR bump in `pyproject.toml` for the PR (and `uv lock`); no release
  without the owner's say-so.
- No skill text changes.
- Commit messages: no AI co-author trailers (owner rule).
- Worktree test setup: `cp config.toml.example config.toml` first, or ~20 tests
  fail.
- CLI time format `YYYY-MM-DD HH:MM`; webapp `D Mon YYYY HH:MM` (e.g.
  `14 Dec 2026 11:02`).
- Hidden-count line, exact: `N agent-run checkpoints hidden; --all shows them.`
- Restore line, exact: `tokens.jsonl: N lines to add, M already present`

## Review Focus

1. **A rollback in the middle of the history**: labels after it must be the
   restored version's, not a giant "person" insertion. Test in Task 5.
2. **A person's Save in the webapp during a running agent turn**: the
   `webapp-edit-*` snapshot between start and end must make that step the
   person's. Test in Task 5.
3. **Restoring the same bundle twice, or into the project it came from**: zero
   lines added the second time, and `content/tokens.jsonl` is never overwritten
   by extraction. Test in Task 8.
4. **A `.tex` draft and a draft with headings renamed since the run**: retention
   still runs; sections gone since are listed last. Test in Task 5.
5. **Snapshots written by an older release** (no `phase`/`skill`/`session`):
   list, resolve, diff and retention read them, and none counts as an agent run.
   Tests in Tasks 1 and 5.

---

### Task 1: Snapshot record and the `agent-run` trigger

**Files:**

- Modify: `chitragupta/core/draft/dossier/_versions.py` (TRIGGERS, `Snapshot`,
  `_read`, `take`)
- Test: `tests/core/draft/test_versions_agent_run.py`

**Interfaces:**

- Produces: `AGENT_RUN = "agent-run"`; `Snapshot` gains `phase: str | None`,
  `skill: str | None`, `harness: str | None`, `session: str | None` (default
  None);
  `take(draft, *, trigger, label="", revision_label="", with_dossier=False, phase=None, skill=None, harness=None, session=None, empty=False) -> Snapshot | None`;
  `taken_by(snap: Snapshot) -> str` returns the trigger, or for `manual`
  snapshots whose label starts `webapp-bind-`, `webapp-edit-`,
  `webapp-<digits>-`, `before-rollback-` that prefix without its trailing dash
  (`webapp-bind`, `webapp-edit`, `webapp-113`, `before-rollback`).

- [ ] **Step 1: Write failing tests**
  - `test_agent_run_end_skipped_when_unchanged`: take `mark-revision`, then
    `take(..., trigger=AGENT_RUN, phase="end", with_dossier=True)` returns None.
  - `test_agent_run_start_never_skipped`: same, `phase="start"` returns a
    Snapshot.
  - `test_empty_start_records_empty_draft`: draft absent, dossier present,
    `take(..., phase="start", empty=True)`; the snapshot's draft file is `b""`.
  - `test_fields_round_trip`: `list_versions()[-1]` has
    `phase/skill/harness/session` as written.
  - `test_old_snapshot_reads_without_fields`: write a `snapshot.json` with only
    today's keys; fields are None.
  - `test_taken_by` parametrised over the five label shapes above plus
    `mark-revision` and `agent-run`.
  - `test_agent_run_requires_phase`: `phase=None` with `AGENT_RUN` raises
    `VersionError`.
- [ ] **Step 2: Run**
      `uv run pytest tests/core/draft/test_versions_agent_run.py -q` → FAIL.
- [ ] **Step 3: Implement.** The unchanged-skip test applies to `mark-revision`
      and to `agent-run` with `phase="end"`. `empty=True` stores `b""` instead
      of reading the draft. `snapshot.json` writes the four fields only when not
      None.
- [ ] **Step 4: Run** the new tests plus
      `tests/core/draft -k "version or rollback or diff" -q` → PASS.
- [ ] **Step 5: Commit**
      `Record agent-run snapshots with phase, skill and session (#1487)`.

### Task 2: Checkpoints from the CLI side

**Files:**

- Create: `chitragupta/core/draft/dossier/_checkpoints.py`
- Modify: `chitragupta/core/tokens/_mark.py` (`build_tokens_mark`),
  `chitragupta/core/draft/dossier/_retrieval.py:87-95` (mark-revision), the
  `dossier init` builder (`_create.py` `init`, called by `build_dossier_init`)
- Test: `tests/core/draft/test_checkpoints.py`

**Interfaces:**

- Consumes: Task 1 `take`, `AGENT_RUN`;
  `tokens._session.current(environ, root) -> Session | Lost | None` (both have
  `.harness`, `.id`).
- Produces: `run_session(environ) -> tuple[str, str] | None` (harness, id; None
  outside a harness);
  `checkpoint(draft: Path, phase: str, skill: str | None, where: tuple[str, str] | None) -> Snapshot | None`
  (no-op when `where` is None, or when the draft has no dossier; never raises
  `OSError`/`VersionError`; on failure emits `events.note`).

- [ ] **Step 1: Write failing tests** (monkeypatch `CLAUDE_CODE_SESSION_ID`; the
      existing tokens tests show how to fake a session):
  - `test_tokens_mark_takes_end_checkpoint` with `--skill survey-writer`: latest
    version is `agent-run`/`end`/`survey-writer` with the session id.
  - `test_tokens_mark_outside_session_takes_none`.
  - `test_tokens_mark_checkpoints_even_when_log_unwritable`.
  - `test_mark_revision_skipped_writes_start`: second mark-revision with nothing
    changed, inside a session, leaves an `agent-run`/`start`.
  - `test_mark_revision_records_session`: a taken mark-revision carries
    `harness`/`session`.
  - `test_mark_revision_by_hand_starts_nothing`: outside a session, skipped
    mark-revision leaves no new version.
  - `test_init_existing_draft_takes_start` and
    `test_init_absent_draft_takes_empty_start` (inside a session);
    `test_init_by_hand_takes_none`.
- [ ] **Step 2: Run** `uv run pytest tests/core/draft/test_checkpoints.py -q` →
      FAIL.
- [ ] **Step 3: Implement** `_checkpoints.py` and the three call sites.
      mark-revision passes `harness`/`session` into its own `take` when
      `run_session` finds one; `init` checkpoints after the dossier exists.
- [ ] **Step 4: Run** new tests + `tests/core/tokens tests/core/draft -q` →
      PASS.
- [ ] **Step 5: Commit**
      `Take agent-run checkpoints at a skill's start and end (#1487)`.

### Task 3: Checkpoints from the webapp agent pane

**Files:**

- Modify: `chitragupta/webapp/agent/session.py` (`prompt`, `_mark_turn` path)
- Test: `tests/webapp/agent/test_session_checkpoints.py`

**Interfaces:**

- Consumes: Task 2 `checkpoint(draft, phase, skill, where)`;
  `TOKEN_HARNESS[adapter.harness]`, `adapter.session_id`,
  `binder.state()["draft"]`.

- [ ] **Step 1: Write failing tests** with the fake adapter the existing session
      tests use:
  - `test_prompt_with_bound_draft_takes_start_before_send`: the start exists
    before the adapter receives the text.
  - `test_turn_end_takes_end`; `test_fatal_error_takes_end`.
  - `test_no_binding_takes_nothing`.
  - `test_end_after_skill_mark_is_skipped`: a skill-written end in the turn,
    nothing changed after → no second end.
  - `test_checkpoint_failure_does_not_break_the_turn`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Start runs on the executor (`self._run`) and is
      awaited before `adapter.send`; the session id may be None before the first
      turn, so `where` is `(harness, session_id or "")`. End is scheduled beside
      `_mark` and chained like it.
- [ ] **Step 4: Run** new tests + `tests/webapp/agent -q` → PASS.
- [ ] **Step 5: Commit**
      `Checkpoint each webapp agent turn's start and end (#1487)`.

### Task 4: `dossier versions`: time, taken-by, newest first, `--all`

**Files:**

- Modify: `chitragupta/core/draft/dossier/_versions_commands.py` (`VersionEntry`
  gains `taken_by`, `phase`, `skill`; payload gains `hidden: int`; Invocation
  gains `Flag("all", "--all")`), `chitragupta/cli/draft/_dossier_versions.py`,
  `chitragupta/core/policy/rows.py` (option list for `draft dossier versions`),
  `chitragupta/cli/command_help.py`, `docs/CLI.md`
- Test: `tests/cli/draft/test_dossier_versions_list.py`, existing versions tests
  updated for order

**Interfaces:**

- Produces: JSON `dossier_versions` (oldest first as today, every version),
  `hidden` (count of `agent-run`), each entry with `taken_by`, `phase`, `skill`.

- [ ] **Step 1: Write failing tests**: the text output of the wireframe
      `3-cli.png` for a fixture of eight versions, without and with `--all`; the
      hidden line absent when 0; `--json` lists all 8 and `hidden == 4`; an old
      snapshot shows `manual` and its label.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Text rows newest first:
      `NNN  YYYY-MM-DD HH:MM  <taken_by:<13>  <about>`; about is the label, the
      quoted revision label, or for agent-run
      `<phase:<6> <skill or "webapp turn (<harness>)">`.
- [ ] **Step 4: Run**
      `uv run pytest tests/cli/draft tests/core/draft -k version -q` and
      `uv run pytest tests/feature-parity -q` → PASS.
- [ ] **Step 5: Commit**
      `List versions newest first with the time, who took them, and agent-run checkpoints hidden (#1487)`.

### Task 5: Retention core and the `review retention` aid

**Files:**

- Create: `chitragupta/core/review/retention.py` (attribution +
  `build_retention`), `chitragupta/core/review/_retention_render.py`,
  `chitragupta/cli/review/retention.py`
- Modify: `chitragupta/core/review/__init__.py`
  (`AIDS["retention"] = "Retention"`), `chitragupta/core/review/_aids.py`,
  `chitragupta/cli/review/_registry.py`, `chitragupta/cli/command_help.py`,
  `chitragupta/core/review/agenda/_sources.py` (exclude `retention`),
  `chitragupta/core/policy/rows.py` (tier-1 `_RD` row, next free number),
  `chitragupta/webapp/_routes/review_reads.py`,
  `chitragupta/webapp/_routes/read_views.py`,
  `tests/feature-parity/_parity_cases_read.py`
- Test: `tests/core/review/test_retention.py`,
  `tests/cli/review/test_retention.py`

**Interfaces:**

- Consumes: Task 1 `list_versions`, `Snapshot` fields; the draft's live text.
- Produces: `attribute(states: list[State]) -> list[Word]` where
  `State(text: str, step: str)` (`step` is `"person"` or a run id) and
  `Word(text, line, start, end, label)`;
  `build_retention(draft: str) -> RetentionPayload` with
  `rows: list[{section, run, skill, written, kept, percent}]`, `total`,
  `tint: list[{line, start, end, run, skill}]`,
  `runs: list[{run, skill, taken_at}]`, `note: str`. Route
  `GET /api/review/retention?draft=`.

- [ ] **Step 1: Write failing tests** (pure `attribute` tests on literal states,
      then `build_retention` on fixture versions):
  - `test_new_draft_all_agent`: empty start → end of 10 words →
    `written == kept == 10`.
  - `test_person_edit_after_run_lowers_kept`: replace 3 words → `kept == 7`,
    `percent == 70`.
  - `test_unknown_origin_is_person`: an `end` whose previous snapshot is a
    `webapp-edit` → no agent words.
  - `test_save_mid_turn_breaks_pair` (Review Focus 2).
  - `test_later_agent_rewrite_counts_as_not_kept` (decision 8): run 1 writes,
    run 2 rewrites half; run 1 kept 50 %.
  - `test_rollback_restores_labels` (Review Focus 1): fingerprint equal to an
    earlier version → its labels.
  - `test_renamed_section_listed_last` and `test_tex_draft` (Review Focus 4).
  - `test_old_snapshots_never_agent` (Review Focus 5).
  - `test_no_checkpoints_says_how`: exit 0, note names a skill's closing mark
    and a webapp turn.
  - `test_citekeys_and_math_are_not_words`.
  - CLI: report files `<stem>.retention.md/.json` written; table matches the
    issue's example layout plus a total row; `--json`.
  - `test_retention_not_in_agenda_sources`.
- [ ] **Step 2: Run**
      `uv run pytest tests/core/review/test_retention.py tests/cli/review/test_retention.py -q`
      → FAIL.
- [ ] **Step 3: Implement.** States: versions oldest first, then the live draft
      as a `"person"` step. A step ending at an `agent-run` `end` is that run's
      when the version just before it is an `agent-run` `start` or a
      `mark-revision` with a `session`; else `"person"`. Diff with
      `difflib.SequenceMatcher(None, a, b, autojunk=False)` over word strings;
      matched words keep labels, inserted take the step's. A state whose
      fingerprint equals an earlier state's takes that state's labels. Section
      of a word = the heading above it in the state where it was inserted.
      Footnote: corpus-reviser runs count as the person's (design, Checkpoints).
- [ ] **Step 4: Run** new tests +
      `tests/core/review tests/cli/review tests/feature-parity tests/core/policy -q`
      → PASS.
- [ ] **Step 5: Commit**
      `Add review retention: how much of each agent run's text survives, per section (#1487)`.

### Task 6: Webapp Versions table and pickers

**Files:**

- Create: `frontend/src/versions/VersionsView.vue`,
  `frontend/src/versions/format.ts`
- Modify: `frontend/src/workspace/catalogue.ts` (versions step view
  `"versions"`), `frontend/src/workspace/StepView.vue`,
  `frontend/src/runs/CommandForm.vue:64-70`, regenerated
  `frontend/src/api/generated/`
- Test: `frontend/tests/versions-view.test.ts`,
  `frontend/tests/versions-format.test.ts`

**Interfaces:**

- Consumes: Task 4 JSON (`taken_by`, `phase`, `skill`, `hidden`).
- Produces: `versionLine(entry) -> string`
  (`"008 · 14 Dec 2026 11:02 · manual · sent to supervisor"`),
  `whenOf(taken_at) -> "14 Dec 2026 11:02"`; a shared `showAgentRuns` ref (per
  draft, session-scoped) read by the table and the pickers.

- [ ] **Step 1: Write failing tests**: wireframes 1 and 2 as DOM assertions (4
      rows hidden-by-default with chip `4` and the footnote; 8 rows with the box
      ticked, agent rows carrying the muted class; columns `#`, When, Taken by,
      About, Use it); Diff navigates to the reviewer-copy step with `against`
      set to the version's folder name; Roll back… opens the roll back step with
      `version` set; pickers list `versionLine` text and drop agent-run entries
      unless the box is ticked.
- [ ] **Step 2: Run** `cd frontend && npx vitest run tests/versions-*.test.ts` →
      FAIL.
- [ ] **Step 3: Implement**, with the header "N versions · size" omitted when
      the payload has no size (do not add a size field).
- [ ] **Step 4: Run** `npx vitest run` and `npm run lint` and
      `npm run typecheck` (whatever `frontend/package.json` names) → PASS.
- [ ] **Step 5: Commit**
      `Show versions as a table with the time, who took them, and agent-run checkpoints behind a box (#1487)`.

### Task 7: Retention step and the Read-view tint

**Files:**

- Create: `frontend/src/document/tint.ts`
- Modify: `frontend/src/workspace/catalogue.ts`
  (`report("retention", "Retention", "retention")` in Review),
  `frontend/src/document/MarkdownRead.vue`,
  `frontend/src/workspace/DraftToolbar.vue` (tint toggle, Read mode only)
- Test: `frontend/tests/retention-tint.test.ts`

**Interfaces:**

- Consumes: Task 5 route and `tint` ranges.
- Produces: `applyTint(root: HTMLElement, ranges, source: string) -> void`,
  wrapping matching words in
  `<mark class="agent-tint" title="<skill or webapp turn>">` inside the
  `[data-line]` blocks.

- [ ] **Step 1: Write failing tests**: toggle off by default; on → words of a
      range are wrapped with the skill in `title`; ranges inside a citation chip
      or math are skipped; toggling off removes every wrapper; a `.tex` draft
      shows the toggle disabled with the reason "Markdown drafts only" unless
      `TexRead.vue` renders source text (then tint it the same way).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run**
      vitest/lint/typecheck → PASS.
- [ ] **Step 5: Commit**
      `Tint the agent's untouched words in Read view (#1487)`.

### Task 8: Token lines through export and restore (#1495)

**Files:**

- Modify: `chitragupta/core/draft/dossier/_archive.py` (`export`, `restore`,
  `RestorePlan`, payloads), the export/restore renderers under
  `chitragupta/cli/draft/`, `chitragupta/core/tokens/_log.py` (a reader if none
  exists: `lines(target=None) -> list[dict]`)
- Test: `tests/core/draft/test_archive_tokens.py`

**Interfaces:**

- Produces: bundle member `tokens.jsonl` at the root (allowed in
  `_checked_members`, never passed to `extractall`);
  `RestorePlan.tokens_add: int`, `tokens_present: int`; payload fields
  `tokens_add`, `tokens_present` (restore) and `tokens_lines` (export).

- [ ] **Step 1: Write failing tests**: export of one draft bundles only lines
      whose `draft` is that draft; lines with `draft: null` left out; topic
      export takes every draft's; restore dry run prints
      `tokens.jsonl: 2 lines to add, 1 already present` and writes nothing;
      `--force` appends exactly those lines; a second `--force` adds 0 (Review
      Focus 3); the live `content/tokens.jsonl` keeps its other lines byte for
      byte; a bundle with no member prints no tokens line; a malformed line in
      the bundle refuses the whole restore before anything is written.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement**; "already present" compares
      parsed JSON objects. **Step 4: Run** new +
      `tests/core/draft tests/cli/draft tests/feature-parity -q` → PASS.
- [ ] **Step 5: Commit**
      `Carry each draft's token lines through dossier export and restore (#1495)`.

### Task 9: Docs, version, credit

**Files:** `docs/DRAFT-ITERATION.md` (snapshot tables: the `agent-run` row,
hidden by default; the corpus-reviser gap), `docs/REVIEW.md` (retention aid,
continuous), `docs/CLI.md` (`review retention`, `versions --all`, restore line),
`docs/MIGRATION.md` (tokens row), `docs/TOKENS.md`, `docs/FEATURES.md`,
`docs/INSPIRATION.md` (Chakrabarty et al. credit for CW-5),
`docs/FEATURE-ROADMAP.md` (CW-5 done; CW-9's gate now measurable),
`pyproject.toml` MINOR bump + `uv lock`.

- [ ] **Step 1:** Edit the docs. **Step 2:**
      `uv run pytest tests/test_docs_pins.py tests/test_features_doc.py tests/test_docs_web_twins.py -q`
      and `npx markdownlint-cli2` on changed files → PASS.
- [ ] **Step 3:** Full suite split as usual (`uv run pytest -n 16 -q`, then
      frontend `npx vitest run`) → PASS with 100 % coverage.
- [ ] **Step 4: Commit**
      `Document retention, agent-run checkpoints and token lines in bundles (#1487, #1495)`.

### After the PR's code is green (owner's request, same PR)

- Refresh docs that went stale against the current codebase, limited to pages in
  the mkdocs site, never the six WRITE-A-* guides.
- Retake webapp screenshots in those pages that no longer match (headless
  Chrome, deviceScaleFactor 2), including the new Versions and Retention steps.
- Remove the "How It Works" section from `README.md` and any link to its anchor.
