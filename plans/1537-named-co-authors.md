# Named co-authors: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `review authorship` and the Read view show each named person's
words apart, and two people's work merges without losing who wrote what.

**Architecture:** Each machine appends to `journal/<id>.jsonl` and reads
every file there as one graph ordered by `prev`. When the graph has several
ends, the next recorded step writes one `merge` entry built from the
operations that exist. Reports and the webapp read the same labels as today.

**Tech stack:** Python stdlib, Vue 3, TypeScript, vitest, puppeteer.

**Spec:** [1537-named-co-authors-design.md](1537-named-co-authors-design.md).
Read it first; formats are in [docs/AUTHORSHIP.md](../docs/AUTHORSHIP.md).

## Global constraints

- Branch `1537-named-co-authors`, one PR, one MINOR bump: 9.33.0, or the
  next free MINOR if that is taken.
- Default id `person`. With it, report rows, explanatory text, Markdown and
  the Read view are unchanged.
- Reports write nothing. A failure to record is a note, never a refusal.
- No journal line is rewritten or deleted. `v` stays 1.
- Line and branch coverage 100%. `max-args` 5, `max-locals` 15.
- Comments and docstrings only for critical constraints; none in tests.
- No new write outside `tests/core/test_write_census.py`'s map: add each new
  writing function there as `"authorship"`, or under row 32 for `restore`.
- After any payload type changes: `python -m scripts.gen_schemas`.
- The initial JS budget is nearly spent: new UI loads lazily, and
  `npm --prefix frontend run size` must pass.
- Setup in a fresh worktree: `uv sync --extra dev --extra enrich`,
  `cp config.toml.example config.toml`, `npm --prefix frontend ci`. Never run
  pytest from `.venv-full`.

## Review focus

1. The id changed halfway through a draft: two files, one line of work, no
   merge entry (Task 2).
2. Git on Windows turned the journal's line ends into CRLF: it still reads
   (Task 2).
3. A co-author's clock is wrong, so an entry is dated before the one it
   follows: order still comes from `prev` (Task 2).
4. Text is carried out of a draft whose journal has two ends: the carried
   words keep both people's names (Task 4).
5. The report is run before anyone records the merge: same labels as after,
   and no file changes (Task 3).

## Files

| File | Responsibility |
| --- | --- |
| `core/config.py`, `core/config_load.py` | `AUTHOR_ID` and its check |
| `core/draft/authorship/_history.py` (new) | The graph: order, heads, repeated ids. Pure |
| `core/draft/authorship/_merge.py` (new) | A merge's operations from its heads. Pure |
| `core/draft/authorship/_labels.py` | Replay along `prev`, `merge` included |
| `core/draft/authorship/_store.py` | All journal files, `State.branches`, writing under one's own name |
| `core/draft/authorship/_shared.py` (new) | `.gitignore`, `.gitattributes`, joining journal lines |
| `core/draft/authorship/_record.py`, `_read.py`, `_origin.py`, `_carry.py` | Use the configured id; carry on a graph |
| `core/draft/dossier/_archive.py` | Record before export; join on restore |
| `core/review/_authorship_render.py` | Rows, text and ranges by author |
| `frontend/src/document/tint.ts`, `workspace/DraftToolbar.vue`, `workspace/AuthorToggles.vue` (new), `styles/` | Highlight by author |

Paths under `core/` are in `chitragupta/`.

---

### Task 1: The configured id

**Files:** `core/config_load.py`, `core/config.py`, `config.toml.example`;
test `tests/core/test_config.py`.

**Produces:** `config.AUTHOR_ID: str`;
`config_load._get_author_id(env_var: str, *toml_path: str, default: str) -> str`.

- [ ] **Step 1: Failing tests**, in the file's existing reload style:

```python
@pytest.mark.parametrize("name", ["ana", "ana-b2", "9lives", "a" * 32, "person"])
def test_author_id_is_read(name): ...      # config.AUTHOR_ID == name

def test_author_id_defaults_to_person(): ...  # no [author] section

@pytest.mark.parametrize("name", [
    "", "Ana", "ana b", "-ana", "ana.b", "../ana", "a" * 33,
    "agents", "declared", "r0123456789ab", "snapshot-003", "con", "lpt1",
])
def test_a_bad_author_id_is_refused(name): ...  # ValueError, message holds "author/id" and repr(name)
```

