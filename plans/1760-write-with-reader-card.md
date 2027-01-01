# #1760 Write a draft with its reader card Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** A draft names its reader card in `scope.md` and is written for that
reader. Carrying the card across a book's chapters is #1805.

**Architecture:** A draft reads only its own `scope.md`, which gains a
`- card:` line in the header. The skills read it through the shared references
they already open. Nothing on the drafting side looks for a book.

**Tech Stack:** Python 3.12+ (core, CLI, FastAPI), Vue 3, Pinia, vitest, JSON
Schema to generated TypeScript.

**Spec:** the body of issue #1760, as edited on 2027-01-01. Read it first.
Pattern to follow: `dossier set-language` for a header line.

## Global Constraints

- Branch `1760-write-with-reader-card` from the latest `main`; one PR, closes
  #1760; one MINOR, the next free number. No release without the owner's word.
- `core/draft` never imports `core/review`. No model is called from
  `chitragupta/core/`. No new dependency.
- 100 % line and branch coverage, Python and frontend. At most 25 statements a
  function and 250 code lines a module.
- No docstrings or comments in tests; in code only binding constraints. After a
  type or parser change run `python -m scripts.gen_schemas`.
- No issue numbers in skills, docs or code. "Webapp", never "workbench".
- Never generate, guess or rewrite a citekey. No new gate.
- Policy rows start at 177. The branch of #1723 may take the same numbers:
  whichever lands second renumbers.
- `cp config.toml.example config.toml` in the worktree before pytest.
- Post a short status after each task, then go on.

## Decisions this plan makes

The issue leaves this open. Change it here before Task 2.

1. **A new draft can be given its card when it is created** (owner, 2026-12-31),
   in the wizard and in the `scope` of `dossier init --prepare`,
   which share one type. No card is chosen for the author.
2. **Simple offers the reader in free text only, Advanced the card and the text**
   (owner, 2027-01-01). The text goes under `## Reader`.

## Review Focus

1. **Every report filed so far holds `"alone": false`.** Expected: it opens with
   all its findings after the field is gone. Task 3.
2. **A `scope.md` with CRLF line ends or a BOM.** Expected: only the card line
   changes. Task 2.
3. **A card deleted or broken after a draft recorded it.** Expected: the draft
   page names it and says it cannot be used, and a skill says so and goes on.
   Tasks 4 and 5.

## File map

| File | Holds |
| --- | --- |
| `core/draft/scope_md.py` | the `card` key: read, replace, take off |
| `core/draft/dossier/_card.py` (new) | `dossier set-card` |
| `cli/draft/_dossier_scope.py`, `core/policy/rows.py` | the verb |
| `core/review/reader/*`, `_known.py`, `_reader_*.py` | `alone` taken out |
| `.claude/skills-common/references/writing-for-a-card.md` (new) | how a skill writes for a card |
| `webapp/_routes/draft_authored.py`, `draft_reads.py` | the routes |
| `frontend/src/workspace/ScopeCard.vue`, `DraftReader.vue` (new) | the Scope and Content lines |

`core/`, `cli/`, `webapp/` are under `chitragupta/`.

---

### Task 1: The trial, with no code

- [x] Done: `plans/1760-trial.md`. The owner chose the smaller build on
  2027-01-01.

---

### Task 2: `card:` in `scope.md`

**Files:** Modify `core/draft/scope_md.py`. Create `core/draft/dossier/_card.py`.
Modify `core/draft/dossier/scope_fill.py`,
`core/draft/new_draft/_create.py`, `cli/draft/dossier.py`,
`cli/draft/_dossier_scope.py`, `core/policy/rows.py`. Test
`tests/core/draft/test_scope_card.py`,
`tests/core/draft/test_dossier_init_create.py`,
`tests/cli/draft/test_dossier_writes.py`, `tests/core/policy/test_rows.py`.

**Interfaces:**

- Consumes: `hold`, `with_line`, `header_end`, `section_rows`,
  `profile.cards.usable`.
