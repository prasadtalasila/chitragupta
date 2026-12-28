# Next line Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

Status: **implementation plan, awaiting the owner's review.** Nothing is
built.

**Goal:** Every draft and every book stage shows one core-chosen sentence
saying what comes next, in the CLI and the webapp.

**Architecture:** Two small core modules choose a rule and its sentence: one
for `dossier status --steps`, one for `spec status --pipeline`. The payloads
carry the result. The webapp maps a rule id to a button and draws it with one
shared component; it never chooses a rule.

**Tech Stack:** Python (TypedDict payloads, pytest), Vue 3 + TypeScript
(Pinia, vitest), generated JSON schemas.

**Spec:** [1665-next-line.md](1665-next-line.md)

## Global Constraints

- The first matching rule wins, in the spec's table order. No rule names
  Stamp.
- No button sends a prompt, or writes without the confirmation that exists
  today.
- No check becomes a gate. No citekey is generated, guessed or rewritten.
- Python and frontend line and branch coverage stay at 100%; initial JS at
  most 170,000 bytes gzipped (`npm run size`).
- At most 25 statements per function and 250 code lines per module.
- Few comments, none in tests; no issue numbers in `docs/`, skills or code.
- One PR, one MINOR bump: 9.56.0 to 9.57.0, or the next free MINOR if `main`
  has moved.
- After a change to a core payload type: `python -m scripts.gen_schemas`, then
  `node scripts/gen-api.mjs` in `frontend/`.
- Run Python as `/workspace/.venv-full/bin/python -m ...` from the worktree
  root.

## Review Focus

1. A citation is missing, but the last run on the result line passed: **Show
   it** in the bar still goes to the missing citation (Task 2).
2. The outline has an unsaved edit: the bar's **Sign the outline…** is
   disabled and says to save or discard first (Task 5).
3. An assembly was killed, so its status file still says `running`: the line
   says it did not finish, and does not vanish (Task 4).
4. `book.tex` exists with no `assemble-status.json`: Assemble and Read agree
   that the book must be assembled (Task 4).
5. Another book is being assembled: **Assemble…** in the bar is disabled and
   names that book (Task 6).

## Files

| File | Responsibility |
| --- | --- |
| `chitragupta/core/draft/dossier/_steps_next.py` (new) | the 11 draft rules |
| `chitragupta/core/draft/spec/_next.py` (new) | the book rules, one function per stage, and "out of date" |
| `frontend/src/components/NextLine.vue` (new) | the look: sentence, reasons, button slot |
| `frontend/src/workspace/next.ts` (new) | draft rule id to step and button label |
| `frontend/src/workspace/DraftNext.vue` (new) | the draft's bar and its actions |
| Existing payload types, CLI line files, book panels, `StepMenu.vue` | carry and show the result |

---

### Task 1: Draft rules in the core and the CLI

**Files:**

- Create: `chitragupta/core/draft/dossier/_steps_next.py`
- Modify: `chitragupta/core/draft/dossier/_status_entries.py` (`StepsEntry`),
  `_steps.py` (`steps_entry`), `chitragupta/cli/draft/_dossier_steps.py`
  (`steps_lines`), `assets/schemas/` (generated)
- Test: `tests/core/draft/test_dossier_steps_next.py` (new),
  `tests/core/draft/test_dossier_steps.py`,
  `tests/cli/draft/test_dossier_reads.py`

**Interfaces:**

- Produces, in `_status_entries.py`:

```python
NextRule = Literal[
    "scope", "skeleton-planned", "skeleton", "expanding", "unwritten", "gate",
    "unchecked", "unreviewed", "review-stale", "findings", "render",
    "library-changed", "done",
]

class NextEntry(TypedDict):
    rule: NextRule
    said: str      # without "Next: "
    evidence: str  # the task evidence or fact it rests on

# StepsEntry gains:  next: NextEntry | None
```

- Produces, in `_steps_next.py`:

```python
Read = tuple[TaskState, str]

class NextFacts(NamedTuple):
    stage: Stage | None
    reader: Read
    drafted: Read
    rendered: Read
    gate: GateFile | None
    gate_problem: str | None
    agenda: AgendaEntry | None
    drifted: bool

def next_entry(facts: NextFacts) -> NextEntry: ...
```

- [ ] **Step 1: Write the failing rule tests**