- [ ] **Step 2:** Run `pytest tests/core/test_config.py -k author -q`. Expect failures.
- [ ] **Step 3:** Implement. Environment variable `AUTHOR_ID`, path
  `("author", "id")`. Pattern `[a-z0-9][a-z0-9-]{0,31}`, whole string. Refuse
  `agents`, `declared`, `r[0-9a-f]{12}`, `snapshot-.*`, and `con`, `prn`,
  `aux`, `nul`, `com0`–`com9`, `lpt0`–`lpt9`. Message: `author/id (or
  AUTHOR_ID) must be lowercase letters, digits and hyphens, at most 32, and
  not a reserved name; not 'Ana'.`
- [ ] **Step 4:** Add to `config.toml.example`:

```toml
[author]
# Your short name in `review authorship`, when several people write one
# draft. Set it before you share a draft: words recorded earlier keep the
# name they were recorded under. Lowercase letters, digits and hyphens.
#                                                        Default: person
id = "person"
```

- [ ] **Step 5:** Tests pass. Commit `Add [author].id, the name authorship is
  recorded under`.

### Task 2: One's own journal file, and reading all of them

**Files:** create `_history.py`; modify `_store.py`, `_record.py`,
`_read.py`, `_origin.py`; tests `tests/core/draft/authorship/test_history.py`
(new), `test_store.py`, `test_record.py`, `helpers.py`.

**Produces:**

```python
# _history.py
class Broken(ValueError): ...            # .missing: str | None, the absent id
def ordered(entries: list[Entry]) -> list[Entry]
def heads(entries: list[Entry]) -> list[str]     # sorted by (at, id)
# _store.py
def me() -> dict[str, str]               # {"person": config.AUTHOR_ID}, read at call time
def journal_path(draft: Path) -> Path    # journal/<AUTHOR_ID>.jsonl
def journal_files(draft: Path) -> list[Path]     # sorted
```

`PERSON = "person"` stays, and now means only "never recorded who".

- [ ] **Step 1: Failing tests for `_history`**, on bare dicts:
  - `test_order_comes_from_prev_not_from_time`: `b` follows `a` but is dated
    earlier; `ordered([b, a]) == [a, b]`.
  - `test_ties_are_the_same_in_any_input_order`: two children of `a`, every
    permutation gives one order, by `(at, id)`.
  - `test_a_repeated_id_is_read_once`.
  - `test_several_roots_are_allowed`; `heads` gives both.
  - `test_a_missing_entry_is_named`: `Broken` with `.missing == "gone"`.
  - `test_a_cycle_is_broken`: `Broken` with `.missing is None`.
- [ ] **Step 2:** Run them; they fail on import. Implement with a heap keyed
  `(at, id)` over entries whose `prev` are all placed.
- [ ] **Step 3: Failing tests for the store and recorder:**
  - `test_a_person_writes_under_their_own_name`: with `AUTHOR_ID` `ana`, a
    Save writes `journal/ana.jsonl`, `by == {"person": "ana"}`.
  - `test_a_run_says_who_it_ran_for`: `by["for"] == "ana"`, in `ana.jsonl`.
  - `test_a_name_changed_midway_is_one_line_of_work`: steps as `person`, then
    `ana`; two files; `ana`'s first entry's `prev` is `person`'s last id;
    `labelled` counts each name's words; no `merge`.
  - `test_text_never_recorded_is_nobodys_by_name`: with `ana` set, snapshots
    and found text with no journal are `person` and `inferred`; a webapp Save
    in the same recording is `ana`'s. `labelled` before recording agrees.
  - `test_worked_out_entries_have_the_same_id_everywhere`: record copies of
    one old draft as `ana` and as `ben`; the inferred ids are equal.
  - `test_that_id_does_not_depend_on_the_operations`: patch `operations` to
    delete and reinsert everything; ids unchanged.
  - `test_a_waiting_save_keeps_its_person`: `saved` as `ana`, `drain` as
    `ben`; credited to `ana`. A file with no `person` key goes to `ben`.
  - `test_crlf_journal_reads`.
  - `test_a_missing_co_authors_entry_says_so`: the refusal holds the id and
    `a co-author's journal file that was not shared`.
  - Replace `test_another_persons_journal_is_refused` with a read of two
    files on one line of work.
- [ ] **Step 4:** Implement.
  - An inferred entry's id: the first 12 hex digits of the SHA-256 of
    `json.dumps([prev, from, to, by], sort_keys=True)`. Others stay random.
  - `_BY_PERSON` becomes `me()` at each use. `_Recorder.step` uses `PERSON`
    when `inferred`; `_read` and `_origin` use `PERSON` only when the draft
    has no entries.
  - `saved` adds `"person"` to its file; both steps of `_take` use it.
  - `locked` checks every journal file and one's own for a carry in flight.
  - Two heads are still refused as damaged; Task 3 lifts that.
