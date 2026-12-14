# Token log: what each harness session spent, and on which draft

Status: **merged in #1466, released in 9.14.0** (2026-12-12). Written
2026-12-11 for issue #1460, on branch `1460-token-log` (from `main` at
fddb5d431). On the way: the owner added the Cost › Tokens screens to
this issue; two review rounds fused the mark with the dossier stamp and
then split every closing line into its own command, since the terminal
policy refused chained commands (made consistent in #1468); Windows CI
found that `O_APPEND` is emulated there, so `_log.append` takes an
`msvcrt` lock on a byte past EOF.

**Written for** whoever builds #1460. **Assumed:** the issue and its two
comments (the subagent finding and the in-session collection table),
[docs/TOKENS.md](../docs/TOKENS.md)'s "Measuring this without writing a
survey", [docs/HOOKS.md](../docs/HOOKS.md)'s launcher contract.
**Not covered here:** the webapp's own agent runs marking a draft
themselves (#1465), cost of any kind, pricing local models, and
back-filling sessions that ran before this ships.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** every writing and revising session on Claude Code, Codex and
OpenCode leaves lines in `content/tokens.jsonl` from which
`python -m chitragupta.draft tokens show` reports what each draft cost,
by draft, skill, harness or session.

**Architecture:** two writers append to one log. A skill's closing step
runs `draft tokens mark <draft>`, which reads its own session's running
total from the harness's log and appends a `mark` line naming the draft.
An end-of-turn hook (Claude Code `Stop`, Codex `Stop`, OpenCode
`session.idle`) appends a `checkpoint` line with the same running total
and no draft. Every line carries the session's *cumulative* usage, so
`tokens show` attributes by differences: the tokens between two of a
session's lines belong to the next mark's draft, and the tokens after a
session's last mark belong to that mark's draft.

**Tech stack:** Python standard library (`json`, `sqlite3`, `os`);
argparse via `ClickParser`; the `Invocation`/`Envelope`/`results.command`
plumbing; the webapp's `ReadRoute`; one OpenCode plugin in JavaScript.

**Spec:** issue #1460 as settled by the decisions and Rulings below.

## Decisions already made by the owner

1. One project-wide, append-only `content/tokens.jsonl`. Not a
   `revisions.md` line, not a file per dossier (rollback rewrites dossier
   files and would drop rows).
2. The mark is an **explicit new step** in each writing and revising
   skill, after its stamp or final gate: `python -m chitragupta.draft
   tokens mark <draft> --skill <name>`. **No skill-bench run** for these
   edits.
3. The end-of-turn hooks ship in #1460, in the same PR.
4. One branch, one PR, one MINOR bump (9.12.0, or the next MINOR if
   `main` has moved). Merge on green CI; ask before releasing.
5. **The webapp screens ship in #1460** (decided 2026-12-11, version 3
   of the wireframes): option A, a **Cost** group in the Draft
   workspace's Steps column at the same level as Review and Backup, with
   one item, **Tokens**, showing the draft's total and opening a
   per-session panel; and option C, a **Cost** group in the Corpus left
   panel beside Papers and Topics, with one item, **Tokens**, opening a
   page with group-by pills (Draft, Skill, Harness, Session) and a draft
   dropdown. **No money amounts are shown.** Wireframes:
   <https://claude.ai/artifact/WKLoErdeoLBTfZa1KmqC8J>.
6. **The CLI is feature compatible with the screens**: every number a
   screen shows comes from `tokens show`'s payload, and `tokens show`'s
   text mode prints it too.

## Rulings

1. **The line, version 1.** One JSON object per line, written by a
   single `os.write` on an `O_APPEND` descriptor, as
   `core/security_log.py` writes:

   ```json
   {"v":1,"ts":"2026-12-11T14:05:17Z","kind":"mark","harness":"claude-code","session":"b8ee2fd3-…","model":"claude-sonnet-5-5","draft":"dt-overview/staleness-chapter.md","skill":"draft-reviser","usage":{"fresh":14,"cache_read":206715,"cache_write":32557,"output":1635,"reasoning":null,"cost_usd":0.17}}
   ```

   `kind` is `mark` or `checkpoint`; a checkpoint has `draft` and
   `skill` null. `draft` is relative to `config.DRAFTS_DIR` (the
   `draft_relpath` shape). `usage` is **cumulative for the session**,
   subagents included. `reasoning` and `cost_usd` are null where the
   harness does not report them. This replaces the issue's one-line-per-
   session shape with its `drafts` list: a running total plus marks
   attributes a session that touched two drafts without a writer having
   to know the session has ended.
2. **No prompt or response text, ever.** The log holds counts, ids, a
   model name, a draft path and a skill name. A reader takes nothing
   else from a transcript.
3. **The innermost harness wins.** Environment leaks downward: a Codex
   or OpenCode started from inside Claude Code inherits
   `CLAUDE_CODE_SESSION_ID`. Detection order is `CODEX_THREAD_ID`, then
   `OPENCODE=1`, then `CLAUDE_CODE_SESSION_ID`.
4. **Where each harness's running total comes from** (all measured
   2026-12-11, see the issue's comments):
   - **Claude Code:** `<config>/projects/*/<session>.jsonl` plus
     `<session>/subagents/*.jsonl`, `<config>` being `CLAUDE_CONFIG_DIR`
     or `~/.claude`. Sum `message.usage` over `type == "assistant"`
     entries, keeping the **last** entry per `message.id`. `fresh` =
     `input_tokens`, `cache_read` = `cache_read_input_tokens`,
     `cache_write` = `cache_creation_input_tokens`. `model` = the last
     entry's `message.model`. `cost_usd` null: the transcript has none.
   - **Codex:** `<CODEX_HOME or ~/.codex>/sessions/**/rollout-*-<thread>.jsonl`.
     The last `payload.type == "token_count"` event's
     `info.total_token_usage`. `fresh` = `input_tokens -
     cached_input_tokens` (Codex's input already includes cached),
     `cache_read` = `cached_input_tokens`, `cache_write` =
     `cache_write_input_tokens`, `reasoning` = `reasoning_output_tokens`.
   - **OpenCode:** `<XDG_DATA_HOME or ~/.local/share>/opencode/opencode.db`,
     opened read-only (`file:…?mode=ro`, `uri=True`). The session's row
     plus every descendant by `parent_id`, summing `tokens_input`
     (fresh), `tokens_cache_read`, `tokens_cache_write`, `tokens_output`,
     `tokens_reasoning`, `cost`. OpenCode gives a command no session id,
     so `mark` takes the most recently updated session with
     `parent_id IS NULL` and `directory` equal to the project root; the
     hook passes the id it was given.
5. **`mark` never fails a skill.** Outside any harness session, or when
   the harness's log cannot be found or read, `mark` writes nothing,
   emits a note saying why, and exits 0. It refuses only what any write
   verb refuses: a draft that does not exist, or one outside the bound
   draft scope.
6. **The hook never blocks and never prints.** A Claude Code or Codex
   `Stop` hook's stdout can carry a decision, so the hook script writes
   nothing to stdout or stderr, catches every exception, and exits 0.
   It calls the core function directly, not a CLI verb, so the policy
   guard never sees it: under a webapp draft scope a CLI write would be
   refused.
7. **Attribution in `tokens show`.** Group lines by `(harness, session)`,
   order by `ts` then file order. Walk the cumulative totals: each
   difference goes to the next mark's draft; after the last mark, to that
   mark's draft; a session with no mark goes to `unattributed`. A
   negative difference counts as 0 and sets the session's `irregular`
   flag. A session whose last line is a mark is a `lower_bound`: no hook
   closed it, so its last call or two are missing.
8. **Policy rows.** `draft tokens mark` copies `draft dossier stamp`'s
   row: tier 4, `_DD` (bound to its draft argument). `draft tokens show`
   is tier 1, `_RD`. Tier 3 is always denied to the agent
   (`Row.always_denied`), so neither may be tier 3.
9. **Webapp parity.** `show` gets `GET /api/draft/tokens/show` and a read
   case. `mark` has nothing for a person to click: `NO_ROUTE` kind
   `POSTPONED` with #1465 (the webapp's own agent runs).
10. **Code lives in a new core package, `chitragupta/core/tokens/`**, one
    module per harness reader plus session detection, the log, and
    attribution, each well under 250 code lines. `core/init.py` sits at
    250 and is not touched: `init` already copies `.claude/`, `.codex/`
    and `.opencode/` file by file, so the hooks ship by being files in
    this repository.
11. **What the screens need from `show`** (decision 6): a `summary` row
    over every row shown (sessions, harnesses, input, output, total,
    `lower_bound`), the log's `lines` count, and per-session `harness`,
    `model`, `skills`, `ended`. `cost_usd` stays in the log line and the
    payload but no screen or text table shows it. The screens list only
    drafts the log names; a draft with no tokens recorded has no row.

## Global Constraints

- Python floor and dependencies unchanged; no new package.
- At most 25 statements per function and 250 code lines per module
  (`tests/test_code_standards_scan.py`); no new register entries.
- Comments and docstrings only for binding constraints; none in tests.
- Imports one way: `cli/` and `webapp/` import `core/`, never back.
- A core function never prints; it raises a `Refusal`, emits an event
  or returns.
- No issue or PR numbers in skill files.
- No citekey in any fixture, test or doc this adds.
- Test fixtures are synthetic records in the measured shapes, written in
  `tmp_path`; never a real transcript.

## Review Focus

1. **Codex started inside Claude Code** (both env vars set): the line
   must say `codex` and carry Codex's numbers. Test in Task 2.
2. **A hook on a broken host** (log missing, a truncated last JSON line,
   `content/` unwritable, the package not importable): no output, exit
   0, nothing written. Tests in Tasks 1, 2 and 5.
3. **A skill run in a plain terminal or headless bench with no session
   env:** `mark` exits 0 with a note and writes nothing. Test in Task 3.
4. **Two sessions appending at once:** whole lines, never interleaved.
   Test in Task 2 (many writers, every line parses).
5. **A session that drafts A, then revises B:** `show` gives B the
   tokens between the two marks and after the last, A only its own.
   Test in Task 4.

---

### Task 1: Read a session's running total on each harness

**Files:**

- Create: `chitragupta/core/tokens/__init__.py`,
  `chitragupta/core/tokens/_usage.py`,
  `chitragupta/core/tokens/_claude.py`, `chitragupta/core/tokens/_codex.py`,
  `chitragupta/core/tokens/_opencode.py`
- Test: `tests/core/tokens/test_readers.py`

**Interfaces:**

- Produces:
  - `class Usage(TypedDict)`: `fresh: int, cache_read: int, cache_write: int,
    output: int, reasoning: int | None, cost_usd: float | None`
  - `class Reading(NamedTuple)`: `usage: Usage, model: str | None`
  - `_claude.reading(transcript: Path) -> Reading`
  - `_codex.reading(rollout: Path) -> Reading`
  - `_opencode.reading(db: Path, session: str) -> Reading`
  - Each raises `FileNotFoundError` for a missing file and skips any line that
    is not JSON.

- [ ] **Step 1: Write the failing tests** in
      `tests/core/tokens/test_readers.py`:
  - `test_claude_keeps_last_entry_per_message`: two entries for `msg_1` with
    `output_tokens` 10 then 50, one for `msg_2` with 5 → `output == 55`.
  - `test_claude_adds_subagent_files`: main file plus
    `<id>/subagents/agent-a.jsonl` → sums both; numbers `fresh 146+88`,
    `cache_read 7081675+342070`, `cache_write 185303+173871`.
  - `test_claude_skips_truncated_last_line`: a file ending in `{"type":"assist`
    reads without error.
  - `test_codex_takes_last_token_count_and_splits_cached`: two `token_count`
    events, last `input_tokens 13138, cached_input_tokens 6428, output_tokens
    476` → `fresh 6710, cache_read 6428, output 476`.
  - `test_opencode_sums_session_and_children`: a db with `session` rows root
    (`tokens_input 11901, tokens_cache_read 11826, tokens_output 211`) and one
    child by `parent_id` (`100, 0, 10`) → `fresh 12001, cache_read 11826, output
    221`. Build the db with only the columns Ruling 4 names.
  - `test_opencode_opens_read_only`: reading leaves the db file's mtime
    unchanged.

- [ ] **Step 2: Run, expect failure**

  Run: `.venv-full/bin/python -m pytest tests/core/tokens/test_readers.py -q`
  Expected: FAIL, `ModuleNotFoundError: chitragupta.core.tokens`.

- [ ] **Step 3: Implement the three readers** per Ruling 4. `__init__.py`
      re-exports `Usage` and `Reading` only.

- [ ] **Step 4: Run, expect pass** (same command). Then `ruff check
      chitragupta/core/tokens tests/core/tokens`.

- [ ] **Step 5: Commit** `Read a session's running token total on Claude Code,
      Codex and OpenCode`.

### Task 2: Find the current session, and append a line

**Files:**

- Create: `chitragupta/core/tokens/_session.py`,
  `chitragupta/core/tokens/_log.py`
- Modify: `chitragupta/core/tokens/__init__.py`
- Test: `tests/core/tokens/test_session.py`, `tests/core/tokens/test_log.py`

**Interfaces:**

- Consumes: Task 1's readers.
- Produces:
  - `class Session(NamedTuple)`: `harness:
    Literal["claude-code","codex","opencode"], id: str, log: Path`
  - `_session.current(environ: Mapping[str, str], root: Path) -> Session |
    None`: Ruling 3's order; locates the log per Ruling 4; None when no harness
    env or no log.
  - `_session.named(harness: str, session_id: str, transcript: str | None, root:
    Path) -> Session | None`: for the hook, which is handed its id (and, on
    Claude Code and Codex, `transcript_path`).
  - `_session.read(session: Session) -> Reading`: dispatches to the right
    reader.
  - `LOG_NAME = "tokens.jsonl"`; `_log.path() -> Path` = `config.CONTENT_DIR /
    LOG_NAME`
  - `_log.append(line: dict, path: Path | None = None) -> None`: adds `v` and
    `ts`, one `os.write`, `O_APPEND|O_CREAT`, raises `OSError`.
  - `checkpoint(harness: str, session_id: str, transcript: str | None, root:
    Path) -> None` in `__init__.py`: swallows every exception (Ruling 6).

- [ ] **Step 1: Write the failing tests**:
  - `test_codex_inside_claude_is_codex`: env with both `CLAUDE_CODE_SESSION_ID`
    and `CODEX_THREAD_ID`, a rollout file under a fake `CODEX_HOME` → `harness
    == "codex"`.
  - `test_claude_found_under_config_dir`: `CLAUDE_CONFIG_DIR=tmp`, file at
    `tmp/projects/-x/<id>.jsonl` → found.
  - `test_opencode_picks_newest_root_session_in_root`: three sessions (older
    root in root, newer root elsewhere, newest child in root) → the older root
    in root.
  - `test_no_harness_env_is_none` and `test_missing_log_is_none`.
  - `test_append_adds_version_and_time`.
  - `test_parallel_appends_never_interleave`: 8 processes × 200 lines each of
    ~400 bytes → 1,600 lines, each `json.loads`.
  - `test_checkpoint_swallows_unwritable_content`: `content/` read-only →
    returns None, no file.

- [ ] **Step 2: Run, expect failure.** `pytest tests/core/tokens -q` →
      `ImportError`.
- [ ] **Step 3: Implement** `_session.py`, `_log.py`, `checkpoint`.
- [ ] **Step 4: Run, expect pass**, then `ruff check`.
- [ ] **Step 5: Commit** `Find the running harness session and append token
      lines atomically`.

### Task 3: `draft tokens mark`

**Files:**

- Create: `chitragupta/core/tokens/_mark.py`, `chitragupta/cli/draft/tokens.py`,
  `assets/schemas/` file(s) from `scripts/gen_schemas.py`
- Modify: `chitragupta/cli/draft/__init__.py` (import, `VERBS`),
  `chitragupta/cli/command_help.py` (`HELP["draft"]`),
  `chitragupta/core/policy/rows.py` (Ruling 8),
  `tests/feature-parity/_parity_exclusions.py` (`NO_ROUTE`),
  `tests/cli/test_census.py` (leaf count +1), `tests/cli/test_command_order.py`,
  `tests/cli/test_json_refusals.py` (`ARGV`),
  `tests/feature-parity/test_parity_census.py` and `docs/CLI.md`'s rendered
  census counts
- Test: `tests/core/tokens/test_mark.py`, `tests/cli/draft/test_tokens_cli.py`

**Interfaces:**

- Consumes: `_session.current`, `_session.read`, `_log.append`.
- Produces:
  - `MARK = Invocation("draft tokens mark", Positional("draft"), Option("skill",
    "--skill", ...))`
  - `class MarkPayload(Envelope, results.Noted)`: `recorded: bool, harness: str
    | None, session: str | None, usage: Usage | None`
  - `@results.command(MARK) def build_tokens_mark(draft: str, skill: str | None)
    -> MarkPayload`
  - `render_mark(payload: MarkPayload) -> str`

- [ ] **Step 0: File the follow-up issue** ("The webapp records its own agent
      runs' tokens and shows `tokens show`"); its number goes in `NO_ROUTE` as
      `POSTPONED`.
- [ ] **Step 1: Write the failing tests**:
  - `test_mark_writes_one_mark_line`: fake Claude session env and transcript →
    one line, `kind "mark"`, `draft "x/y.md"`, `skill "draft-reviser"`, usage
    equal to the reader's.
  - `test_mark_outside_a_session_notes_and_writes_nothing`: empty env →
    `recorded is False`, a note naming the reason, exit 0, no file.
  - `test_mark_unreadable_log_notes_and_writes_nothing`.
  - `test_mark_missing_draft_refuses`: `NotFound`, exit 1.
  - CLI: `python -m chitragupta.draft tokens mark <draft> --skill s --json`
    parses to the payload; text mode prints `Recorded <harness> session <id>:
    <total> tokens so far.` or the note.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement**, add the row and `NO_ROUTE`, run
      `scripts/gen_schemas.py`, update the pinned counts and the census-rendered
      numbers in `docs/CLI.md`.
- [ ] **Step 4: Run** `pytest tests/core/tokens tests/cli tests/feature-parity
      -q`, expect pass.
- [ ] **Step 5: Commit** `Add draft tokens mark: record a session's running
      total against a draft`.

### Task 4: `draft tokens show`

**Files:**

- Create: `chitragupta/core/tokens/_show.py`, the schema file, a webapp read
  route beside the other `draft` read routes
- Modify: `chitragupta/cli/draft/tokens.py` (second subcommand), `rows.py`, the
  parity read cases (`tests/feature-parity/_parity_cases_read.py`), the same
  census tests and counts as Task 3
- Test: `tests/core/tokens/test_show.py`, `tests/cli/draft/test_tokens_cli.py`

**Interfaces:**

- Consumes: the log format (Ruling 1).
- Produces:
  - `SHOW = Invocation("draft tokens show", Option("draft", "--draft", ...),
    Option("by", "--by", ...))`, `--by` one of `draft` (default), `skill`,
    `harness`, `session`.
  - `class TokensRow(TypedDict)`: `key: str, sessions: int, input: int, output:
    int, total: int, lower_bound: bool, irregular: bool`
  - `class ShowPayload(Envelope)`: `by: str, rows: list[TokensRow],
    unattributed: TokensRow | None, skipped_lines: int`
  - `@results.command(SHOW) def build_tokens_show(draft: str | None, by: str) ->
    ShowPayload`

- [ ] **Step 1: Write the failing tests** (lines built in the test):
  - `test_two_drafts_in_one_session`: cumulative totals 100 (mark A), 250
    (checkpoint), 400 (mark B), 450 (checkpoint) → A 100, B 350.
  - `test_session_without_marks_is_unattributed`.
  - `test_last_line_a_mark_is_lower_bound`.
  - `test_falling_total_counts_zero_and_flags_irregular`.
  - `test_by_harness_and_by_skill_group`.
  - `test_unparseable_line_is_counted_not_fatal` → `skipped_lines == 1`.
  - `test_no_log_is_an_empty_answer`, not a refusal.
  - Webapp: the parity case for `GET /api/draft/tokens/show` returns the same
    payload as the CLI.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** Ruling 7; text mode prints a table `key | sessions |
      input | output | total`, a `≥` before a lower-bound total.
- [ ] **Step 4: Run** the three test directories, expect pass.
- [ ] **Step 5: Commit** `Add draft tokens show: what each draft cost, by draft,
      skill, harness or session`.

### Task 5: End-of-turn hooks on all three harnesses

**Files:**

- Create: `.claude/hooks/token_hook.py`,
  `.opencode/plugins/chitragupta-tokens.js`
- Modify: `.claude/settings.json` (`Stop`), `.codex/hooks.json` (`Stop`),
  `docs/HOOKS.md` (a row: advisory class)
- Test: `tests/test_token_hook.py`, `tests/opencode/` beside the gate plugin's
  tests

**Interfaces:**

- Consumes: `chitragupta.core.tokens.checkpoint`.
- Produces: `token_hook.py [claude-code|codex|opencode]` reading the hook's
  stdin JSON (`session_id`, `transcript_path`); the OpenCode plugin calls
  `runHook("token_hook.py", {harness: "opencode", session_id})` from
  `.opencode/chitragupta/gate.js` on `event.type === "session.idle"` with
  `event.properties.sessionID`.

- [ ] **Step 1: Write the failing tests**:
  - `test_hook_writes_a_checkpoint`: stdin
    `{"session_id":…,"transcript_path":…}` → one `checkpoint` line.
  - `test_hook_is_silent_and_exits_zero_on_every_failure`: bad JSON on stdin,
    missing transcript, read-only `content/`, `chitragupta` not importable →
    stdout and stderr empty, exit 0.
  - `test_settings_register_stop_hooks`: `.claude/settings.json` and
    `.codex/hooks.json` each have one `Stop` entry naming `token_hook.py`, in
    the same launcher form as their `SessionStart` entry.
  - `test_session_start_vets_the_new_hook`: `hook_launchers.faults()` on the
    repo's settings reports nothing.
  - `test_init_scaffolds_the_token_hook`: `chitragupta init` into `tmp_path`
    writes all three files.
  - OpenCode plugin test: a fake `session.idle` event runs `runHook` with the
    session id; other events do nothing.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement.** Copy the `SessionStart` entries' launcher form;
      `timeout` 10.
- [ ] **Step 4: Live probe on the A40 host.** In an `init`-ed copy of
      `docs/examples/sample-project` (see the bench setup: a non-editable venv,
      local Qwen on one GPU), run one short prompt on each harness that ends
      with `tokens mark`. Expect, per harness, a `mark` then a `checkpoint` line
      in `content/tokens.jsonl`; the checkpoint's total equals the run's own
      report (`result.modelUsage`, `turn.completed`, the last `step_finish`
      sum). Codex runs project hooks only once trusted: pass
      `--dangerously-bypass-hook-trust` in the probe.
- [ ] **Step 5: Run** the full suite, then **commit** `Record a token checkpoint
      at the end of every turn on Claude Code, Codex and OpenCode`.

### Task 6: The mark step in every writing and revising skill

**Files:**

- Modify, in `.claude/skills/`, `.agents/skills/` and
  `.opencode/skills/<name>-opencode/`: `survey-writer`, `draft-reviser`,
  `deep-research`, `review-digest`, `textbook-chapter-writer`,
  `thesis-chapter-writer`, `tutorial-writer`, `corpus-reviser`,
  `agenda-reviser`, `book-assembler` (30 files)
- Modify: `tests/fixtures/skill_harness_phrases.toml` if a phrase differs per
  harness; `tests/test_skill_size.py` caps where an addition crosses one (record
  the reason in the cap row)

- [ ] **Step 1: Add the step** immediately after the stamp command (after the
      final gate in `agenda-reviser`, which never stamps, and in
      `book-assembler`, marking `book.tex`):

  ````markdown
  Then record what this session spent on the draft:

  ```bash
  python -m chitragupta.draft tokens mark content/drafts/<slug>.md --skill survey-writer
  ```

  Not done until it has run; it never fails the draft and prints a note when no session is found.
  ````

  Each skill names itself in `--skill`, with the path form that skill already
  uses for its stamp.
- [ ] **Step 2: Run** `pytest tests/test_skill_harness_copies.py
      tests/test_skill_size.py tests/test_skill*.py -q`, expect pass. No
      skill-bench run (owner decision 2).
- [ ] **Step 3: Commit** `Have every writing and revising skill record its
      session's tokens against the draft`.

### Task 4b: `tokens show` carries everything the screens show

**Files:**

- Modify: `chitragupta/core/tokens/_show.py`, the `show` schema file,
  `chitragupta/cli/draft/tokens.py` (text render)
- Test: `tests/core/tokens/test_show.py`, `tests/cli/draft/test_tokens_cli.py`

**Interfaces:**

- Produces: `ShowPayload` gains `summary: TokensRow` (key `"all"`, summed
  over `rows` plus `unattributed`; `sessions` counts distinct sessions;
  `lower_bound` if any part is) and `lines: int` (non-blank lines read);
  `TokensRow` gains `harnesses: int` (distinct harnesses contributing).

- [ ] **Step 1: Failing tests**: `test_summary_sums_rows_and_unattributed`,
      `test_summary_counts_distinct_sessions_and_harnesses`,
      `test_lines_counts_non_blank_lines`, and a CLI text test that the
      table ends with an `all` row and prints `<n> lines`.
- [ ] **Step 2: Implement**, regenerate the schema, run the tokens and
      census tests, commit `Give tokens show the totals and counts the
      webapp shows`.

### Task 8: The Tokens screens

**Files:**

- Modify/Create under `frontend/src/`: the Draft workspace's Steps column
  (a Cost group between Review and Backup with one item, Tokens, showing
  the draft's total) and its panel; the Corpus screen's left panel (a
  Cost group after Topics with one item, Tokens) and its page (group-by
  pills Draft/Skill/Harness/Session, a draft dropdown, the table with its
  All row and the log's line count); the router entries; a store/API call
  to `GET /api/draft/tokens/show`; the generated API types if the SPA
  uses them.
- Test: vitest specs beside the existing screen specs; the Chrome e2e
  smoke if the screens are in its tour.

**Interfaces:**

- Consumes: `GET /api/draft/tokens/show?draft=&by=` → Task 4/4b payload.

- [ ] **Step 1: Failing vitest specs**: the Steps column shows a Cost
      group after Review with one item, `Tokens`, and `≥ 3.64M` for a
      lower-bound summary; its panel shows three tiles (total, sessions ·
      harnesses, output with its share) and one row per session, and no
      money amount; the Corpus left panel shows a Cost group after Topics
      with one item, Tokens; each pill calls the route with its `by`, the
      dropdown (filled from the `--by draft` rows) sets `draft`; a draft
      row links to that draft's Cost › Tokens; an empty log shows an
      empty state naming `tokens mark`.
- [ ] **Step 2: Implement** with the existing shadcn-vue components and
      layout of the neighbouring screens; the browser computes nothing the
      payload does not carry (sums, shares and `≥` come from it; the
      output share is `summary.output / summary.total`).
- [ ] **Step 3: Run** the frontend tests and build, then a screenshot of
      each screen against the sample project for the PR.
- [ ] **Step 4: Commit** `Show token usage per draft and across the corpus
      in the webapp`.

### Task 7: Docs, version, and a three-harness check

**Files:**

- Modify: `docs/CLI.md` (a `### chitragupta draft tokens` section),
  `docs/HARNESS.md` (the hooks per harness, Codex hook trust), `docs/TOKENS.md`
  ("Measuring": point the free route at `tokens show` and keep the recipe as
  what the readers do), `pyproject.toml` (9.12.0) and whatever
  `scripts/check_version_bump.py` requires

- [ ] **Step 1: Write the docs.** Lead with what a person runs; the line format
      (Ruling 1) and attribution (Ruling 7) in `docs/CLI.md`; "a session with no
      hook reads as a lower bound" in both.
- [ ] **Step 2: Bump** to the next MINOR.
- [ ] **Step 3: Verify end to end.** Repeat Task 5's probe with the real
      `draft-reviser` task from the issue (en-GB copy-edit of
      `staleness-chapter.md`) on all three harnesses; `tokens show --by harness`
      totals within 1% of each run's own report; paste the table into the PR.
- [ ] **Step 4: Run all local checks** (DEVELOPER-AGENTS.md "Before claiming a
      task complete"), markdownlint on the changed docs, and OpenCodeReview's
      delegate review.
- [ ] **Step 5: Commit**, open the PR (closes #1460), merge on green CI, then
      ask about the release.