`READY` is a `NextFacts` where every fact is good: stage `"draft"`, the three
reads `("done", "e")`, a passing gate, an agenda with no items that is not
older, not drifted. `gate(*keys)` and `agenda(count, older=False)` build the
payload dicts.

```python
@pytest.mark.parametrize(
    ("changes", "rule", "said"),
    [
        ({"reader": ("pending", "e")}, "scope", "describe what this draft is about."),
        ({"stage": "skeleton-planned"}, "skeleton-planned", "the skeleton is not written."),
        ({"stage": "skeleton"}, "skeleton", "read the skeleton before it is expanded."),
        ({"stage": "expanding"}, "expanding", "the draft is not written."),
        ({"drafted": ("pending", "e")}, "unwritten", "the draft is not written."),
        ({"gate": gate("a", "b", "a")}, "gate", "2 citations are not in your library."),
        ({"gate": gate("a")}, "gate", "1 citation is not in your library."),
        ({"gate": None, "gate_problem": "No ledger"}, "unchecked",
         "the citations cannot be checked; sync your library."),
        ({"agenda": None}, "unreviewed", "the draft has not been reviewed."),
        ({"agenda": agenda(3, older=True)}, "review-stale", "the draft changed since its review."),
        ({"agenda": agenda(3)}, "findings", "3 findings to look at."),
        ({"agenda": agenda(1)}, "findings", "1 finding to look at."),
        ({"rendered": ("pending", "e")}, "render", "ready to render."),
        ({"drifted": True}, "library-changed",
         "nothing is waiting; the library has changed since this draft was started."),
        ({}, "done", "nothing is waiting."),
    ],
)
def test_the_rule_and_its_sentence(changes, rule, said):
    found = next_entry(READY._replace(**changes))
    assert (found["rule"], found["said"]) == (rule, said)


def test_the_first_match_wins():
    bad = READY._replace(
        reader=("pending", "e"), drafted=("pending", "e"), gate=gate("a"),
        agenda=None, rendered=("pending", "e"), drifted=True,
    )
    order = []
    for fixed in ({"reader": READY.reader}, {"drafted": READY.drafted}, {"gate": READY.gate},
                  {"agenda": READY.agenda}, {"rendered": READY.rendered}, {"drifted": False}):
        order.append(next_entry(bad)["rule"])
        bad = bad._replace(**fixed)
    assert order == ["scope", "unwritten", "gate", "unreviewed", "render", "library-changed"]


def test_no_rule_names_stamp():
    assert not [rule for rule in get_args(NextRule) if "stamp" in rule]
```

- [ ] **Step 2:** Run `pytest tests/core/draft/test_dossier_steps_next.py`.
  Expected: FAIL, no module `_steps_next`.
- [ ] **Step 3: Implement `next_entry`.** `evidence` is the read's own
  evidence for scope, unwritten and render; `gate["said"]`; `gate_problem`;
  the agenda's `filed_at`; otherwise `""`.
- [ ] **Step 4: Write the failing payload and CLI tests.** In
  `test_dossier_steps.py`: `entry["next"] is None` with no dossier and with no
  genre; after `dossier.init(draft, "survey")`, `entry["next"]["rule"] ==
  "scope"`. In `test_dossier_reads.py`, the first text line after `Steps:` and
  any `Stage:` line is `Next: describe what this draft is about.`; update the
  fixed line indexes there.
- [ ] **Step 5: Wire it.** `steps_entry` builds `NextFacts` with
  `_task_state("reader" | "drafted" | "rendered", facts)`, and `None` when
  `reason` is set. `steps_lines` yields `Next: {said}` before the stages.
- [ ] **Step 6:** Regenerate the schemas. Run `pytest tests/core/draft
  tests/cli/draft tests/webapp/test_webapp_steps.py -n auto`. Expected: PASS.
- [ ] **Step 7: Commit** `Say what a draft needs next in dossier status
  --steps`.

### Task 2: The bar on the draft screen

**Files:**

- Create: `frontend/src/components/NextLine.vue`,
  `frontend/src/workspace/next.ts`, `frontend/src/workspace/DraftNext.vue`
- Modify: `frontend/src/workspace/useResult.ts`, `DraftDocument.vue`,
  `StepView.vue`, `frontend/src/screens/DraftWorkspace.vue`,
  `frontend/tests/steps-data.ts` (`stepsEntry` gains `next`)