- [ ] **Step 5:** `pytest tests/core/draft tests/webapp -q` passes. Commit
  `Record authorship under the configured name and read every journal file`.

### Task 3: The merge

**Files:** create `_merge.py`; modify `_labels.py`, `_store.py`; tests
`tests/core/draft/authorship/test_merge.py` (new), `helpers.py`.

**Consumes:** `ordered`, `heads`, `me` from Task 2; `_diff.pairs`,
`_diff.operations`.

**Produces:**

```python
# _labels.py
MERGE = "merge"
@dataclass(frozen=True)
class Branch:
    entry: str
    authors: list[str]
    marks: list[bool]            # whether each author was worked out
    units: list[Unit]
    fingerprint: str
def branches(entries: list[Entry], ids: list[str]) -> list[Branch]
# _merge.py
def merge_ops(found: list[Branch], new: list[Unit]) -> list[Op]
# _store.py
State.branches: list[Branch]     # empty unless the journal has several heads
def settled(state: State, by: dict[str, Any]) -> State
```

With several heads, `state.units`, `fingerprint` and `labels.authors` are the
first branch's, and `labels.written`, `removed` and `agents` cover all entries.

- [ ] **Step 1: Failing test, the worked example.** Write the design's `e1`
  to `e3` as literal lines with fixed `id` and `at`: `e1` (`r7`, `for` `ana`)
  and `e2` in `ana.jsonl`, `e3` in `ben.jsonl`. Put the merged text on disk
  and call `person_step` as `ana`:

```python
assert entry["kind"] == "merge" and entry["prev"] == ["e2", "e3"]
assert entry["by"] == {"person": "ana"} and entry["removed"] == {}
assert entry["ops"] == [
    ["k", 3], ["c", "live", [["ben", 1]]], ["k", 2], ["i", "directly"],
    ["k", 2], ["c", "physical", [["ben", 1]]], ["k", 1],
]
assert by_author(labelled(draft, [])) == {"r7": 7, "ana": 2, "ben": 2}
assert labels.written == {"r7": 8, "ana": 2, "ben": 2}
```

- [ ] **Step 2: Failing tests for the rest:**
  - `test_a_report_before_the_merge_agrees_and_writes_nothing`: same counts,
    and `tree(dossier)` unchanged.
  - `test_the_same_word_typed_twice_goes_to_the_longer_run`: base "The twin
    receives sensor data."; `ana` "The twin streams sensor data."; `ben` and
    the merge "The twin streams live sensor data."; "streams" is `ben`'s.
  - `test_a_tie_goes_to_the_first_head`.
  - `test_old_history_worked_out_twice_counts_once`: two copies of an old
    draft, each edited and joined; `written` for `person` is not doubled.
  - `test_both_record_the_same_merge`: two `merge` entries, same `to`. A
    recording writes nothing. After a further edit exactly two entries are
    added: a `merge` with `ops == [["k", n]]`, then an `edit` with one `prev`.
  - `test_three_heads`: one `merge` with three `prev`.
  - `test_a_merge_at_the_end_of_a_run_is_the_runs`: new words are the run's.
  - `test_equations_code_figures_and_moved_prose_keep_their_authors`.
  - `test_a_tex_draft_merges`.
  - `test_a_worked_out_author_stays_marked`: the run ends in `true`.
  - `test_conflict_markers_then_their_removal`: record with
    `<<<<<<< HEAD` markers present, then resolved; labels as in Step 1.
  - `test_union_merged_lines_in_one_file`: both branches in `ana.jsonl`.
  - `test_the_sidecar_is_rebuilt_after_a_merge`: delete `labels.json`; the
    replay gives the same labels as before.
- [ ] **Step 3:** Run them; they fail. Implement replay along `prev`: each
  entry starts from its first `prev`'s authors, units and marks, keeping only
  those a later entry, a `labels_of` or a head needs. `written` adds each
  entry once; for `merge`, only `i` and `u` count. `inferred` follows the
  same walk.
- [ ] **Step 4:** Implement `merge_ops`. For each new unit collect
  `(branch, old index, run length)` from `pairs(branch.units, new)`, where the
  run is the stretch of consecutive new units paired to consecutive old ones.
  One label: use it. Several: the longest run, then the earliest branch. Then
  take `operations(found[0].units, new)` and, where the chosen label is not
  the first branch's own, turn the unit's `k` into `d` plus `c`/`cu`, its `m`
  or `i`/`u` into `c`/`cu`. Join neighbouring runs of equal author and mark.
