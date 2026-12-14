# Clear the new-draft dialog's deferred problems: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close every checkbox of
[issue 1475](https://github.com/prasadtalasila/chitragupta/issues/1475),
and make the steps report's ✓ mean "actually done" with a new ◐ "filled
in, not run yet" state shown by the CLI, the Steps rail and the prep strip.

**Architecture:** The "filled" fact and the new done rules live in core
(`chitragupta/core/draft/dossier/_steps.py`), reach the CLI through
`chitragupta/cli/draft/_dossier_steps.py`, and reach the webapp through
the generated `status` schema. Everything else is a local fix in the
file the issue names.

**Tech Stack:** Python 3 (core, CLI, FastAPI webapp), pytest; Vue 3 +
TypeScript, vitest, puppeteer e2e.

**Spec:** [plans/1475-wizard-followups-design.md](1475-wizard-followups-design.md)

## Global Constraints

- Assumes [DEVELOPER-AGENTS.md](../DEVELOPER-AGENTS.md) and
  [docs/CODE-STANDARDS.md](../docs/CODE-STANDARDS.md).
- One branch `1475-wizard-followups`, one PR. Version **9.16.2** (PATCH),
  no tag, no release.
- Line and branch coverage stay at 100% (Python and frontend).
- Comments and docstrings only for critical constraints; none in tests.
- Never generate, guess or rewrite a citekey, including in fixtures; use
  the existing fixtures' keys (`PARSED_KEY`, `OVERVIEW`, `SYNC`).
- No new gate; no check promoted into a gate.
- Never edit `frontend/src/api/generated/`: change the core type, run
  `python -m scripts.gen_schemas`, then `node scripts/gen-api.mjs` in
  `frontend/`.
- In this worktree, `cp config.toml.example config.toml` once before the
  full suite (stays untracked).
- No AI co-author trailers on commits.

## Review Focus

1. **An existing draft with no `outline.md`**: Outline stays `not_used`
   (no ◐, no new pending task). Pinned in Task 1.
2. **A heading that differs only in whitespace or case between
   `outline.md` and the draft**: compared exactly as the fingerprint does
   (`section.title` equality), so it counts as not written; the evidence
   text names the missing heading. Pinned in Task 1.
3. **`scope.md` still holding `init`'s placeholder comments or
   `language: not settled ...`**: not filled. Pinned in Task 1.
4. **A `--prepare` file with `"language": ""` and nothing else**:
   creates the draft, Scope ○ (not ◐). Pinned in Task 3.
5. **The draft page switched to another draft while the old draft's text
   request fails**: the new draft's strip stays shown. Pinned in Task 5.

---

### Task 1: Core: the `filled` fact and the new done rules

**Files:**

- Create: `chitragupta/core/draft/dossier/_scope_read.py`
- Modify: `chitragupta/core/draft/dossier/_status_entries.py` (`StepStage`)
- Modify: `chitragupta/core/draft/dossier/_status.py` (`Status`, `_fill_outline`)
- Modify: `chitragupta/core/draft/dossier/_steps_table.py` (`Rule`, every table)
- Modify: `chitragupta/core/draft/dossier/_steps.py` (`_RULES`, `_stages`)
- Modify: `chitragupta/cli/draft/_dossier_steps.py`
- Modify: `assets/schemas/` (regenerated)
- Modify: `docs/examples/sample-project/content/dossiers/**/scope.md` only if
  `test_the_sample_projects_survey` shows its Reader or Covers is empty
- Test: `tests/core/draft/test_dossier_steps.py`,
  `tests/core/draft/test_dossier_scope_read.py` (new),
  `tests/cli/draft/test_dossier_reads.py`

**Interfaces:**

- Produces: `filled_fields(text: str, draft: Path) -> set[str]` in
  `_scope_read.py`, returning the `NewScope` keys that hold a real value.
- Produces: `StepStage["filled"]: bool` (true only for `scope`,
  `outline`, `evidence` when filled), in the generated
  `@/api/generated/draft/dossier/status` types for Task 2.
- Produces: `Status.declared: Outline | None` (the parsed `outline.md`).
- Produces: new `Rule` values `"reader"` and `"covered"`.

- [ ] **Step 1: Write failing tests for `filled_fields`**

  In `tests/core/draft/test_dossier_scope_read.py`:
  `test_a_fresh_scope_has_no_filled_field` (after `dossier.init`, the
  result is `set()`); `test_each_filled_field_is_named` (after
  `fill_scope` with reader, covers, condition, key_terms `["twin"]` and
  `set_language(draft, "en-GB")`, the result is `{"reader", "covers",
  "condition", "key_terms", "language"}`);
  `test_placeholder_comments_are_not_a_value` (a `## Reader` holding only
  the `<!-- ... -->` comment is not `reader`).

- [ ] **Step 2: Run them; expect ImportError**

  Run: `uv run pytest tests/core/draft/test_dossier_scope_read.py -q`

- [ ] **Step 3: Implement `filled_fields`**

  `## Reader` / `## Covers` / `## Does not cover` count when the body,
  with `<!-- ... -->` removed, is non-blank. `- problem.condition:`,
  `- problem.consequence:`, `- question:` count when the value after the
  colon is non-blank. `key_terms` / `objections` count when at least one
  indented `-` item follows. `language` counts when
  `style_language.language_of(draft)` is not None. Reuse the `_SECTIONS`
  and `_FIELDS` maps from `_scope_fill.py` (import them; do not copy).

- [ ] **Step 4: Run them; expect PASS**

- [ ] **Step 5: Write failing tests for the new rules and `filled`**

  In `test_dossier_steps.py`, class `TestTaskRules`:
  - `test_an_opened_survey_has_its_scope_and_nothing_else`: update to
    `{"open": "done", "reader": "pending", "language": "pending"}`.
  - `test_a_language_alone_does_not_finish_scope`: `set_language` only →
    scope stage state is not `"done"` and `filled is True`.
  - `test_reader_and_covers_and_language_finish_scope`: `fill_scope`
    reader + covers, `set_language` → `states(entry, "scope")["reader"]
    == "done"` and stage `"done"`.
  - `test_a_brief_only_section_is_not_done_until_its_heading_is_written`:
    outline with `## Background` + `brief:` only, draft without that
    heading → outline `{"queries": "done", "covered": "pending", ...}`,
    stage `filled is True`; add `## Background` to the draft →
    `covered == "done"`.
  - `test_a_heading_differing_in_case_is_not_written` (Review Focus 2):
    draft heading `## background` → `covered == "pending"`, evidence
    names `Background`.
  - `test_no_outline_leaves_outline_unused` (Review Focus 1): no
    `outline.md` → `covered == "not_used"`, stage `filled is False`.
  - `test_a_pick_fills_evidence`: an outline section with a `picks:`
    entry for `PARSED_KEY` → evidence stage `filled is True`.
  - `test_placeholder_scope_is_not_filled` (Review Focus 3): fresh init
    → scope `filled is False`.
  - `test_only_prep_stages_can_be_filled`: draft/check/output stages
    always have `filled is False`.
  - Update `test_the_sample_projects_survey` and
    `test_a_fresh_survey_is_current_at_scope` to the new task sets.

- [ ] **Step 6: Run them; expect FAIL**

  Run: `uv run pytest tests/core/draft/test_dossier_steps.py -q`

- [ ] **Step 7: Implement the rules**

  - `_steps_table.py`: add `"reader"` and `"covered"` to `Rule`. In every
    table, after the `scope/open` task add
    `_t("scope", "reader", "Name the reader and the scope", _OPEN, <same
    steps as that table's scope/open>, "reader")`, and after the
    `outline/queries` task add `_t("outline", "covered", "Write a heading
    for each outline section", "", <same steps as that table's
    draft/write>, "covered")`. Skip a table with no `outline/queries`
    task.
  - `_status.py`: `Status.declared: Outline | None = None`;
    `_fill_outline` sets it to the parsed outline.
  - `_steps.py`: `_reader` → done when `{"reader", "covers"} <=
    filled_fields(...)`, evidence "scope.md names the reader and what it
    covers." / pending "scope.md lacks the reader or what it covers.".
    `_covered` → `not_used` with no `declared`; done when every
    `declared.sections` heading is in `{s.title for s in report.outline}`;
    pending naming the first missing heading ("No draft heading for
    Background."). `_filled(stage_id, facts) -> bool`: scope →
    `bool(filled_fields(...))`; outline → `declared` has a section;
    evidence → any `declared` section has `picks`; else False.
    `StepStage(..., filled=_filled(stage_id, facts))`.
  - `_status_entries.py`: `StepStage` gains `filled: bool`.
  - `_dossier_steps.py`: a stage with `filled` and state not `"done"`
    prints mark `[/]` and the suffix `, filled in, not run yet` after its
    state.

- [ ] **Step 8: Regenerate schemas; run the steps tests, the skills
  table test and the CLI reads test; expect PASS**

  Run: `uv run python -m scripts.gen_schemas && uv run pytest
  tests/core/draft/test_dossier_steps.py
  tests/core/draft/test_dossier_steps_skills.py
  tests/cli/draft/test_dossier_reads.py tests/test_schemas_current.py -q`

  Add to `test_dossier_reads.py`: `--steps` on a draft with a filled,
  unrun outline prints a line containing `[/]` and `filled in, not run
  yet`.

- [ ] **Step 9: Commit** — "Make a step's tick mean done, and report what
  a person filled in"

### Task 2: Webapp: ◐ on the prep strip and the Steps rail

**Files:**

- Modify: `frontend/src/steps/marks.ts`
- Modify: `frontend/src/workspace/catalogue.ts` (`doneMarks`, `markOf`)
- Modify: `frontend/src/workspace/PrepStrip.vue`
- Modify: `frontend/src/screens/DraftWorkspace.vue` (`marks` prop type)
- Modify: `frontend/tests/steps-data.ts` (fixtures gain `filled`)
- Test: `frontend/tests/workspace-prep-strip.test.ts`,
  `frontend/tests/workspace-catalogue.test.ts`

**Interfaces:**

- Consumes: `StepStage["filled"]` (Task 1).
- Produces: `FILLED_MARK: Mark = { icon: "◐", words: "filled in, not run
  yet" }` in `marks.ts`; `prepMarks(entry: StepsEntry | null):
  Record<"scope" | "outline" | "evidence", "done" | "filled" | "empty">`
  replacing `doneMarks`.

- [ ] **Step 1: Write failing tests**

  `workspace-catalogue.test.ts`: `prepMarks` returns `"done"` for a done
  stage, `"filled"` for `filled: true` and state `"current"`, `"empty"`
  otherwise; `markOf` for a stage-level step returns `FILLED_MARK` for a
  filled, not-done stage. `workspace-prep-strip.test.ts`: a filled
  outline renders `◐` with `data-done="filled"` and sr-only text
  `, filled in, not run yet`; a done step renders `✓`; an empty step `○`.

- [ ] **Step 2: Run; expect FAIL** — `cd frontend && npx vitest run
  tests/workspace-prep-strip.test.ts tests/workspace-catalogue.test.ts`

- [ ] **Step 3: Implement** `prepMarks`, `FILLED_MARK`, and the strip's
  three-way icon. In `PrepStrip.vue` rename the `bound` destructured from
  `useHand` to `boundTo` (the prop stays `bound`).

- [ ] **Step 4: Run; expect PASS**, then `npm run typecheck && npm run
  lint`.

- [ ] **Step 5: Commit** — "Show a filled-in step as ◐ on the prep strip
  and the Steps rail"

### Task 3: Core and CLI: `dossier init` create mode

**Files:**

- Create: `chitragupta/core/draft/dossier/_init_styled.py`
- Modify: `chitragupta/core/draft/dossier/_init_style.py`,
  `_init_create.py`, `_init_prepare.py`
- Test: `tests/core/draft/test_dossier_init_create.py`,
  `tests/cli/draft/test_dossier_init_create_cli.py`

**Interfaces:**

- Produces: `init_styled(draft: Path, genre: str, outline: bool,
  style_from: str, learnt: tuple[str, str | None] | None = None) ->
  tuple[list[Path], str, str | None]` in `_init_styled.py`; it calls
  `learnt_from(style_from)` only when `learnt is None`.
- `_validated` returns `(title, spec, outline_body, learnt)`.

- [ ] **Step 1: Write failing tests**
  - `test_create_learns_the_style_once`: monkeypatch
    `_style.learnt_from` (as imported where it is called) with a counter;
    `create(..., style_from=f"{OVERVIEW}")` calls it exactly once.
  - `test_a_bad_genre_is_refused_before_a_bad_outline`: `create(...,
    genre="tutorial", figure_conventions=True, sections=[empty section])`
    raises `check_genre`'s refusal; nothing written.
  - `test_an_empty_language_in_prepare_settles_later` (Review Focus 4):
    `--prepare` file `{"scope": {"language": ""}}` → exit 0, `language_of`
    is None, Scope `filled is False`.
  - `test_a_bad_scope_field_in_prepare_exits_2`: `{"scope": {"language":
    "xx_bad"}}` and `{"scope": {"reader": "## heading"}}` → exit code 2,
    nothing written. Same for an empty section in `sections`.

- [ ] **Step 2: Run; expect FAIL**

- [ ] **Step 3: Implement**
  - Move `init_styled` into `_init_styled.py`; `_init_style.py` and
    `_init_create.py` import it at top level; delete the deferred import
    and its pylint suppression.
  - `create`: run `if figure_conventions: check_genre(draft, genre)`
    before `_validated`.
  - `_init_prepare._scope`: drop a `language` whose value is `""` after
    strip.
  - `_init_prepare.load`: after parsing, call `check_scope(scope)` and
    `checked_outline(sections)` (when sections), converting
    `DossierError` to `UsageRefused(f"--prepare: {exc}")`.

- [ ] **Step 4: Run; expect PASS**, then `uv run pylint
  chitragupta/core/draft/dossier` (no cyclic-import warning).

- [ ] **Step 5: Commit** — "Learn a style once in dossier init, refuse a bad
  genre first, and exit 2 on any bad --prepare file"

### Task 4: Collections report their parsed count

**Files:**

- Modify: `chitragupta/core/corpus/bib_collections.py` (`CollectionEntry`,
  `entries`, `report`)
- Modify: `chitragupta/core/corpus/ledger_view.py` (`_collections` SQL)
- Modify: `frontend/src/landing/new/papers.ts`
- Modify: `assets/schemas/` (regenerated)
- Test: the existing `bib_collections` and ledger-view tests,
  `frontend/tests/landing-style.test.ts`

**Interfaces:**

- Produces: `CollectionEntry["parsed"]: int`. `entries(rows, names)`
  reads `row["status"]` (missing column → not parsed, like `of_row`).
  `report` lines end `{papers} ({parsed} parsed)`.

- [ ] **Step 1: Write failing tests**: an entry with two papers, one
  parsed, has `parsed == 1`; the `--collections` text line ends `2 (1
  parsed)`; `listCollections` makes exactly one `getLedger` call
  (assert the mocked fetch count) and returns `parsed` from the payload.
- [ ] **Step 2: Run; expect FAIL**
- [ ] **Step 3: Implement**: `SELECT citekey, collections, status FROM
  items`; `listCollections` maps the single payload.
- [ ] **Step 4: Regenerate schemas; run; expect PASS**
- [ ] **Step 5: Commit** — "Count each collection's parsed papers in the
  ledger, and read them in one request"

### Task 5: Webapp: dialog and draft-page fixes

**Files:**

- Modify: `frontend/src/landing/NewDraftDialog.vue`
- Modify: `frontend/src/landing/new/OutlineStep.vue`
- Modify: `frontend/src/screens/DraftWorkspace.vue` (`loadText`)
- Modify: `frontend/src/workspace/useHand.ts`
- Test: `frontend/tests/landing-dialog.test.ts`,
  `frontend/tests/workspace-prep-strip.test.ts`,
  `frontend/tests/workspace-document.test.ts`

- [ ] **Step 1: Write failing tests**
  - Dialog: `draftLocation` rejecting after create → the dialog stays
    open and shows the error in `role="alert"`.
  - Outline step: each row has a button with `aria-label="Remove section
    N"`; clicking it removes that row only.
  - Draft page (Review Focus 5): switch from draft A to B while A's
    `getDraftText` rejects late → B's strip stays shown.
  - `useHand`: the dynamic import rejecting → `problem` reads "The agent
    writes this draft now, but its request could not be filled in."; no
    unhandled rejection. Draft text read failing → `problem` reads "The
    agent writes this draft now. Its text could not be read, so no request
    was added." Draft with prose → `problem` is empty.
- [ ] **Step 2: Run; expect FAIL**
- [ ] **Step 3: Implement**: dialog sets `open.value = false` after
  `router.push` resolves; remove-row button (`variant="ghost"`, text
  "Remove"); `loadText`'s catch sets `text` only when `found ===
  draft.value`; `useHand` reads the draft text in its own `try`, and
  wraps the import and fill in a `try` that sets `problem`.
- [ ] **Step 4: Run; expect PASS**; typecheck and lint.
- [ ] **Step 5: Commit** — "Keep the new-draft dialog open until it has
  navigated, let an outline row be removed, and say the right thing when
  a hand-over cannot fill its request"

### Task 6: Webapp routes: body caps are tested

**Files:**

- Test: `tests/webapp/test_webapp_init_draft_routes.py`

- [ ] **Step 1: Write tests**: a `scope.reader` of `MAX_NOTE + 1`
  characters → 422 and nothing written; `key_terms` of `MAX_ITEMS + 1`
  items → 422; `sections` of `MAX_ITEMS + 1` sections → 422. Import
  `MAX_NOTE`, `MAX_ITEMS` from their modules; keep each body under
  `_guards.MAX_BODY` (1 MiB).
- [ ] **Step 2: Run; expect PASS** (the caps exist). If any fails, fix
  the route's annotation.
- [ ] **Step 3: Commit** — "Test that the new-draft route refuses an
  over-long field or list"

  The app-level limit exists: `chitragupta/webapp/_guards.py` refuses a
  POST body over `MAX_BODY = 1_048_576` with 413, so the 30 MB worst case
  cannot arrive. Say so in the PR body.

### Task 7: Docs, help cap, screenshot

**Files:**

- Modify: `frontend/build/help-docs.ts` (`HELP_CAP = 8_700_000`)
- Modify: `frontend/e2e/docs-new-draft-screenshots.test.ts`,
  `docs/images/web/draft-strip-desktop.png`
- Modify: `docs/WRITE-A-SURVEY.md:260,326`, `docs/WRITE-A-TEXTBOOK-CHAPTER.md:221`,
  `docs/WRITE-A-THESIS-CHAPTER.md:234`, `docs/WRITE-A-TUTORIAL.md:225`,
  `docs/DOSSIER.md:48,342`, `docs/DESIGN.md:294-320`, and any other line
  `grep -rnE "brief.{0,20}claim.{0,25}quer" docs .claude/skills-common`
  finds that omits picks
- Modify: `docs/DOSSIER.md` and `docs/CLI.md` where `--steps` is
  described; `docs/DRAFT-ITERATION.md` where the strip is described

- [ ] **Step 1**: State the rule as "a `brief:`, a `claim:`, `queries:`
  or `picks:`" everywhere it is stated; rewrap the `docs/DESIGN.md`
  lines #1474 added that run past the file's wrap width (the table row
  stays one line).
- [ ] **Step 2**: Document `[/]` / ◐ "filled in, not run yet", the new
  `reader` and `covered` tasks, and that ✓ now needs the reader, the
  coverage and the language (Scope) and a draft heading per outline
  section (Outline).
- [ ] **Step 3**: Set `HELP_CAP`; change the screenshot to clip the
  strip's own box plus 8 px padding so no line below is cut; re-shoot it
  with a filled outline so ◐ shows. Run the e2e file and the help build:
  `cd frontend && npm run build` (prints the help size, under the cap).
- [ ] **Step 4**: `uv run mkdocs build --strict` passes.
- [ ] **Step 5: Commit** — "Say picks count in an outline section, document
  ◐, and raise the help cap by 1 MB"

### Task 8: The flaky drag test

**Files:**

- Modify: `frontend/e2e/screens.test.ts:120-132` (and the component if
  the cause is there)

- [ ] **Step 1**: Run the test 20 times in isolation; record the failure
  rate and the failing assertion.
- [ ] **Step 2**: Find the cause (suspect: `widths()` read before the
  last keyboard resize has painted; wait for the width to stop changing
  over two animation frames before measuring). Fix at the cause.
- [ ] **Step 3**: 20 isolated runs pass. If no cause is found after two
  hypotheses, leave the test unchanged and record the runs in the PR body
  as the item's reason.
- [ ] **Step 4: Commit** — "Measure the panes after the Agent's resize has
  settled"

### Task 9: Version, full suite, PR

- [ ] **Step 1**: `pyproject.toml` version `9.16.2`; `uv lock`.
- [ ] **Step 2**: `bash scripts/check_local.sh` passes, including 100%
  coverage; `cd frontend && npm test && npm run e2e` passes.
- [ ] **Step 3**: Smoke: `python -m chitragupta.draft dossier init
  /tmp/x.md --genre survey --title T --prepare p.json` then `python -m
  chitragupta.draft dossier status /tmp/x.md --steps` shows `[/]` on
  Outline; the webapp's strip shows ◐ for the same draft.
- [ ] **Step 4**: Commit, push, open one PR closing #1475; tick every
  issue checkbox, with the recorded reasons for the help cap (owner's
  1 MB decision), the body limit (`MAX_BODY`), and Task 8 if unfixed.