- Test: `frontend/tests/workspace-next.test.ts` (new),
  `frontend/tests/result-line.test.ts`

**Interfaces:**

- Consumes: `StepsEntry["next"]` from Task 1.
- Produces:

```ts
// components/NextLine.vue: <section aria-label="Next" data-next>, the button in its default slot
defineProps<{ said: string; reasons?: readonly string[] }>();

// workspace/next.ts
export type NextRule = NonNullable<StepsEntry["next"]>["rule"];
export const NEXT: Readonly<Record<NextRule, { step: string | null; label: string | null }>>;

// workspace/DraftNext.vue
defineProps<{ draft: string; next: NonNullable<StepsEntry["next"]>; current: string }>();
defineEmits<{ select: [step: string]; missing: [] }>();

// workspace/useResult.ts gains
showMissing(): void; // walks the steps' own gate, never the last run's outcome
```

`NEXT`:

| Rule | step | label |
| --- | --- | --- |
| scope | scope | Open Scope |
| skeleton-planned, skeleton | skeleton | Open Skeleton |
| expanding | skeleton | Expand |
| unwritten | content | Hand to agent |
| gate | content | Show it |
| unreviewed, review-stale, findings | report | Open Report |
| render | render | Open Render |
| library-changed | upkeep | Open Upkeep |
| unchecked, done | null | null |

Running the agenda writes a file with no confirmation today, so the review
rules open Report, where its run button is.

- [ ] **Step 1: Write the failing tests** in `workspace-next.test.ts`, using
  `stepsAt` and a `StepsPlan` whose entry sets `next`:
  - each rule draws `Next: <said>` and its label; `unchecked` and `done` draw
    no button;
  - **Open Report** puts `step=report` in the address, and sends no POST;
  - a button that only opens a step is hidden while that step is open;
  - the bar follows the result line in document order on Content, and is the
    first element of the Report, Render and Outline views;
  - no bar while the agent holds the draft, while the guide strip shows, and
    when `next` is null;
  - **Hand to agent** claims the draft exactly as the guide strip's button
    does, and sends no prompt;
  - after a second steps answer with another rule, the sentence changes with
    no reload;
  - **Show it** goes to the missing citation when the last outcome passed with
    `unknown: []`.

  In `result-line.test.ts`: with the bar showing the gate rule and no outcome,
  the result line is empty; with the bar hidden it still says the failure.
- [ ] **Step 2:** Run `npx vitest run tests/workspace-next.test.ts
  tests/result-line.test.ts` in `frontend/`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - `NextLine.vue` takes its look from the `data-next` section of
    `ChaptersPanel.vue`; the button keeps `min-h-11`.
  - `DraftNext.vue` uses `useHand` with `HandMoveDialog`, as `PrepStrip.vue`
    does.
  - `DraftWorkspace.vue` computes `next`: null while `hold.held`, or while the
    strip shows (`(bare || stage === "skeleton-planned") && !handed`);
    otherwise `entry.next`. It passes `next` to `StepView`.
  - `DraftDocument.vue` gains a slot `next` right after `ResultLine`, with the
    slot prop `showMissing`, and a prop `quietGate` that passes `null` as
    `ResultLine`'s `gate`.
  - `StepView.vue` fills that slot where it draws `DraftDocument`, and draws
    `DraftNext` first for every other view. From those views, `missing`
    selects Content.
- [ ] **Step 4:** Run the two tests, then `npm test` and `npm run typecheck`.
  Expected: PASS at 100%.
- [ ] **Step 5: Commit** `Show a draft's next step under its toolbar`.

### Task 3: The "next" badge in the step panel

**Files:**

- Modify: `frontend/src/workspace/StepMenu.vue`, `StepsSide.vue`,
  `frontend/src/screens/DraftWorkspace.vue`
- Test: `frontend/tests/workspace-next.test.ts`

**Interfaces:**

- Consumes: `NEXT` and the workspace's computed `next` from Task 2.
- Produces: a prop `next?: string | null` (a step id) on `StepsSide` and
  `StepMenu`.

- [ ] **Step 1: Write the failing tests.** With `review-stale`, Report's
  button holds `[data-step-next]` reading `next`, and no other step does; its
  own mark words stay for a screen reader. With Report unticked and not open,
  no badge exists and the bar still shows. With the bar hidden, no badge. With
  `done`, no badge.
