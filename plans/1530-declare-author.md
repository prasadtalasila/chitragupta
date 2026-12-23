# Declare author: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** A person can declare who wrote a draft's unrecorded text, and a
rollback keeps that answer.

**Architecture:** One new journal entry kind, `declare`, names the entries it
covers. Replay reads a covered entry as if the declared author had made it, so
reports, merges, carries and rollbacks need no rules of their own.

**Tech stack:** Python stdlib, pydantic routes, Vue 3, TypeScript, vitest.

**Spec:** [1530-declare-author-design.md](1530-declare-author-design.md).

## Global constraints

- Branch `1530-declare-author`, one PR for #1530 and #1541, one MINOR bump:
  9.36.0, or the next free MINOR.
- No journal line is rewritten or deleted. `v` stays 1.
- A draft with no declaration reports exactly as today, apart from new JSON
  fields and the corrected sentence about `corpus-reviser`.
- Line and branch coverage 100%; `max-args` 5, `max-locals` 15, 250 code
  lines a file, 25 statements a function.
- Comments and docstrings only for critical constraints; none in tests.
- No citekey is generated or rewritten, and no new gate.
- Put `$PWD/.venv/bin` first on `PATH` in every shell call.

## Review focus

| Input | Expected | Task |
| --- | --- | --- |
| Rollback to a snapshot older than the declaration | Its words come back under the declared author | 1 |
| `--author ben --unrecorded` on an old draft never recorded | Only the difference from the last snapshot is `ben`'s | 2 |
| Snapshots A, B, A, declared `--at` the third | B is covered as well | 2 |
| A webapp Save still waiting when the command runs | Recorded first, and stays the saver's | 2 |
| Two co-authors declare the same draft differently | Both machines read the same answer | 1 |

## Task 1: Replay a declaration

**Files:** create `core/draft/authorship/_declared.py`; modify `_labels.py`,
`_files.py`, `_store.py`, `_record.py`, `_origin.py`, `_read.py`; test
`tests/core/draft/authorship/test_declared.py`.

**Produces:**

- `_labels.DECLARE = "declare"`
- `_declared.AGENT = "declared"`, `_declared.PREFIX = "declared:"`
- `_declared.credited(entry: Entry) -> str`: the label an entry gives
- `_declared.plain(who: str) -> str`: `declared:ben` to `ben`
- `_declared.is_declared(who: str) -> bool`
- `_declared.overlaid(entries: list[Entry]) -> list[Entry]`: covered entries
  as copies with `by` and `declared_by` replaced, and undeclared worked-out
  runs in `c` and `cu` renamed
- `step(state, text, tex, by, told: dict | None = None)`: `told` is
  `{"inferred": True}` or `{"declared_by": "ana"}` and replaces `inferred`

- [ ] **Step 1: Write the failing tests**, on journals built with
  `add_lines` and the helpers:

| Test | Assertion |
| --- | --- |
| `test_a_covered_entry_is_the_declared_authors` | `by_author == {"declared": 4}` |
| `test_a_rollback_to_a_covered_text_keeps_the_declared_author` | #1541's example: 10 units, all `declared`, after `rollback(draft, "001")` |
| `test_observed_steps_keep_their_author` | a run's 3 words and a Save's 2 are unchanged |
| `test_a_declared_person_is_told_apart` | `by_author == {"declared:ben": 4}` |
| `test_the_latest_declaration_wins` | `agents`, then `ben`: all `declared:ben` |
| `test_two_machines_read_one_answer` | both file orders of `ana.jsonl` and `ben.jsonl` give equal labels |
| `test_a_carried_run_with_no_author_is_covered` | `["person", 2, true]` changes; `["ana", 2]` and `["declared:ben", 2, true]` do not |
| `test_kept_is_written_less_removed` | holds for each author after a covered deletion |
| `test_a_declared_name_no_one_can_have_is_damage` | `declared:NO` raises `JournalRefused` |
| `test_a_carry_takes_declared_labels_along` | the target's run is `["declared:ben", 2, True]` |

- [ ] **Step 2:** Run `pytest tests/core/draft/authorship/test_declared.py`.
  Expected: collection fails, no module `_declared`.
- [ ] **Step 3: Implement.** `_replay` walks `overlaid(entries)`. On a
  `declare` entry it keeps the branch and changes only its `entry` id.
  `applied` uses `credited`. While any declaration exists, a non-empty
  `removed` is recomputed with `_deleted`, so counts follow the new names.
  `_marked` treats `declared_by` like `inferred`. `_FIELDS[DECLARE]` is
  `("covers", "declared_by")`. `impossible` accepts `declared:<valid id>`.
