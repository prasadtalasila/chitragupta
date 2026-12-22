# Authorship journal implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development or superpowers:executing-plans to
> implement this plan task by task. Steps use checkbox syntax.

Status: **built, PR #1543.** Written 2026-12-22. The final review moved the
waiting Save before the draft is written and kept a failed end from
leaving a run open; the design says how.

**Goal:** record who wrote each unit of a draft once, when a step happens,
and report it with `review authorship`.

**Architecture:** a new package `chitragupta/core/draft/authorship/` holds
a pure core (split, diff, apply labels) and a store (journal, sidecar,
open run, waiting Saves). The snapshot, run, rollback, carry and Save
paths call it. The review layer only reads it.

**Tech stack:** Python 3.12+, `difflib`, FastAPI, Vue 3 and vitest.

**Spec:** [1533-authorship-journal-design.md](1533-authorship-journal-design.md)
for behaviour, [docs/AUTHORSHIP.md](../docs/AUTHORSHIP.md) for the formats.

## Global constraints

- One branch, `1533-authorship-journal`, one PR, version 9.29.0.
- At most 25 statements a function and 250 code lines a module.
- 100% line and branch coverage. Tests carry no docstrings and no
  full-line comments. Comments elsewhere state binding constraints only.
- Core never prints or exits: notes go through `events.note`. A recording
  failure is a note, never a refusal of the command that triggered it.
- Nothing in `core/draft/` imports `core/review/`.
- `PERSON = "person"`; an agent's `for` is `"person"`; format `v` is 1.
- No citekey is written anywhere but from the sample project's own.
- Commits carry no AI co-author. Never edit generated schemas by hand.

## Review focus

Each line has its test in the task named.

1. A Save, then a terminal run ending before the Save is recorded: the
   saved words are the person's (Task 4).
2. A journal another machine wrote, with no `head` or `labels.json`:
   labels are right and the next edit is recorded (Task 3).
3. A half-written last journal line, or an entry of an unknown kind: the
   first is skipped and appended after; the second is a clear refusal in a
   report and a note elsewhere (Task 3).
4. CRLF drafts, empty drafts, a draft deleted mid-run: no exception, and
   line endings alone change no label (Task 4).
5. Two processes recording one draft at once: both steps are kept, in
   order (Task 4).

## Files

| File | Responsibility |
| --- | --- |
| `core/draft/authorship/__init__.py` | Re-exports the functions other layers call |
| `core/draft/authorship/_units.py` | Text to units. Replaces `core/review/_retention_words.py` |
| `core/draft/authorship/_diff.py` | Two unit lists to operations |
| `core/draft/authorship/_labels.py` | Apply an entry to labels and totals; replay |
| `core/draft/authorship/_store.py` | Paths, lock, journal lines, `head`, sidecar, open run, waiting Saves |
| `core/draft/authorship/_backfill.py` | Snapshots to inferred steps |
| `core/draft/authorship/_record.py` | Start, finish, step, saved, drain, at_snapshot, joined |
| `core/draft/authorship/_read.py` | Labels for the live text, writing nothing |
| `core/review/authorship.py`, `_authorship_render.py` | The aid and its rendering |
| `cli/review/authorship.py` | Its argparse front end |

Deleted: `core/review/retention.py`, `_retention_attribute.py`,
`_retention_words.py`, `_retention_render.py`, `cli/review/retention.py`.

---

### Task 1: Units

**Files:** create `_units.py`; test
`tests/core/draft/authorship/test_units.py`.

**Produces:**

```python
KINDS = ("word", "equation", "code", "figure")

@dataclass(frozen=True)
class Unit:
    kind: str
    text: str          # what is compared and stored
    key: str | None    # figure name or equation label
    start: int
    end: int

def units(text: str, is_tex: bool) -> list[Unit]   # in text order
```