- [ ] **Step 2:** Run the file. Expected: FAIL.
- [ ] **Step 3: Implement.** The badge replaces the visible mark words and any
  aside, and uses theme tokens (`bg-primary text-primary-foreground`), not the
  mock-up's blue.
- [ ] **Step 4:** Run `npm test`. Expected: PASS at 100%.
- [ ] **Step 5: Commit** `Mark the next step in the draft's step panel`.

### Task 4: Book rules in the core and the CLI

**Files:**

- Create: `chitragupta/core/draft/spec/_next.py`
- Modify: `chitragupta/core/draft/spec/_status_types.py`, `_pipeline.py`,
  `chitragupta/core/draft/unit/_commands.py` (`ChapterRow`, `_chapters`),
  `chitragupta/core/draft/book/_types.py` and `_run.py` (move `LOCK` to
  `_types.py`), `chitragupta/cli/draft/_spec_lines.py`, `assets/schemas/`
  (generated)
- Test: `tests/core/draft/test_spec_next.py` (new), `test_spec_pipeline.py`,
  `tests/cli/draft/test_book_split.py`

**Interfaces:**

- Produces, in `_status_types.py`:

```python
BookStage = Literal["outline", "chapters", "assemble", "read"]
BookRule = Literal[
    "fix-outline", "sign", "sign-again", "signed",
    "sign-first", "no-chapters", "chapter", "all-accepted",
    "accept-first", "run-failed", "run-unfinished", "assemble", "out-of-date", "built",
    "current",
]

class StopNext(TypedDict):
    rule: BookRule
    said: str
    stage: BookStage | None  # the stage the button opens; None: no button
    chapter: str | None      # the chapter id "chapter" and "accept-first" name
    reasons: list[str]

# PipelineStop gains:  next: StopNext | None
```

- `ChapterRow` gains `number: str`: "1", "2" for main chapters, "A", "B" for
  appendices, "" for front and back matter, as `numberOf` in
  `frontend/src/book/chapters.ts` counts today.
- Produces, in `_next.py`:

```python
class BookFacts(NamedTuple):
    problem: str | None
    spec: SpecStatusPayload | None
    units: UnitStatusPayload | None
    assemble: StopState
    assembly: AssembleStatus | None
    running: bool

def out_of_date(facts: BookFacts) -> list[str]: ...
def stop_nexts(facts: BookFacts) -> dict[StopId, StopNext | None]: ...
```

Placement: `spec` holds Outline's line when the outline does not parse,
`signoff_1` otherwise; `chapters`, `assemble` and `signoff_2` (Read) hold
their own. The other of the first two is `None`.

Sentences, with `stage` in brackets. `NAME` is "1 Vocabulary", or the title
alone with no number. `STATE` is one of `not written yet`, `drafted, not
accepted`, `changed since accepted`.

| Stop | Rule | said |
| --- | --- | --- |
| spec | fix-outline [outline] | fix the outline. |
| signoff_1 | sign [outline] | sign the outline. |
| signoff_1 | sign-again [outline] | sign the outline again; TITLES changed. |
| signoff_1 | signed [chapters] | the outline is signed. |
| chapters | sign-first [outline] | sign the outline first. |
| chapters | no-chapters [outline] | the outline has no chapters. |
| chapters | chapter [chapters] | 1 chapter waits for you. Start with NAME, STATE. ("N chapters wait" for more) |
| chapters | all-accepted [assemble] | every chapter is accepted. |
| assemble | sign-first [outline] | sign the outline before assembling. |
| assemble | no-chapters [outline] | the outline has no chapters. |
| assemble | accept-first [chapters] | accept every chapter before assembling; NAME is STATE. |
| assemble | run-failed [`stopped_at.stage`, else assemble] | fix what stopped step N, then assemble again. |
| assemble | run-unfinished [assemble] | the last run did not finish; assemble again. |
| assemble | assemble [assemble] | assemble the book. |
| assemble | out-of-date [assemble] | assemble again; the built book is out of date. |
| assemble | built [read] | the book is built. |
| signoff_2 | assemble [assemble] | assemble the book; there is nothing to read yet. |
| signoff_2 | run-unfinished [assemble] | the last assembly did not finish. |
| signoff_2 | out-of-date [assemble] | assemble again; the built book is out of date. |
| signoff_2 | current [None] | nothing is waiting. |

