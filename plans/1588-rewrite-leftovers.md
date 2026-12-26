# Rewrite leftovers, one-row bar, closing cards: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

Status: **built** in
[PR #1714](https://github.com/prasadtalasila/chitragupta/pull/1714),
9.52.1.

**Goal:** Settle the 28 points of #1588, keep the selection bar on one row, and
let a card go when its sentence is edited or the author hides it for now.

**Architecture:** The core changes are small and separate. In the page, the
editor's tracking learns to compare words, so Undo works and credit no longer
rests on matching text; the card panel gets two generic notions, a *settled* row
and a *hidden* row, that each card type fills in. The bar draws one list of
tools through the draft toolbar's own `useOneRow` and `MoreMenu`.

**Tech stack:** Python stdlib, FastAPI, Vue 3, TypeScript, CodeMirror, vitest,
puppeteer.

**Spec:** [1588-rewrite-leftovers-design.md](1588-rewrite-leftovers-design.md).

## Global constraints

- Branch `1588-rewrite-leftovers`, one PR, version 9.52.1 or the next free
  PATCH. No tag, no release.
- Line and branch coverage 100 %, Python and TypeScript. 25 statements a
  function, 250 code lines a file. `webapp/agent/session.py` is at 243 and
  `webapp/agent/_rewrite.py` at 237: new code goes in the files named here.
- `core/draft/` never imports `core/review/`. The page never works out a
  sentence: the core sends its span.
- First-load JS at most 170,000 bytes gzipped (`npm run size`).
- Comments only for critical constraints, none in tests. No issue number in
  `docs/`, a skill or a README. The six WRITE-A guides and TUTORIAL are not
  touched.
- Citekeys in tests are the sample corpus's own.
- Labels, exactly: "Add citation", "Edit actions…", "Hide for now", "edited ·
  checked when you save", "re-checking…", "accepted, save to keep", "fixed, save
  to re-check", "The bar just changed. Press again.", "The last answer is still
  being checked."
- No AI co-author in a commit or in the PR.
- Python tests: `/workspace/.venv-full/bin/python -m pytest <path> -q`. Page
  tests, from `frontend/`: `npm ci` once, then `npx vitest run tests/<file>`.

## Review focus

1. A project already has an action of its own called "Add citation": it keeps
   working and the built-in one keeps its own instruction (Task 3).
2. The author edits a sentence, undoes it, and edits another: only the second
   card is folded (Task 7).
3. The author hides a card and the check after a Save fails or is slow: the row
   stays hidden, and the count stays right (Task 9).
4. The Agent pane opens while ⋯ is open or a button in the row has the focus:
   the focus goes to ⋯, never to the page (Task 10).
5. The same sentence is in the draft twice and one copy's card is hidden: the
   other still shows (Task 9).

## Files

| File | Job |
| --- | --- |
| `core/review/_rewrite_reply.py` | closing marks |
| `core/draft/dossier/_revision_log.py`, `draft_diff/_revlog.py` | the log's entry, its titles |
| `core/draft/actions.py` | names, the file's rules, the new label |
| `webapp/agent/_turn_marks.py`, `_session_kit.py` | a failed send; "still being checked" |
| `core/draft/style_occurrences.py` | the sentence's span |
| `frontend/src/editor/tracked.ts` | words compared; which replacement is in the text |
| `frontend/src/cards/settled.ts` (new) | the muted line of a folded row |
| `frontend/src/cards/hidden.ts` (new) | rows hidden for now, by draft |
| `frontend/src/carry/BarRow.vue` (new) | the bar's one row and ⋯ |

---

### Task 1: Closing marks

**Files:** Modify `chitragupta/core/review/_rewrite_reply.py`,
`_rewrite_evidence.py`. Test `tests/core/review/test_rewrite.py`,
`test_rewrite_evidence.py`, `test_rewrite_place.py`.

**Interfaces:** Produces nothing new. `unclosed(held, reply)` keeps its
signature.

- [ ] **Step 1: Write the failing tests**,
  `(selected words, text after, reply, shown)`:

```python
@pytest.mark.parametrize(
    "words, trail, reply, shown",
    [
        ("stale", ".", 'it is "stale."', 'it is "stale"'),
        ("stale", ".", "*stale.*", "*stale*"),
        ("stale", ", but", "“stale,”", "“stale”"),
        ("stale", ".", '"stale?"', '"stale?"'),
        ("stale", " today.", '"stale."', '"stale."'),
        ("see it", " 3 shows it.", "see Fig.", "see Fig."),
        ("x", " Smith said so.", "as Dr.", "as Dr."),
        ("x", " ten hours.", "approx.", "approx."),
        ("x", " and more.", "it says no.", "it says no"),
        ("It drifts.", " [@sample_dt_sync_2023]", "Does it drift?", "Does it drift?"),
        ("It drifts", " [@sample_dt_sync_2023].", "Does it drift?", "Does it drift"),
    ],
)
def test_a_closing_mark_fits_what_follows(words, trail, reply, shown):
    held = Selected(words, "", "", trail, "", 1, 1, None)
    assert unclosed(held, reply) == shown


def test_the_cited_papers_are_in_the_order_they_stand():
    assert _cites("[@sample_dt_sync_2023b; @sample_dt_sync_2023]") == [
        "sample_dt_sync_2023b",
        "sample_dt_sync_2023",
    ]
```

  The suffixed key is only a string the function parses. Build it as
  `SYNC + "b"` if the citekey scan refuses it.

- [ ] **Step 2:** Make
  `test_a_selection_of_only_a_citation_or_a_marker_does_not_crash` say what
  happens: parametrize it with the expected `quote`, or the expected refusal for
  the two markers, and drop the `try`.
- [ ] **Step 3:** Run both files. Expected: the new rows fail, except those for
  `"stale?"`, `"stale."` before a word, `no.` and the last.
- [ ] **Step 4: Implement.** A mark inside closing quotes or emphasis
  (``["”’'*_)\]]+`` at the end) is dropped only when it is `.` or `,` and
  `trail` starts with one of `.,;:!?`. The abbreviations are matched whole and
  gain the design's list. When `held.words` ends with `.`, `!` or `?` by
  `_closes`, any of those three at the reply's end is kept. `_cites` sorts by
  the position of each key matched whole.
- [ ] **Step 5:** Run `tests/core/review -q`. Expected: all pass.
- [ ] **Step 6:** Commit "Fit a rewrite's closing mark to what follows it".

### Task 2: The revision log

**Files:** Modify `chitragupta/core/draft/dossier/_revision_log.py`,
`chitragupta/core/draft/draft_diff/_revlog.py`, `docs/DOSSIER.md` (the paragraph
at "The `Sections:` line names a section by its number alone"). Test
`tests/core/draft/test_revision_log.py`, `test_draft_diff_revlog.py`.

**Interfaces:** `LogEntry.sections: list[str]` becomes `LogEntry.sections: str`,
the raw text of its `Sections:` lines joined with `", "`. New
`section_names(raw: str, titles: Sequence[str]) -> list[str]` in `_revlog.py`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_title_with_a_comma_is_found_whole():
    titles = ["Trust", "Trust, drift and scale", "Other"]
    assert section_names("Trust, drift and scale, Other", titles) == [
        "Trust, drift and scale",
        "Other",
    ]
    assert section_names("2.1, Unknown", titles) == ["2.1", "Unknown"]


def test_a_title_is_not_found_inside_a_longer_name():
    assert section_names("Trustees", ["Trust"]) == ["Trustees"]
```

  In `test_revision_log.py`: a comma title with no number is written whole
  (replacing `test_a_title_with_a_comma_and_no_number_names_no_section`); one
  with a number is written whole too; and
  `test_an_entry_written_meanwhile_is_kept_and_ours_follows`, which has
  `write_unchanged` see a file changed once by another writer and expects both
  entries; and `test_a_log_that_keeps_moving_is_refused_after_the_second_try`,
  which expects `Refusal`.

- [ ] **Step 2:** Run both files. Expected: FAIL.
- [ ] **Step 3: Implement.** `section_names` takes whole titles first, longest
  first, each bounded by the ends or a comma, case ignored, and splits the rest
  on commas, keeping the order in `raw`. `attach` calls it with the report's
  titles. `_named` goes; `_entry` writes `_plain(title)`. `log_accepted` reads
  and writes in one inner function, called again once on the refusal
  `write_unchanged` raises for a changed file.
- [ ] **Step 4:** Run `tests/core/draft -q -n auto`. Expected: pass.
- [ ] **Step 5:** Rewrite the DOSSIER.md paragraph: a title is written whole,
  and `draft diff` finds it with its commas. Run
  `markdownlint-cli2 docs/DOSSIER.md`.
- [ ] **Step 6:** Commit "Name a section whole in revisions.md and keep both
  writers' entries".

### Task 3: Actions, and "Add citation"

**Files:** Modify `chitragupta/core/draft/actions.py`,
`chitragupta/webapp/_routes/actions.py`, `chitragupta/webapp/agent/events.py`
(the comment that names Ground it), `docs/CLI.md`, `docs/REVIEW.md`,
`docs/SECURITY.md`, `docs/INSPIRATION.md`, `docs/FEATURE-ROADMAP.md`,
`docs/web/DRAFT-ITERATION.md`, and `section-feedback`'s `SKILL.md` in
`.claude/skills/`, `.agents/skills/` and `.opencode/skills/` (the last named
`section-feedback-opencode`). Test `tests/core/draft/test_actions.py`,
`tests/webapp/test_actions_routes.py`, `frontend/tests/rewrite-*.ts`,
`cards-rewrite.test.ts`.

**Interfaces:** `BUILT_IN["ground"]` is
`("Add citation", <today's instruction>)`. The id `ground` does not change.
Route types: `ActionName`, `ActionInstruction`.

- [ ] **Step 1: Write the failing tests**

```python
def test_the_old_name_still_means_the_same_action():
    assert action_of("Ground it")["id"] == action_of("Add citation")["id"] == "ground"


def test_an_action_of_ones_own_with_the_new_name_stays_ones_own():
    written(actions=[{"name": "Add citation", "instruction": "Mine."}])
    rows = {row["label"]: row for row in build_actions_list()["actions"]}
    assert rows["Add citation"]["changed"] is False
    assert rows["Add citation (mine)"]["instruction"] == "Mine."
    assert action_of("Add citation (mine)")["built_in"] is False


@pytest.mark.parametrize("name", ["a​b", "a\x07", "a‮b"])
def test_a_name_with_a_character_nobody_sees_is_refused(name):
    with pytest.raises(UsageRefused, match="invisible"):
        build_actions_save(name, instruction="Say it.")


@pytest.mark.parametrize("said, fits", [("a\nb\tc", True), ("a‌b", True), ("a\x00b", False)])
def test_an_instruction_may_hold_lines_tabs_and_joiners(said, fits): ...


@pytest.mark.parametrize("held", [{"v": True, "actions": []}, TWO_OF_ONE_NAME])
def test_a_file_edited_into_nonsense_is_damaged(held): ...


def test_a_length_refusal_says_how_long_it_was():
    with pytest.raises(UsageRefused, match="it has 501"):
        build_actions_save("a", instruction="x" * 501)
```

  `written` is a small helper that writes `config.ACTIONS_PATH`;
  `TWO_OF_ONE_NAME` holds `A` and `a`.

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Invisible is Unicode category `Cc` or `Cf`; an
  instruction may hold `\n`, `\t`, U+200C and U+200D. `_read` renames a stored
  `Add citation` to `Add citation (mine)`: the file names a changed built-in
  action by its id alone. `type(held["v"]) is int`.
- [ ] **Step 4:** Replace "Ground it" in the docs and skills listed, by
  `grep -rn "Ground it"` until only the alias, its test and old plans are left.
  CLI.md says the old name still works.
- [ ] **Step 5:** Run the Python files, the page files, and
  `tests/feature-parity -q`. Expected: pass.
- [ ] **Step 6:** Commit "Call Ground it Add citation, and tighten what an
  action may hold".

### Task 4: A turn that never began, and a reply being checked

**Files:** Modify `chitragupta/webapp/agent/_turn_marks.py`, `session.py`,
`_session_kit.py`, `_rewrite.py`, `routes.py`. Test
`tests/webapp/agent/test_session.py`, `test_rewrite.py`, `test_agent_routes.py`.

**Interfaces:** `class Checking(Busy)` in `_session_kit.py`, mapped in
`routes.py` to 409 "The last answer is still being checked." above `Busy`.
`TurnMarks._unsent(self, exc: Exception) -> None`.

- [ ] **Step 1: Write the failing tests**
  - `test_a_send_that_fails_ends_the_turn`: `adapter.send` raises
    `OSError("gone")`; `prompt` raises it, `session.running` is False, the
    stream holds an `error` event and a `turn_end` with `stop == "error"`, and
    the next prompt is sent.
  - The same for a summary (its event ends `failed`) and a rewrite (its thread
    is `failed`, with `ERRORED`), parametrized.
  - `test_a_cancelled_send_keeps_the_turn`: `asyncio.CancelledError` leaves
    `running` True, since the agent may have the prompt.
  - `test_a_refinement_during_the_check_says_so`: `checked_reply` waits on an
    event; `refine` raises `Checking`; a refinement during the turn itself
    raises `Busy` and not `Checking`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `prompt` wraps its last `send` in
  `except Exception as exc: self._unsent(exc); raise`. `_unsent` passes a
  non-fatal `error` and a `turn_end` of stop `error` through `self._event`, so
  every relay ends as it does for a real one. `_ask_for` raises `Checking` when
  the thread is `writing` and `self._rewriting` is not its round.
- [ ] **Step 4:** Run `tests/webapp/agent -q -n auto`. Expected: pass.
- [ ] **Step 5:** Commit "End a turn whose prompt could not be sent".

### Task 5: What the harnesses really do

**Files:** Scratchpad scripts, then `docs/SECURITY.md` ("An agent writing a
rewrite has no tools"). Only if the echo works: `webapp/agent/claude.py`
(`FLAGS`), `_claude_messages.py`, `adapter.py`, `_rewrite.py`,
`tests/webapp/agent/fake_claude.py`, `test_claude_messages.py`,
`test_rewrite.py`.

**Interfaces:** if built, `class Echoed` in `adapter.py`, an `Item` with no
fields, and `Adapter.echoes: bool` (True for Claude alone).

- [ ] **Step 1:** Run `claude -p` with today's `FLAGS` plus
  `--replay-user-messages` and Haiku. Send a prompt that takes a few seconds,
  and a second one while it runs. Record where each echo comes among the `init`,
  `result` and text lines.
- [ ] **Step 2: Decide.** The echo is usable only if the second one comes after
  the first turn's `result` and before the second turn's text. Write the answer
  and the version, 2.1.323, in the PR's test plan.
- [ ] **Step 3, if usable: write the failing test**
  `test_a_stray_turns_words_are_not_the_answer`: after a rewrite is asked, the
  adapter says `text(SECRET), end()`, then `Echoed(), text(REPLY), end()`; the
  card gets `REPLY`, and nothing seen holds `SECRET`. Then implement: with
  `adapter.echoes`, text and a turn's end count for the round only after
  `Echoed`. Tools stay off throughout, as today.
- [ ] **Step 3, if not:** SECURITY.md says that a turn Claude Code begins by
  itself just before a rewrite can be shown as its answer, with its tools off.
- [ ] **Step 4:** Read Codex's source at the tag of 0.173.0: whether
  `write_stdin` to an approved shell always asks, and whether a subagent refused
  during one turn can spawn in the next. Then try both on Codex with a local
  model, if one can be started within an hour.
- [ ] **Step 5:** Replace "Not measured" in SECURITY.md with what was found and
  how, or leave it. Never write "verified" for something only read.
- [ ] **Step 6:** Run `tests/webapp/agent -q -n auto` and commit.

### Task 6: The core says where a style finding's sentence is

**Files:** Modify `chitragupta/core/draft/style_occurrences.py`, `docs/CLI.md`
(the occurrence's fields), `assets/schemas/` by `python -m scripts.gen_schemas`.
Test `tests/core/draft/test_style_occurrences.py`.

**Interfaces:** `class SentenceSpan(TypedDict)`: `from_line`, `from_col`,
`to_line`, `to_col`, lines from 1 and columns from 0 in characters, as the
review layer's `ClaimSpan`. `Occurrence` gains
`sentence: NotRequired[SentenceSpan]`, absent for a line outside the text.

- [ ] **Step 1: Write the failing tests:** a sentence wrapped over two lines
  with an emoji before the match; a finding with no column, whose span is its
  line; a finding at line 0, with none. Each slices the text by the span and
  compares its collapsed words with `sentence_at(...)`.
- [ ] **Step 2:** Run. Expected: FAIL with `KeyError: 'sentence'`.
- [ ] **Step 3: Implement** by splitting `sentence_in` into one function that
  finds the bounds and one that reads them. Occurrence ids must not change: the
  existing id tests stay as they are.
- [ ] **Step 4:** Run `tests/core/draft -q -n auto` and
  `tests/test_schemas_current.py`. Regenerate any sample artefact that holds the
  JSON, by its own command.
- [ ] **Step 5:** Commit "Say where a style finding's sentence is".

### Task 7: The editor compares words, and credit follows the edit itself

**Files:** Modify `frontend/src/editor/tracked.ts`, `codemirror.ts`,
`cards/follow.ts`, `cards/style/context.ts`, `editor/findings.ts`,
`cards/styleType.ts`. Test `frontend/tests/editor-tracked.test.ts`,
`tracked-owners.test.ts`, `cards-rewrite-undo.test.ts`, `cards-style.test.ts`.

**Interfaces:**

- `unsaved(owner, id)` is true while the claim's words, with anything inserted
  at its ends, differ from the base's; still always true with an unknown base or
  no span. `saved(owner, id)`: as today, set from `unsaved` at a Save.
- `track(owner, rows)`: a row may carry `taken?: boolean`.
- `holds(owner: string, id: string): boolean`: the last `replaceClaim` of this
  claim is in force, through Undo and Redo; `taken` is its value when tracked.
- `StyleFinding.sentence?: ClaimSpan`, and Style tracks its findings under
  `"Style"`.

- [ ] **Step 1: Write the failing tests**
  - An edit and its Undo: `unsaved` true, then false. An edit, a Save, then
    Undo: true.
  - Words added just after the sentence, and the sentence replaced whole: true.
  - Two sentences, the first edited and undone, the second edited:
    `[false, true]`.
  - `holds`: false, true after `replaceClaim`, false after Undo, true after
    Redo, and still true once the words are edited by hand.
  - Rewrite cards: two threads with the very same reply; accept the first, undo,
    accept the second; the Save names the second alone.
  - An accepted reply that begins with the whole old sentence; the editor is
    unmounted with its buffer kept and mounted again; the Save names it.
  - Style: a fix, then Undo: the underline is back and the card offers the fix
    again.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `Tracked` gains the base's words and a second range
  mapped outwards (`mapPos(from, -1)`, `mapPos(to, 1)`); `setBase` takes the
  words anew. `setRange` carries `on: boolean`, which `rangeHistory` inverts. In
  `follow.ts`, `undone()` sets `one.accepted = holds(...)` for each one with
  `taken`, and `place()` tracks with `taken: accepted`. `quietSpan` joins the
  inverted effects. In Style, "fixed" means fixed and still edited.
- [ ] **Step 4:** Rename the test "still names a comment and a thread edited by
  hand…" and make it cover both, as its name says.
- [ ] **Step 5:** Run all of `npx vitest run`. Expected: pass.
- [ ] **Step 6:** Commit "Tell an undone edit from an edit, and credit the card
  whose words are in the text".

### Task 8: Fold on edit

**Files:** Create `frontend/src/cards/settled.ts`. Modify `cards/types.ts`,
`rows.ts`, `open.ts`, `CardPanel.vue`, and the seven `*Type.ts` files but
Coverage's. Test: create `frontend/tests/cards-settled.test.ts`; modify the
types' own tests.

**Interfaces:**

- Consumes `unsaved`, `saved` and Style's tracking from Task 7.
- `settledBy(unsaved: boolean, saved: boolean): string | null` in `settled.ts`:
  `EDITED`, else `RECHECKING`, else null; both constants exported with the
  global constraints' words.
- `CardRow.settled?: string | null`, the muted line.
  `CardFilter.settled?: true`: this filter counts settled rows; only Source's
  "Edited" sets it.

- [ ] **Step 1: Write the failing tests**, for each of the seven types:
  - editing the sentence leaves one line with the type's name and "edited ·
    checked when you save", no buttons, and one card fewer in `Cards · N`, the
    capsule and the strip;
  - Undo brings the card back as it was, and the count;
  - pressing the line opens today's detail, with Discard for Feedback and Reject
    for Rewrite;
  - after a Save, "re-checking…" until the check answers;
  - a row opened by hand before the edit folds too.

  And: an accepted rewrite reads "accepted, save to keep"; a style fix "fixed,
  save to re-check"; a finding about the whole draft never folds; Source's
  Edited filter still counts.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** The panel draws a settled row itself: the type's
  name, the line, and `line N`, in `text-muted-foreground`, inside the same
  `data-row-toggle` button with `aria-expanded`. A settled row is closed unless
  pressed since it settled. Remove `opacity-60` from the Feedback, Style and
  Skeleton rows.
- [ ] **Step 4:** Run `npx vitest run` and `npx vue-tsc --noEmit`. Expected:
  pass.
- [ ] **Step 5:** Commit "Fold a card once its sentence is edited".

### Task 9: Hide for now

**Files:** Create `frontend/src/cards/hidden.ts`. Modify `cards/types.ts`,
`rows.ts`, `CardPanel.vue`, `ReadCards.vue`, `editor/DraftEditor.vue`,
`styleType.ts`, `verbatimType.ts`, `sourcesType.ts`, `uncitedType.ts`,
`coverageType.ts`. Test: create `frontend/tests/cards-hidden.test.ts`.

**Interfaces:**

- `CardRow.hide?: string`: the id that offers ×, set on open rows alone. Style
  `finding.id`, Verbatim, Source and Uncited `card.id` (Source's `key` holds
  more than the words), Coverage the row's own id.
- `useHiddenRows(draft: () => string)` in `hidden.ts`, over one module-level
  reactive map kept by draft. It returns `has(key)`, `hide(key)`, `showAll()` and
  `keyOf(type: string, id: string, nth: number): string`.
- `CardPanel` gains the prop `draft: string`.

- [ ] **Step 1: Write the failing tests**
  - × on each of the five types takes the row out of the list, the counts and
    the dots, and the head says "1 hidden · Show"; no request is sent and
    nothing is stored in `localStorage` or `sessionStorage`.
  - No × on an accepted, dismissed, rejected or settled row, nor on Skeleton,
    Feedback and Rewrite.
  - Show brings every one back and puts the focus on the first.
  - Hidden in Edit is hidden in Read, and after the editor is closed and opened.
  - The last row hidden: the panel stays, and the focus is on Show. Else it is
    on the next row's toggle.
  - Lines added above: still hidden. The sentence edited and saved, and the core
    answers with a new id: shown.
  - Two rows with one id: hiding the second leaves the first.
  - A read after a Save that fails leaves the row hidden; a hidden id that is no
    longer among the rows is not counted.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `nth` counts among `type.rows()` with the same
  `hide`. The × is an `icon-xs` ghost button after the summary,
  `aria-label="Hide for now"`, 24 px at least. Hidden outranks settled.
- [ ] **Step 4:** Run `npx vitest run`. Expected: pass.
- [ ] **Step 5:** Commit "Let a card be hidden for now".

### Task 10: The bar on one row

**Files:** Create `frontend/src/carry/BarRow.vue`. Modify
`carry/SelectionBar.vue`, `workspace/useOneRow.ts`, `workspace/MoreMenu.vue`,
`workspace/moreActions.ts`, `workspace/DraftDocument.vue`,
`cards/rewrite/RewriteBar.vue`. Test: create `frontend/tests/bar-row.test.ts`;
modify `rewrite-bar.test.ts`, `toolbar-fit.test.ts`.

**Interfaces:**

- `BarTool` extends `MenuAction` with `group: "rewrite" | "carry"`,
  `short?: string`, `popup?: boolean` and `expanded?: boolean`. `short` is what
  the row shows in place of the label (✎, `My actions ▾`).
- `BarRow` props: `tools: BarTool[]`, `reason: string | null`,
  `counts: string[]`.
- `useOneRow` options gain `gap?: number` (4 by default) and
  `spare?: () => number`, the px of what is shown only when everything fits; it
  returns `roomy: ComputedRef<boolean>`.
- `SelectionBar` hands its Copy and Move to the slot as `carry: BarTool[]`; with
  no slot it draws `BarRow` itself. `RewriteBar` takes `carry` and draws
  `BarRow` with all of them.

- [ ] **Step 1: Write the failing tests**, with element widths stubbed:
  - The order is Tighten, Clarify, Add citation, Ask for…, My actions, Copy to…,
    Move to…, ✎. Without a saved action there is no My actions.
  - Room for all and the counts: both counts, no ⋯. Room for all but the counts:
    no counts, no ⋯. Room for three: the first three and ⋯, whose menu reads Ask
    for…, My actions, Edit actions…, a rule, Copy to…, Move to….
  - Each item in the menu does what its button does; Ask for… opens its form,
    anchored to the bar, and closing it returns the focus to ⋯.
  - The bar narrows while its last button has the focus: the focus is on ⋯.
  - A reason stands in a row of its own, with Copy and Move below it.
  - Read view: Copy and Move alone. LaTeX: the rewrite actions alone.
  - A click ignored within 500 ms of a change says "The bar just changed. Press
    again.", which goes at the next click.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `BarRow` draws ⋯ with `MoreMenu`, which gains a
  `variant` for the dark bar. The rule goes between the two groups, in the row
  and in the menu.
- [ ] **Step 4:** Run `npx vitest run`, `npm run build` and `npm run size`.
  Expected: pass, at most 170,000 bytes.
- [ ] **Step 5:** Commit "Keep the selection bar on one row".

### Task 11: The bar's and the card's small points

**Files:** Modify `frontend/src/carry/useRewritePart.ts`,
`cards/rewrite/context.ts`, `requests.ts`, `RewriteBar.vue`,
`editor/heldSelection.ts`, `codemirror.ts`, `DraftEditor.vue`. Test
`frontend/tests/rewrite-late.test.ts`, `cards-rewrite-flight.test.ts`,
`cards-rewrite-stream.test.ts`, `rewrite-bar.test.ts`, `editor-dossier.test.ts`.

**Interfaces:** `createEditor` gains a last parameter `marksHeld = false`;
`answeredAbout(ids, before: ReadonlySet<string>)`, where `before` holds the
threads whose request had begun when the state was asked for, from a new
`begunIds(): Set<string>`.

- [ ] **Step 1: Write the failing tests**
  - The actions never answer: after 5,000 ms the bar opens with Ask for…, ✎,
    Copy and Move. They answer at 6,000 ms: the three built-in ones join it.
  - A state answer asked for before a refinement, and read after it: Accept
    stays disabled.
  - The reply's announcement is "Suggested:" and the whole sentence.
  - The visible reason has `aria-hidden="true"`; the live one has the words.
  - A dossier file's editor draws no held selection; the draft's does.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `useRewritePart` races its read against a 5 s
  timer. `saidOf` reads `reply.comment.text`. Under
  `@media (forced-colors: active)`, `.cm-held` has `forced-color-adjust: none`,
  no fill, and `outline: 2px solid Highlight`.
- [ ] **Step 4:** Run `npx vitest run`. Expected: pass.
- [ ] **Step 5:** Commit "Settle the small points of the bar and its card".

### Task 12: In a real browser, the docs, and shipping

**Files:** Modify `frontend/e2e/rewrite.test.ts`, `screen-sizes.test.ts`,
`authored.test.ts`, `docs/web/DRAFT-ITERATION.md`, `USER-INTERFACE.md`,
`CHEATSHEET.md`, `KEYBOARD-SHORTCUTS.md` if a key changed, `docs/REVIEW.md`,
`docs/SECURITY.md`, `pyproject.toml`, `uv.lock`, both plans here.

- [ ] **Step 1: Write the e2e tests**
  - At 1440 px with the steps, cards and Agent pane open, at 1024 and at 375:
    the bar is under 48 px high, and every action is reached by keyboard.
  - Edit a flagged sentence, see it fold, Undo, edit, Save with the flaw left
    in: the card is back.
  - × and Show, with no request in between.
  - With `forced-colors: active` emulated (Chrome): the held selection has an
    outline.
  - `axe` with a folded and a hidden row, in both themes.
- [ ] **Step 2:** Run them in Chrome and Firefox. A failure that is not in this
  list of files is tried on `main` before it is called a flake.
- [ ] **Step 3: Docs.** DRAFT-ITERATION.md and USER-INTERFACE.md: the order, ⋯,
  folding, hiding, and that hiding records nothing. SECURITY.md: the saved
  queries' save and delete take no `expect`, as the actions' do not. Then the
  three searches of DEVELOPER-AGENTS.md's step 4. Retake the screenshots that
  show the bar or a card, by the docs-updater skill.
- [ ] **Step 4:** Version 9.52.1 or the next free PATCH, then `uv lock`.
- [ ] **Step 5:** `bash scripts/check_local.sh`, the full pytest with coverage,
  `uv lock --check`, and `/open-code-review:delegate-review`. Try the webapp by
  hand on a copy of the sample project.
- [ ] **Step 6:** Open the PR, `Closes #1588` in its description, with "Schema
  changes: `draft/style.schema.json`, property added, PATCH". Say on the issue
  why the out-of-range span is closed, and tick the rest.
- [ ] **Step 7:** After green CI, `python scripts/merge_pr.py <N>` from this
  worktree. No release. Stamp the PR's number on both plans before the merge.