- Produces:
  - `scope_md.recorded_card(dossier: Path) -> str | None`
  - `scope_md.without_line(text: str, key: str) -> str`
  - `dossier._card.set_card(draft: Path, name: str | None) -> Path`
  - `dossier._card.with_card(text: str, name: str) -> str`
  - `NewScope` gains `card: str`, absent or empty for none

- [ ] **Step 1: Write the failing tests** for the card line

```python
def test_the_card_line_goes_under_the_language(scope):
    assert "- language: en-GB\n- card: ece-me\n" in with_card(scope, "ece-me")

def test_a_second_card_replaces_the_first(scope):
    assert with_card(with_card(scope, "cs"), "ece-me").count("- card:") == 1

def test_setting_and_taking_off_a_card_gives_back_the_bytes(draft, scope_file):
    before = scope_file.read_bytes()
    set_card(draft, "ece-me")
    set_card(draft, None)
    assert scope_file.read_bytes() == before

def test_a_card_that_does_not_exist_is_refused_and_nothing_written(draft, scope_file): ...
def test_a_card_with_problems_is_refused(draft, scope_file): ...
def test_a_card_line_under_a_section_is_not_the_drafts_card(): ...
def test_the_card_changes_no_reader_description(draft): ...
```

  Run the third for LF, CRLF and a file with a BOM.

- [ ] **Step 2: Run the file.** Expected: FAIL, the names do not exist.
- [ ] **Step 3: Implement.** Add `"card": _at_margin("- card:")` to `_READ` and
  `_CHANGED`.
- [ ] **Step 4: The verb.** `draft dossier set-card <draft> <name>` or `--none`;
  exactly one of the two. Payload `{card: str | None, scope: str}`. Row
  `Row(177, "draft dossier set-card", 4, **_HUMAN)`, as `set-language`.
- [ ] **Step 5: A card for a new draft.** Write the failing tests, then have
  `check_scope` refuse a card that is not `usable`, and `create` call `set_card`
  where it calls `set_language`.

```python
def test_a_new_draft_records_the_card_it_was_given(new): ...
def test_a_new_draft_with_an_empty_card_has_no_card_line(new): ...
def test_a_card_that_cannot_be_used_leaves_no_draft_and_no_dossier(new): ...
def test_prepare_takes_the_card_from_its_scope(new, prepare_file): ...
```

- [ ] **Step 6: Run** the four test files, `python -m scripts.gen_schemas`, then
  `pytest tests/core/policy tests/cli -q`. Expected: PASS. The census tests name
  every list a new verb must join; add it to each they report.
- [ ] **Step 7: Commit** "Record a draft's reader card in scope.md".

---

### Task 3: A chapter is never read by itself

**Files:** Modify `core/review/reader/{__init__,_filing,_handover,_render,_shown,marking}.py`,
`core/review/{_known,_reader_report,_reader_settled,_reader_filed}.py`,
`cli/review/reader.py`, `core/policy/{reading,display}.py`,
`webapp/_routes/review_reads.py`, `.claude/skills/reader-read-through/` and its
two copies, `frontend/src/cards/reader/{ReadAs.vue,ask.ts,labels.ts}`. Test the
files that hold `alone` today, under `tests/` and `frontend/tests/`.

**Interfaces:** Produces `known(draft, card, before) -> Known`,
`Now.known(card) -> Known`, `build_reader(draft, *, card, formats)`,
`build_reader_brief(draft, *, card)`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("alone", [False, True])
def test_a_report_filed_with_the_old_field_still_opens(filed, alone):
    for part in filed["parts"]:
        part["alone"] = alone
    assert len(held(filed).parts) == len(filed["parts"])
    assert len(held(filed).findings) == len(filed["findings"])

def test_alone_is_no_option(capsys):
    with pytest.raises(SystemExit):
        main([DRAFT, "--card", "ece-me", "--alone"])