- TITLES joins the moved chapters' titles as "A", "A and B" or "A, B and C".
  With none moved but a part changed: "the part of TITLES changed". With only
  chapters gone: "a chapter was removed". Otherwise: "its text changed outside
  every chapter". Gone and part-changed chapters are also listed in `reasons`,
  in the wording `OutlinePanel.vue` uses today.
- `assembly is None` means no book, even where `book.tex` exists.
- `running` is `assembly["state"] == "running"` and `_file_lock.is_held(folder
  / LOCK)`; it makes the `assemble` and `signoff_2` lines `None`. State
  `running` without the lock is `run-unfinished`.
- `run-failed` needs `stopped_at`; on Read, any state other than `done` is
  `run-unfinished`.
- `out_of_date` returns the three sentences of `freshness()` in
  `frontend/src/book/read.ts`, word for word and in its order. They are
  `reasons` on both stages.

- [ ] **Step 1: Write the failing tests** in `test_spec_next.py`: one
  parametrised test over `BookFacts` with a row for every table line and every
  TITLES variant, asserting `rule`, `said` and `stage`; and these named tests,
  on the `signed_book` fixture:

```python
def test_a_killed_run_did_not_finish(signed_book): ...      # state "running", lock free
    # nexts["assemble"]["rule"] == "run-unfinished"
def test_a_run_under_way_has_no_line(signed_book): ...      # lock held by _file_lock.held
    # nexts["assemble"] is None and nexts["signoff_2"] is None
def test_a_book_with_no_status_file_is_not_assembled(signed_book): ...
    # both rules == "assemble", with book.tex on disk
def test_a_chapter_the_book_lacks_puts_it_out_of_date(signed_book): ...
    # reasons == ["Not in the built book: The data half."] with that unit's own title
def test_the_probe_creates_no_lock_file(signed_book): ...
```

  In `test_spec_pipeline.py`: the chapters' `number` values for front matter,
  two parts and two appendices are `["", "1", "2", "A", "B"]`.

- [ ] **Step 2:** Run both files. Expected: FAIL.
- [ ] **Step 3: Implement**, with `pipeline()` filling each stop's `next`.
  `book_tex(book).parent` is the folder of the status file and the lock.
- [ ] **Step 4: CLI.** `pipeline_lines` prints `Next: {said}`, indented by four
  spaces, under a stop that has one, then each reason indented by eight
  spaces. Update the exact-output test in `test_book_split.py`.
- [ ] **Step 5:** Regenerate the schemas. Run `pytest tests/core/draft
  tests/cli/draft tests/webapp -n auto`. Expected: PASS.
- [ ] **Step 6: Commit** `Say what each stage of a book needs next in spec
  status --pipeline`.

### Task 5: Chapters and Outline stages

**Files:**

- Modify: `frontend/src/book/ChaptersPanel.vue`, `chapters.ts`,
  `OutlinePanel.vue`, `frontend/tests/book-data.ts` (stops gain `next`,
  chapters gain `number`)
- Test: `frontend/tests/book-chapters.test.ts`, `book-chapters-pure.test.ts`,
  `book-outline.test.ts`

**Interfaces:**

- Consumes: `PipelineStop["next"]`, `ChapterRow["number"]` (Task 4);
  `NextLine` (Task 2).
- Produces: `stageNext(pipeline: SpecPipelinePayload, stage: Stage): StopNext
  | null` in `frontend/src/book/stages.ts`, reading `stageRows`' stop.

- [ ] **Step 1: Write the failing tests.**
  - Chapters draws `next.said` as given, even where it differs from what the
    table would suggest. The button is **Write chapter 1…** for an unwritten
    chapter and **Review chapter 1 ▸** otherwise, or **Write…** and **Review
    ▸** with no number. `sign-first` and `no-chapters` offer **Outline ▸**;
    `all-accepted` offers **Assemble ▸**.
  - Outline: `sign` and `sign-again` offer **Sign the outline…**, which opens
    today's confirmation; `fix-outline` switches to the Edit tab; `signed`
    offers **Chapters ▸**. The sign-off box has no Sign button and no
    changed-chapter lines. The parse problems still show.
  - With an unsaved edit, the bar's Sign button is disabled and "Save or
    discard your edit before signing." shows beside it.