- [ ] Write failing tests:
  - `test_words_are_todays_words`: over every `.md` and `.tex` draft in
    `docs/examples/sample-project/content/drafts`, the `word` units that do
    not start with `$` or `\(` equal the old `words()` by text and offsets.
  - `test_inline_math_is_one_word`: `units("so $a + b$ holds\n", False)`
    gives texts `["so", "$a+b$", "holds"]`. Whitespace is dropped, so
    journal text splits on spaces exactly.
  - `test_math_marker_makes_an_equation`: a fence under
    `<!-- equation: energy -->` and `<!-- math -->` is one `equation` with
    key `energy`; its text holds both markers and the fence.
  - `test_display_math_both_formats`: `$$...$$`, `\[...\]` and
    `equation`/`align` environments are equations; `\label{eq:x}` gives key
    `eq:x`; a `$$` inside a code block is not one.
  - `test_code_blocks`: a tagged fence, and `lstlisting` in LaTeX, are one
    `code` unit each. A `{=latex}` fence is none and its words count as
    before. Inline code and `(1) [@key]` citations give no unit.
  - `test_figure_counts_once`: a repeated marker, or LaTeX's `\input` plus
    comment, is one `figure` whose text and key are `figures/<base>`.
- [ ] Run `.venv-full/bin/python -m pytest tests/core/draft/authorship -q`;
  expect import errors.
- [ ] Implement `units`. Move the word patterns here; find fences with
  `_code_regions.fenced_bodies` kept only where
  `non_prose_spans(code_only=True)` agrees, and figures with
  `_versions_figures.figure_names`.
- [ ] Tests pass; commit "Split a draft into words, equations, code blocks
  and figures".

### Task 2: Diff and labels

**Files:** create `_diff.py`, `_labels.py`; tests `test_diff.py`,
`test_labels.py`, `old_labelling.py` (a frozen copy of today's
`_retention_attribute.py` and `_retention_words.py`).

**Produces:**

```python
Op = list[Any]                       # as stored: ["k", n], ["m", i], ...
def operations(old: list[Unit], new: list[Unit]) -> list[Op]

@dataclass
class Labels:
    authors: list[str]               # one per unit: "person" or a run id
    kinds: list[str]
    written: Counter[str]
    removed: Counter[tuple[str, str]]   # (who removed, whose)
    agents: dict[str, dict]          # run id -> skill, harness, session, for

def applied(before: Labels, entry: dict) -> Labels
def replayed(entries: list[dict], upto: str | None = None) -> Labels
def units_of(entries: list[dict]) -> list[Unit]    # the stand-in for head
```

How `operations` works, since the tests alone do not fix it:

1. Diff the `word` units with
   `SequenceMatcher(None, old, new, autojunk=False)`, untrimmed.
2. Pair the other units, same kind only: by key; then by equal text in
   order; then, for unkeyed equations and code blocks, in order within the
   same gap between already matched units.
3. Pairs that keep old and new order beside the word pairs become keeps.
   Any other pair becomes `["m", old_index]` at its new place, and its old
   place is covered by a `d`.

`applied` counts a `d` in `removed` except for units an `m` in the same
entry names, and adds to `written` only for `i` and `u`. A `restore` takes
`authors` and `kinds` from `replayed(..., upto=labels_of)` and keeps
`written` and `removed`.

- [ ] Write failing tests:
  - `test_the_pages_first_example`: the texts of `e1`, `e2`, `e3` and
    `e5` in AUTHORSHIP.md, with `ben` as a second person id and `r8`'s
    step, give the page's operations, label runs, `written` and `kept`
    exactly.
  - `test_the_pages_second_example`: `["k", 23], ["i", ...]` for a fixed
    sign and two rewritten code lines, then units 15, 2 and 8.
  - `test_moved_block_keeps_its_author`: swapping a code block with a
    paragraph emits an `m`, adds nothing to `written` or `removed`.
  - `test_renamed_figure_is_new`, `test_relabelled_equation_is_new`,
    `test_split_code_block_second_part_is_new`.
  - `test_word_labels_match_the_old_labelling`: 500 seeded random histories
    of edits, runs and rollbacks over a 40-word vocabulary, some with
    equations and code between the words, no inline mathematics. Every
    word's label equals `old_labelling.attribute`'s.
  - `test_units_of_matches_the_text`: kinds and texts equal `units(text)`
    when no kept block was edited.