```

  And in vitest: "Read as offers no box to leave the earlier chapters out".

- [ ] **Step 2: Run them.** Expected: the second and the vitest one FAIL. The
  first passes before and after; it guards the change.
- [ ] **Step 3: Remove `alone`** from the types, the parameters, the flag, the
  policy lists, the route, the dialog and the skill's message. Delete the tests
  that only tested it. In `ReadAs.vue` the `getTaught` call goes too, as
  nothing else in the dialog uses it.
- [ ] **Step 4: Run** `grep -rnE '\-\-alone|Alone:|by itself, without' chitragupta
  frontend/src .claude .agents .opencode docs`. Expected: only pages Task 6
  changes.
- [ ] **Step 5: Run** `pytest tests/core/review tests/cli/review tests/webapp -q`
  and `npm test` in `frontend/`. Expected: PASS.
- [ ] **Step 6: Commit** "Always read a chapter with the chapters before it".

---

### Task 4: The skills write for the card

**Files:** Create `.claude/skills-common/references/writing-for-a-card.md`. Modify
`genre-steps.md` §3 and `critique.md` beside it; `draft-reviser`,
`corpus-reviser`, `skeleton-expander`, `section-feedback` and
`reader-read-through`; `deep-research`'s brief for its writers; the Codex and
OpenCode copies. Test `tests/test_skill_reader_card.py`,
`tests/test_skill_size.py`.

- [ ] **Step 1: Write `writing-for-a-card.md`** with these rules and no others:
  1. Read `scope.md`. With no `- card:` line, stop here: write as the skill says.
  2. Run `python -m chitragupta.profile card show <name>`. If it cannot be used,
     say so in one line and go on with `## Reader`.
  3. Use freely: the card's *Use freely*, and the words under
     `### <card>`.
  4. One clause at first use for *Remind*; an explanation at first use for
     *Explain*; say the meaning for *Say which meaning is intended*.
  5. Begin explanations from *Start from*. Where the text touches a *Wrong
     belief*, state what is right and why.
  6. The card says which terms are known, `## Reader` what is special to this
     draft. The genre's rules come before both; a writing profile comes after.
  7. Never edit `- card:`. Never look for a book.
- [ ] **Step 2: Point to it** from `genre-steps.md` §3, which every genre skill
  and `skeleton-writer` opens already, and from `critique.md`. State there that
  a verbatim digest keeps its papers' words and does not use it. The other
  skills get one line each. `draft-reviser`, `skeleton-expander` and
  `section-feedback` have about 100 bytes left: cut first, and raise a budget
  only with its reason in `test_skill_size.py`.
- [ ] **Step 3: The default reader.** `reader-read-through` §1 reads: the card
  the user named; else the draft's `- card:`; else `draft-reader`.
- [ ] **Step 4: Write the test**: every skill above reaches
  `writing-for-a-card.md`, each heading it names is one `_card.py` reads, and
  the three harness copies agree.
- [ ] **Step 5: Run** `pytest tests -q -k skill`. Expected: PASS.
- [ ] **Step 6: Ask the owner** whether to run skill-bench on the changed skills
  before the merge.
- [ ] **Step 7: Commit** "Have the writing skills follow a draft's reader card".

---

### Task 5: The webapp

**Files:** Modify `core/draft/dossier/{_status_entries,_steps}.py`,
`webapp/_routes/{draft_authored,draft_said,draft_reads}.py`.
Create `frontend/src/workspace/{ScopeCard,DraftReader}.vue`. Modify
`landing/new/{BasicsStep.vue,ScopeStep.vue,newDraft.ts}`, `StepView.vue`, `catalogue.ts`,
`cards/AgentAsks.vue`, `cards/reader/ReadAs.vue`,
`help/pages.ts`. Test
`tests/webapp/test_webapp_reader_card.py`, `frontend/tests/scope-card.test.ts`,
`draft-reader.test.ts`, `new-draft-card.test.ts`,
the Read as tests.

**Interfaces:**