- [ ] **Step 4:** Run `pytest tests/core/draft`. Expected: all pass.
- [ ] **Step 5:** Commit "Read a declared author from the authorship journal".

## Task 2: Write a declaration

**Files:** create `core/draft/authorship/_declare.py` and
`core/draft/dossier/_declare_author.py`; modify `authorship/__init__.py`; test
`tests/core/draft/authorship/test_declare.py`.

**Consumes:** task 1's names, `_record._Recorder`, `_files.locked`.

**Produces:**

```python
@dataclass(frozen=True)
class Claim:
    author: str
    at: str | None = None
    unrecorded: bool = False

@dataclass(frozen=True)
class Declared:
    units: int
    steps: int
    snapshot: str | None

def planned(draft: Path, claim: Claim) -> Declared: ...
def declare(draft: Path, claim: Claim) -> Declared: ...
def build_dossier_declare_author(
    draft: str, author: str, *, at: str | None = None, unrecorded: bool = False
) -> DossierDeclareAuthorPayload: ...
```

`units` counts the units of the present text whose label changes. `steps` is
the number of entries covered, or 1 for an `--unrecorded` step. The payload is
`Envelope` and `Noted` with `draft`, `author`, `snapshot`, `units`, `steps`.

- [ ] **Step 1: Write the failing tests:**

| Test | Assertion |
| --- | --- |
| `test_an_old_draft_never_recorded` | inferred entries and one `declare` are written; every unit `declared` |
| `test_an_old_draft_already_recorded` | earlier journal lines are byte-identical; one line added |
| `test_at_leaves_later_text` | words added after 003 with no record stay `person` |
| `test_at_covers_a_text_between_two_equal_snapshots` | A, B, A at 003, then a rollback to 002: all `declared` |
| `test_at_ignores_a_later_rollback_to_the_same_text` | text recorded after 001 is not covered by `--at 001` |
| `test_unrecorded_takes_only_the_change` | 14 + 11 words keep their author, 1 is `declared:ben` |
| `test_unrecorded_on_a_draft_never_recorded` | only the difference from the last snapshot is `declared:ben` |
| `test_unrecorded_again_corrects_the_author` | `ben`, then `cara` with nothing new: `declared:cara` |
| `test_a_baseline_leaves_an_unrecorded_step` | `ben`'s step stays `declared:ben` after `--author agents` |
| `test_a_waiting_save_is_recorded_first` | the Save's words stay the saver's; `pending/` is empty |
| `test_planned_writes_nothing` | `tree(folder)` is equal before and after |
| `test_a_draft_with_two_heads` | one `merge` entry, then the `declare`, whose `prev` has one id |

- [ ] **Step 2: Write the refusal tests**, each also asserting that no file
  changed:

| Case | Refusal |
| --- | --- |
| no such draft, or no dossier | `NotFound` |
| `--author Bad!` | `UsageRefused`, naming the id rule |
| `--at` with `--unrecorded` | `UsageRefused` |
| nothing with a worked-out author | `Conflict`: "Every word of `<draft>` in question has a recorded author; nothing was declared." |
| nothing unrecorded, last step observed | `Conflict`: "`<draft>` holds no unrecorded change; nothing was declared." |
| snapshot unknown to the journal | `Conflict`, naming the snapshot |
| baseline, run open and draft changed | `Conflict`: "An agent run is open for `<draft>`. Declare once it has ended, or take a snapshot to end it." |
| another command holds the lock | `Conflict`: "Another command is recording `<draft>`; try again." |

- [ ] **Step 3:** Run the file. Expected: import error.
- [ ] **Step 4: Implement.** `planned` and `declare` share one function that
  builds the new state in memory; only `declare` takes `locked` and commits.
  `declare` raises where recording elsewhere leaves a note.
- [ ] **Step 5:** Run `pytest tests/core/draft`. Expected: all pass.
- [ ] **Step 6:** Commit "Let a person declare who wrote unrecorded text".

## Task 3: Report it, and correct the `corpus-reviser` claim

**Files:** modify `core/review/_authorship_render.py`,
`cli/review/authorship.py`; test `tests/core/review/test_authorship.py`,
`tests/cli/review/test_authorship.py`; regenerate schemas with
`scripts/gen_schemas.py`.

**Produces:** `AuthorRow["declared"]: int`, `TintRange["declared"]: bool`,
`declared_line(rows) -> str | None`.