- [ ] Run; expect failures. Implement. Tests pass; commit "Diff units and
  carry their authors".

### Task 3: Store, backfill and reading

**Files:** create `_store.py`, `_backfill.py`, `_read.py`; tests
`test_store.py`, `test_backfill.py`, `test_read.py`.

**Produces:**

```python
class NewerJournal(Refusal): ...

@dataclass
class State:
    entries: list[dict]
    labels: Labels
    units: list[Unit]
    fingerprint: str                 # the text the state describes

def folder(draft: Path) -> Path
def locked(draft: Path) -> ContextManager[None]   # waits up to 60 s
def load(draft: Path) -> State
def append(draft: Path, state: State, text: str, author: dict,
           *, inferred: bool = False) -> State
def step(state: State, text: str, is_tex: bool, author: dict,
         *, inferred: bool = False) -> tuple[State, dict | None]   # pure

def history(draft: Path) -> list[tuple[str, dict]]  # (text, author) steps

@dataclass
class Labelled:
    units: list[Unit]                # of the live text
    labels: Labels
    text: str
    unrecorded: bool
    run_open: bool

def labelled(draft: Path, notes: list[str]) -> Labelled
```

`step` returns no entry when the fingerprint is unchanged, and a `restore`
when the author is a person and an earlier entry ended at that
fingerprint, naming the latest. Fingerprints are `spec.digest` of
`_as_read_text`. `history` applies today's `step_of` rules, moved here.
Each write goes entry, `head`, `labels.json`.

- [ ] Write failing tests:
  - `test_entry_and_sidecar_match_the_page`: field names, the order of
    keys and the `runs` pairs are the page's.
  - `test_restore_uses_the_latest_entry`: two entries end at one text.
  - `test_an_agent_returning_to_an_old_text_is_an_edit`.
  - `test_lost_cache_is_rebuilt`: delete `head`, `labels.json`, or both,
    with the draft unchanged and then edited; labels equal the uncut run.
  - `test_crash_between_writes`: fail before each of the three writes;
    the next step gives the same labels and one entry a step.
  - `test_torn_last_line` and `test_newer_journal_is_refused`.
  - `test_backfill_matches_the_old_report`: for each history in today's
    `tests/core/review/test_retention.py`, word labels equal the old ones,
    skills are kept, every entry is `inferred`.
  - `test_unreadable_snapshot_is_skipped_with_a_note`.
  - `test_reading_changes_no_file`: hash the dossier tree around
    `labelled`, with and without a journal, and mid-run.
- [ ] Run; expect failures. Implement with `_file_lock.held`, polled.
  Tests pass; commit "Store the authorship journal and read it back".

### Task 4: Recording

**Files:** create `_record.py`; modify
`core/draft/dossier/_checkpoints.py`, `_versions.py` (`take`),
`_retrieval.py` (`mark_revision`), `_rollback.py`,
`core/draft/carry/apply.py`, `undo.py`; tests `test_record.py`,
`test_record_callers.py`.

**Produces:**

```python
@dataclass(frozen=True)
class Run:
    harness: str
    session: str | None
    skill: str | None = None
    turn: str | None = None          # a webapp turn's id

def start(draft: Path, run: Run) -> None
def finish(draft: Path, run: Run) -> None
def person_step(draft: Path) -> None
def saved(draft: Path, before: str, after: str) -> None   # no diff
def drain(draft: str) -> None                             # for the spare lane
def at_snapshot(draft: Path, where: Where | None, *, ends_run: bool) -> None
def joined(draft: Path, turn: str, session: str) -> None
```