- `StepsEntry` gains `card: str | None` and `known_words: int` (those under
  the draft's card).
- `POST /api/draft/dossier/init/draft` takes `card` in its scope, from `NewScope`.
- `POST /api/draft/dossier/set-card` with `{draft, card: string | null}`, row 177.

- [ ] **Step 1: Write the failing server tests**: the entry's two fields, for a
  draft with and without a card; the POST with its confirmation.
- [ ] **Step 2: Implement the server side**, run `python -m scripts.gen_schemas`
  and the frontend's type generation, then `pytest tests/webapp
  tests/feature-parity -q`. Expected: PASS.
- [ ] **Step 3: Write the failing vitest tests**
  - Advanced, step 2 *Reader & scope*, begins with **Reader card**: **No card**
    chosen, then the author's cards (`yours`) and the samples (`sample`); a card
    with problems cannot be picked. The choice is sent as `scope.card`, and kept
    when a step is left and opened again. When the cards cannot be loaded, the
    draft can still be made. Hint with a card: "The agent writes for this reader:
    it uses the terms they know and explains the others." Without: "With no card,
    the agent writes for the reader you describe below."
  - Simple has **Who is the reader?** between *What is it about?* and *File*, a
    textarea of 3 rows, with the hint "In your own words: what they know, and what
    they want. Advanced also offers reader cards." It has no card list.
  - Advanced has the same box under the card, in place of the one-line *Reader*.
    Both are `form.reader`: text typed in one mode is there in the other.
  - In Simple `requestBody` sends `scope: {reader}` when the box holds text, and
    nothing else of the scope: a card picked in Advanced is not sent from Simple.
    An empty box sends no `scope`.
  - A heading line or an HTML comment in the box blocks Create in Simple too. The
    other Advanced checks do not.
  - Scope shows `Reader card`, a list with **No card** first, **Open the card ▸**
    and `1 word marked as known`. A count of 0 is
    left out.
  - The list waits while Scope has unsaved text, as the language does.
  - A card that is gone reads `ece-me (cannot be used)`.
  - Content shows `Reader: ECE + ME`, a link to Scope. With no card the line is
    absent.
  - Neither line names a book or a chapter.
  - Read as starts with the draft's card, marked `(this draft's card)`, before
    the last reader used; another pick is kept.
- [ ] **Step 4: Implement.** `ScopeCard.vue` follows `ScopeLanguage.vue`.
- [ ] **Step 5: Run** `npm test`, `npm run lint`, `npm run build`,
  `npm run size` in `frontend/`. Expected: PASS, under 170,000 bytes.
- [ ] **Step 6: Try it in the browser** on a copy of the sample project, at
  desktop and phone width: create a draft with a card, change it in Scope, Read
  as.
- [ ] **Step 7: Commit** "Show and set a draft's reader card in the webapp".

---

### Task 6: Docs, the version and the PR

**Files:** `docs/{PROFILES,DOSSIER,CLI,CLI-CHEATSHEET,APPROVAL-MODEL}.md`,
`docs/{HARNESS,FEATURES,FEATURE-ROADMAP}.md`,
`docs/web/{PROFILES,WRITING-A-DRAFT}.md`, `pyproject.toml`,
`uv.lock`.

- [ ] **Step 1: Write the pages.** `PROFILES.md` gains "Write a draft for a card"
  and loses reading a chapter alone. `DOSSIER.md` gets the `card:` line of
  `scope.md`. Leave the
  WRITE-A-* guides alone.
- [ ] **Step 2: Retake** the screenshots of the wizard, Scope, Content and Read
  as.
- [ ] **Step 3: Bump** the MINOR version and run `bash scripts/check_local.sh`
  and, for the frontend, `npm run e2e:firefox`. Expected: PASS.
- [ ] **Step 4: Check the issue's success criteria** one by one in the PR body,
  with the trial's table. Open the PR; merge only when the
  owner approves.

### Later decisions of the owner, 2027-01-01

- The skills' rules for a card stay in one shared file, `writing-for-a-card.md`.
  Skill-bench is not run.
- **Language** is a list of the three languages the style check knows, in the
  new-draft window and on Scope, where it shares a line with the card. Another
  tag is set with `draft dossier set-language`.
- The new-draft window's step tabs fit a phone.
- The docs pictures of older screens are retaken, and two are added.