- [ ] **Step 5:** Implement in `_store`: `State.branches`; the sidecar is
  used only with one head; `settled` adds the all-keep merge when every branch
  has the same fingerprint, and otherwise returns the state as it is. `step`:

```text
branches, all at `text`        -> no entry
branches, all at another text  -> settled(state), then an ordinary step
branches that differ           -> one merge entry
no branches                    -> as today
```

- [ ] **Step 6:** `pytest tests/core/draft/authorship -q` passes. Commit
  `Join two people's work in one merge entry that keeps every author`.

### Task 4: Rollback, carry and Undo on a journal with several ends

**Files:** `_carry.py`; tests `tests/core/draft/carry/test_carry_labels.py`,
`tests/core/draft/test_dossier_versions.py`.

**Consumes:** `settled`, `State.branches`.

- [ ] **Step 1: Failing tests:**
  - `test_rollback_on_two_heads`: the entries added are `merge`, `restore`;
    the restored words have their old authors, none newly `ana`'s.
  - `test_carry_into_two_heads_that_agree`: `merge`, then the carried `edit`
    with one `prev`, both placed by the carry's own journal; Undo restores.
  - `test_carry_out_of_two_heads_keeps_both_names`: the target's runs name
    `ana` and `ben`, and the source's files are unchanged.
- [ ] **Step 2:** Implement: `_into` and `_out_of` begin with
  `settled(state, me())`; `_placing` passes every entry added since the
  recorder's commit to `_files`, not only the last.
- [ ] **Step 3:** `pytest tests/core/draft -q` passes. Commit
  `Settle a journal's ends before a carry or a rollback`.

### Task 5: Sharing the folder

**Files:** create `_shared.py`; modify `_store.py`, `_record.py`,
`dossier/_archive.py`, the CLI's restore text, the write census; tests
`tests/core/draft/authorship/test_shared.py` (new),
`tests/core/draft/test_dossier.py`.

**Produces:**

```python
# _shared.py
def write_git_files(folder: Path) -> None          # only those missing
def join_lines(path: Path, incoming: bytes) -> int # lines added
# DossierRestorePayload gains
joined: list[str]    # journals added to, not overwritten
```

- [ ] **Step 1: Failing tests:**
  - `test_git_files`: exact contents `journal/*.jsonl merge=union\n` and
    `labels.json\nhead.*\nopen.json\n.lock\n`; an edited one is left alone; a
    journal from an earlier release gets them at its next recording.
  - `test_a_real_git_merge_conflicts_only_in_the_draft`: `git init`, clone,
    record as `ana` and `ben` on the same sentence, `git merge`; unmerged
    paths are the draft alone, and after resolving, `labelled` names both.
    Skip when `git` is absent; set `user.name` and `user.email` locally.
  - `test_export_records_first`: unrecorded text has an entry in the bundle.
    A draft with no journal gets none. `open.json` and `.lock` are left out.
  - `test_restore_joins_journals`: local lines the archive lacks survive,
    archive-only lines arrive, the file is in `joined` and not `overwrite`;
    without `--force` nothing changes; a torn last line does not swallow the
    first added one.
- [ ] **Step 2:** Implement. `join_lines` compares ids, skips lines that are
  not JSON, and holds the folder's `.lock`. Export calls
  `authorship.at_snapshot(draft, where, ends_run=False)`, with `where` found
  as `_versions.take` finds it, for each named draft that has a journal.
  Imports of `authorship` stay inside the functions, as in `_rollback.py`.
- [ ] **Step 3:** Regenerate schemas; `pytest tests -q -k "dossier or archive
  or census or schema or parity"` passes. Commit `Share the authorship folder
  through git and archives without losing entries`.

### Task 6: The report

**Files:** `core/review/_authorship_render.py`; tests
`tests/core/review/test_authorship.py`; generated schemas.