All take the lock, drain waiting Saves, and turn `OSError`, `ValueError`,
`NewerJournal` or a lock timeout into `events.note`. `saved` keeps
`before` only when the draft has no journal.

Call sites:

- `checkpoint(draft, phase, skill, where, turn=None)` calls `start` or
  `finish` before `take`.
- `take(..., ends_run=True, in_session=True)` calls `at_snapshot` first,
  except for `agent-run` and for a `mark-revision` with a session.
  `in_session=False` passes no session. `take_webapp_snapshot` and
  `take_bind_snapshot` pass `in_session=False`, since the webapp may itself
  have been started inside an agent session.
- `mark_revision` inside a session calls `start` before its snapshot.
- Rollback's, carry's and Undo's own snapshots pass `ends_run=False`; each
  then calls `person_step` for every draft it wrote.

- [ ] Write failing tests, one for each row of the design's
  [labels that change on purpose](1533-authorship-journal-design.md#labels-that-change-on-purpose),
  and:
  - `test_run_is_credited_and_person_edits_before_it_are_not`.
  - `test_rollback_in_the_agents_shell_is_the_persons`: mid-run, the
    restored paragraph is the person's; words the run writes after it are
    the run's.
  - `test_carry_in_the_agents_shell_is_the_persons`, and its Undo restores
    the labels.
  - `test_a_persons_snapshot_ends_the_run`.
  - `test_a_run_that_never_ends_is_the_persons_at_the_next_start`.
  - `test_waiting_save_is_recorded_before_a_finish`.
  - `test_turn_with_a_late_session_id`: start with none, `joined`, a skill
    start and finish inside, then the turn's finish.
  - `test_rollback_on_an_old_draft_converts_it_first`.
  - `test_crlf_empty_and_deleted_drafts`.
  - `test_two_processes_record_in_turn`: two subprocesses, both kept.
  - `test_a_failure_is_a_note`: an unwritable folder; `take` succeeds.
- [ ] Run; expect failures. Implement. The new tests, `tests/core/draft`
  and `tests/webapp` pass; commit "Record authorship at each run,
  snapshot, rollback and carry".

### Task 5: Webapp recording

**Files:** modify `webapp/_routes/draft_text.py`,
`webapp/agent/_turn_checkpoints.py`, `webapp/agent/session.py`; tests
beside theirs under `tests/webapp/`.

- [ ] Write failing tests:
  - `test_save_leaves_its_text_and_answers`: the response comes before any
    entry exists, and `pending/` holds the text.
  - `test_save_is_recorded_after_the_response`: one entry, by `person`.
  - `test_a_refused_lane_leaves_the_save_waiting`: `Dropped` or a full
    queue is logged, the Save still answers 200.
  - `test_first_turn_of_a_new_conversation_is_the_agents`: with
    `fake_claude.py`, whose session id arrives after the prompt.
  - `test_a_save_between_turns_is_the_persons`.
- [ ] Implement. `_save` snapshots with `ends_run=False`, then calls
  `saved`. The route submits `drain` to the spare lane
  (`_spare.begin(request, "authorship", drain, draft=...)`) and does not
  wait. Add its module to the warm list. `TurnCheckpoints` makes a `uuid4`
  turn id at each start and gains `joined`; `Session._event` calls it once
  a running turn's `adapter.session_id` becomes known.
- [ ] Tests pass; commit "Record a webapp Save and turn as they happen".

### Task 6: `review authorship`

**Files:** create `core/review/authorship.py`,
`core/review/_authorship_render.py`, `cli/review/authorship.py`; delete the
five retention modules; modify `core/review/__init__.py`, `_aids.py`,
`agenda/_sources.py`, `core/policy/rows.py` (121, 122), `display.py`,
`cli/command_help.py`, `cli/review/_registry.py`, `cli/draft/dossier.py`,
`webapp/_routes/review_reads.py`, `review_writes.py`, `read_views.py`,
`write_views.py`; regenerate `assets/schemas/`; rename the two retention
test files; update the tests that name the verb.

**Produces:**

```python
class AuthorRow(TypedDict):
    author: str                      # "person" or "agents"
    words: int
    equations: int
    code: int
    figures: int
    written: int
    kept: int
    share: int                       # whole percent of the draft's units

class TintRange(TypedDict):
    line: int
    start: int
    end: int
    kind: str
    skill: str                       # or "webapp turn (<harness>)"
    text: str

class AuthorshipReport(review.AidEnvelope):
    rows: list[AuthorRow]            # person first, then agents
    units: int
    tint: list[TintRange]
    counted: str

build_authorship(draft, *, formats, write)   # INVOCATION "review authorship"
```

- [ ] Write failing tests:
  - `test_the_two_rows`: the table text for the person's 13 and the
    agents' 12 of 25 units is exactly the design's block.
  - `test_shares_and_kinds`: the page's second example, one person, gives
    15 + 2 and 8 units, 68% and 32%.
  - `test_notes`: "N units changed since the last record are counted as
    yours until the open agent run ends." with a run open; "No agent run
    is on record for this draft." with none.
  - `test_no_word_diff_on_recorded_text`: patch `SequenceMatcher` to
    raise; the report still works.
  - `test_tint_names_the_skill_and_marks_whole_units`.
  - `test_retention_is_gone`: `review retention` exits 2 as an unknown
    verb, and `retention` is not in `review.AIDS`.
- [ ] Implement; run `python -m scripts.gen_schemas`. The suites
  `tests/core/review`, `tests/cli`, `tests/core/policy` and
  `tests/feature-parity` pass; commit "Replace review retention with
  review authorship".

### Task 7: The Read view

**Files:** modify `frontend/src/api/reads.ts`, `document/tint.ts`,
`styles/base.css`, `workspace/catalogue.ts`, `versions/VersionsView.vue`;
rename `tests/retention-tint.test.ts` and
`e2e/docs-retention-screenshots.test.ts`.

- [ ] Write failing vitest cases: a `word` range tints as today with the
  title `Untouched since survey-writer wrote it`; an `equation`, `code` or
  `figure` range puts class `agent-tint-block` and the title
  `Created by survey-writer` on the rendered block holding its line;
  `clearTint` removes both; inline mathematics tints its `.katex` element.
- [ ] Implement. The catalogue entry is `Authorship`. `npm run test`,
  `lint`, `typecheck`, `build` and `size` pass; commit "Tint agent-made
  equations, code blocks and figures".

### Task 8: Docs, version and proof

**Files:** the pages that name `review retention` (`docs/CLI.md`,
`REVIEW.md`, `FEATURES.md`, `DRAFT-ITERATION.md`, `DOSSIER.md`,
`PACKAGING.md`, `INSPIRATION.md`, `PERFORMANCE.md`, `FEATURE-ROADMAP.md`,
`DIAGRAMS.md` with its exports, `docs/web/*`), the demo-recorder tours,
`pyproject.toml`, `uv.lock`.

- [ ] Sweep: `grep -rn retention` finds only history, #1539's scope and
  unrelated uses. Re-check `AUTHORSHIP.md` against the code, and
  `DESIGN.md`'s section on recorded authorship.
- [ ] Set 9.29.0 and run `uv lock`.
- [ ] Measure #1533's synthetic draft at 80 snapshots, before and after;
  put both times and the backfill time in the PR.
- [ ] Run a real session end to end in a scratch project: init, a run, a
  Save, a rollback, `review authorship`, and the Read view's tint in both
  themes with a screenshot.
- [ ] Run the full suite with coverage, `bash scripts/check_local.sh`,
  `uv lock --check`, the e2e suite, and OpenCodeReview's delegate review.
- [ ] Commit, open the PR with its "Schema changes" line, wait for CI.