- [ ] **Step 1: Write the failing tests.**
  - `declared:ben` and `ben` make one row, `ben`, with `declared` 40.
  - `declared_line` gives `Declared, not recorded: 1200 of agents' units, 40
    of ben's.`, and None with nothing declared. The CLI text and the Markdown
    both print it under the table.
  - A tinted range of declared text has `declared` true, and `skill` "" for
    agents.
  - `COUNTED` no longer names `corpus-reviser`. It ends: "Text with no record
    counts as the person's until its author is declared."
  - `test_a_corpus_reviser_run_is_the_agents`, in a harness session:
    `mark_revision`, an edit, `build_tokens_mark(draft, "corpus-reviser")`.
    The new words are the agents'.
- [ ] **Step 2:** Run them. Expected: all fail but the last, which shows that
  the old claim was wrong. If the last fails, stop and tell the owner.
- [ ] **Step 3:** Implement, regenerate the schemas, rerun. Expected: pass.
- [ ] **Step 4:** Commit "Show declared text in review authorship".

## Task 4: The CLI, denied to an agent

**Files:** create `cli/draft/_dossier_declare_author.py`; modify
`cli/draft/dossier.py`, `_dossier_writes.py`, `core/policy/rows.py`; test
`tests/cli/draft/test_dossier.py`, `test_authored_json.py`,
`tests/cli/test_json_refusals.py`, `tests/core/policy/test_decide_tier4.py`,
`tests/core/test_terminal_profile.py`.

- [ ] **Step 1: Write the failing tests.**
  - Text: `Declared agents the author of 1200 units of <draft>, up to snapshot
    003.` The last clause appears only with `--at`.
  - `--author` is required. `--at` and `--unrecorded` reach the builder.
  - The recorded `command` reproduces every flag given.
  - `Row(137, "draft dossier declare-author", 4, refused=True)`. The spellings
    in `test_decide_tier4.py:59-65` are denied for this verb too.
- [ ] **Step 2:** Run them. Expected: argparse rejects `declare-author`.
- [ ] **Step 3:** Implement, following `skeleton` in each file. Regenerate the
  schemas. Run `pytest tests/cli tests/core/policy`. Expected: pass.
- [ ] **Step 4:** Commit "Add draft dossier declare-author".

## Task 5: The webapp

**Files:** modify `webapp/_routes/draft_authored.py`, `authored_views.py`,
`frontend/src/workspace/catalogue.ts`, `versions/VersionsView.vue`,
`runs/CommandForm.vue`, `document/tint.ts`; test
`tests/webapp/test_webapp_declare_author.py`,
`tests/feature-parity/_parity_cases_authored.py`,
`frontend/tests/versions-declare.test.ts`,
`frontend/tests/authorship-tint.test.ts`.

**Produces:** `POST /api/draft/dossier/declare-author`, row 137, body
`{draft, author, at?, unrecorded?}`, confirmed like every tier-4 route; and
the step `declare-author`, group `backup`, label "Declare author".

- [ ] **Step 1: Write the failing tests.**
  - The confirmation is titled "Declare the author?" and gives `planned`'s
    units, author and snapshot. A refusal arrives before the dialog opens.
  - The route's payload equals the CLI's (parity case).
  - **Declare author…** at the top of Versions opens the step with no
    snapshot. On a row it opens with `at` set to that row's folder. Rows with
    no dossier have the button too.
  - The form's `at` field lists snapshots as `against` does.
  - Hover text: `Written by ben (declared)`, and `Written by an agent
    (declared)`.
- [ ] **Step 2:** Run both suites. Expected: 404, and no such button.
- [ ] **Step 3:** Implement; rebuild the bundle; check its size cap.
- [ ] **Step 4:** Drive it once in headless Chrome: declare an old draft from
  Versions, then see the tint in Read. Keep a screenshot for the owner.
- [ ] **Step 5:** Commit "Declare an author from the Versions screen".

## Task 6: Docs, version and shipping

**Files:** `docs/AUTHORSHIP.md` (status, Declared steps, entry table, limits),
`docs/CLI.md`, `docs/REVIEW.md`, `docs/web/REVIEW.md`, `docs/DOSSIER.md`,
`docs/DRAFT-ITERATION.md`, `docs/APPROVAL-MODEL.md`, `docs/FEATURES.md`,
`pyproject.toml`, `uv.lock`.

- [ ] **Step 1:** Update the docs. State that `code/` and solution folders are
  not covered, and that a paste must be declared before it is recorded. Remove
  the claim that `corpus-reviser` marks no start.
- [ ] **Step 2:** Bump to 9.36.0. Run `scripts/check_local.sh`. Expected: every
  check passes, coverage 100%.
- [ ] **Step 3:** Review the branch, fix what it finds, push, open one PR that
  closes #1530 and #1541.
- [ ] **Step 4:** Merge with `scripts/merge_pr.py` once CI is green. Ask the
  owner before releasing.