**Produces:** `TintRange.author: str` (a person's id, or `agents`); `skill`
is `""` on a person's range; `rows` in the design's order.

- [ ] **Step 1: Failing tests:**
  - `test_one_row_for_each_person_and_one_for_agents`: `ana`, `ben` and two
    runs; authors are `["ana", "ben", "agents"]` as `ana`, and
    `["ben", "ana", "agents"]` as `ben`.
  - `test_words_from_before_the_name_have_their_own_row`:
    `["ana", "person", "agents"]`.
  - `test_the_configured_person_has_a_row_at_zero`; anyone else at zero none.
  - `test_with_no_name_the_markdown_is_unchanged`: compare with text
    captured from `main` and stored in the test.
  - `test_every_author_has_ranges`: each range's `author` and `skill`.
  - `test_a_long_name_keeps_the_table_aligned`: 32 characters.
- [ ] **Step 2:** Implement. An author is an agent when it is in
  `labels.agents`. With a name set, `COUNTED` and `RUN_OPEN` say "the person
  at this machine's" for "the person's". The author column is as wide as the
  longest name, at least 8.
- [ ] **Step 3:** Regenerate schemas; `pytest tests/core/review
  tests/feature-parity tests/webapp -q` passes. Commit `Report each co-author
  in a row of their own`.

### Task 7: The Read view

**Files:** `frontend/src/document/tint.ts`, `document/MarkdownRead.vue`,
`workspace/DraftToolbar.vue`, `workspace/DraftDocument.vue`,
`workspace/AuthorToggles.vue` (new), `styles/tokens.css`, `styles/base.css`;
tests `frontend/tests/authorship-tint.test.ts`,
`frontend/tests/author-toggles.test.ts` (new),
`frontend/tests/author-colours.test.ts` (new).

**Produces:**

```ts
interface Tinted { line: number; kind: Kind; text: string; title: string; author: string; hue: number } // 0: agents
interface TintState { on: boolean; ranges: Tinted[]; problem: string; authors: string[]; shown: string[] }
function namesPeople(state: TintState): boolean   // an author other than "person" and "agents"
function toggleAuthor(draft: string, author: string): void
function applyTint(root: HTMLElement, ranges: readonly Tinted[], shown: readonly string[]): void
```

- [ ] **Step 1: Failing tests:**
  - `a hidden author's words are walked past, not marked`: "the twin and the
    twin" with the first "the twin" `ana`'s and hidden, the second the
    agent's; only the second is marked.
  - `titles`: `Untouched since survey-writer wrote it` (as today), `Written by
    ana`, `Created by ana`, and `Written by someone with no name set` for
    `person`.
  - `with only person and agents, the button and the DOM are today's`.
  - `after loading a report with a named person, the button reads Authors and
    a toggle for each row shows, agents alone pressed`.
  - `each toggle marks and clears its own author`; `the button closes all`.
  - `toggles are buttons with aria-pressed and a visible name`.
  - `colours`: read `tokens.css`; each `--author-1` to `--author-6`, light and
    dark, has contrast of at least 4.5 with `--foreground`.
- [ ] **Step 2:** Implement. People's hues go 1 to 6 in row order, then
  repeat. A mark keeps the class `agent-tint` and gains `data-hue` for people
  only. `AuthorToggles.vue` loads through `defineAsyncComponent`. Start from
  `light-dark(oklch(0.9 0.07 H), oklch(0.4 0.07 H))` with H of 230, 150, 20,
  300, 190 and 340, and adjust until the contrast test passes.
- [ ] **Step 3:** `npm --prefix frontend run lint`, `typecheck`, `test`,
  `build`, `size` pass. Commit `Highlight each author's text in the Read view`.

The button reads **Agent text** until the report has loaded once, because
only the report knows whether anyone is named, and loading it with every
draft would make opening an old one slow. This narrows the design's wording.

### Task 8: Docs, screenshots, version

- [ ] **Step 1:** `docs/AUTHORSHIP.md`: status line; `[author].id`; stable
  ids; the merge section with the worked example and its limits; remove "the
  merge rule" from the open questions. Point named sections elsewhere at it.
- [ ] **Step 2:** User docs: `docs/CLI.md` (`review authorship`, `dossier
  export`, `dossier restore`), `docs/REVIEW.md`, `docs/DOSSIER.md`,
  `docs/web/REVIEW.md`, `docs/FEATURES.md`. In `docs/DOSSIER.md`, "Sharing a
  draft with a co-author": set ids first, take a snapshot before sharing, share
  the dossier with the draft, use the same version, and for a repository that
  already tracks them: `git rm --cached -r --ignore-unmatch
  ':(glob)**/authorship/labels.json' ':(glob)**/authorship/head.*'
  ':(glob)**/authorship/open.json' ':(glob)**/authorship/.lock'`. Test that
  command in a throwaway repository before writing it down.
- [ ] **Step 3:** Extend `frontend/e2e/docs-authorship-screenshots.test.ts`
  with a named co-author and add `authorship-authors-desktop`; add one e2e
  that turns `ana` on and off in both browsers.
- [ ] **Step 4:** Bump to the MINOR version, `uv lock`.
- [ ] **Step 5:** `scripts/check_local.sh` passes. Commit, push, open the PR
  with `Closes #1537`.