- [ ] **Step 2:** Run the three files. Expected: FAIL.
- [ ] **Step 3: Implement.** Delete `nextLine` and `numberOf` from
  `chapters.ts`; `ChapterLine.number` comes from the payload.
- [ ] **Step 4:** Run `npx vitest run tests/book-`. Expected: PASS.
- [ ] **Step 5: Commit** `Show the core's next step on a book's Outline and
  Chapters stages`.

### Task 6: Assemble and Read stages

**Files:**

- Modify: `frontend/src/book/AssemblePanel.vue`, `ReadPanel.vue`, `read.ts`
  (delete `freshness`)
- Test: `frontend/tests/book-assemble.test.ts`, `book-assemble-run.test.ts`,
  `book-read.test.ts`, `book-read-pure.test.ts`

**Interfaces:**

- Consumes: `stageNext` (Task 5), `NextLine` (Task 2).

- [ ] **Step 1: Write the failing tests.**
  - Assemble: `accept-first` offers **Chapters ▸**, `sign-first` and
    `no-chapters` offer **Outline ▸**, `built` offers **Read ▸**. `assemble`,
    `run-unfinished` and `out-of-date` offer **Assemble…**, which opens the
    existing dialog; the lower Assemble button is then not drawn, so there is
    one.
  - `run-failed` offers **Fix it on Chapters ▸** (or Outline), or
    **Assemble…** when its stage is `assemble`. The stopped box keeps its
    message and has no button.
  - No line while this book's run is live, whatever the payload says.
  - While another book is assembled, **Assemble…** is disabled and "Another
    book is being assembled: …" shows.
  - `[data-stop]`, `[data-why]` and the checklist button for the line's own
    stage are gone; the checklist's other buttons stay.
  - Read: each rule's sentence; the button opens the Assemble stage; reasons
    show under the line; `[data-never]`, `[data-stale]` and
    `[data-unfinished]` are gone; the last build still shows below when there
    is one; the offline and loading lines are unchanged.
- [ ] **Step 2:** Run the four files. Expected: FAIL.
- [ ] **Step 3: Implement.** With `built`, **Assemble again** stays as the
  lower button.
- [ ] **Step 4:** Run `npm test`, `npm run typecheck`, `npm run lint`, `npm
  run build` and `npm run size`. Expected: PASS, 100% coverage, at most
  170,000 bytes.
- [ ] **Step 5: Commit** `Show the core's next step on a book's Assemble and
  Read stages`.

### Task 7: End-to-end check, documentation and version

**Files:**

- Modify: `frontend/e2e/draft.test.ts`, `frontend/e2e/book.test.ts`,
  `docs/web/DRAFT-ITERATION.md`, `docs/web/USER-INTERFACE.md`,
  `docs/web/WRITING-A-BOOK.md`, `docs/CLI.md`, `docs/DOSSIER.md`,
  `docs/book/SIGN-OFF.md`, `frontend/src/help/pages.ts` (only if a page it
  lists changes), `pyproject.toml` and the other files
  `scripts/check_version_bump.py` names, `docs/images/web/`, both files in
  `plans/`

- [ ] **Step 1: Add the end-to-end tests**, on the sample project: the thesis
  chapter says "the draft changed since its review."; rerunning the agenda
  from Report changes the sentence without a reload; at 390px the bar shows
  and the page does not scroll sideways; editing the outline makes the Outline
  stage say "sign the outline again; …".
- [ ] **Step 2:** Run `npm run e2e` for those two files. Expected: PASS.
- [ ] **Step 3: Update the docs.** Describe the Next line, its order, that it
  never blocks, and that "nothing is waiting" does not mean every check was
  run. Leave alone every page a skill names.
- [ ] **Step 4:** Retake the screenshots with
  `.claude/skills/docs-updater/scripts/retake.sh`, and look at each changed
  picture in light and dark themes.
- [ ] **Step 5:** Bump the version, mark both plan files as built, then run
  `bash scripts/check_local.sh` and the full `pytest -n auto --cov`. Expected:
  PASS.
- [ ] **Step 6: Commit** `Document the next line and bump to 9.57.0`. Push and
  open the PR only when the owner says so.
