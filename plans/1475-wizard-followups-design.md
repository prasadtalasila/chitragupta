# Clear the new-draft dialog's deferred problems: design

Status: **approved design, not built**. Written 2026-12-14 for
[issue 1475](https://github.com/prasadtalasila/chitragupta/issues/1475),
the problems found while building #1469 (PR #1474, v9.16.0) and deferred.

## Intent

The new-draft dialog, `dossier init` create mode and the draft page's
prep strip shipped with known rough edges. None loses data or bypasses an
approval. This issue removes them so the feature has no known defects,
and gives the prep strip one real improvement: it shows what the person
filled in, not only what the pipeline has run.

## Goals

- Every checkbox in #1475 fixed, or closed with a recorded reason.
- The prep strip shows a third state, **filled in, not run yet** (◐), from
  the core steps report, so the CLI and the webapp say the same thing.
- Docs that misstate a rule are corrected, the WRITE-A-* guides included.
- Line and branch coverage stays at 100%.

## Non-goals

- No new dialog features (no evidence picking in the dialog).
- No change to the help bundle's contents: `docs/images/demo.gif` stays in.
- No new gate, no new check promoted into a gate.

## Anti-goals

- A strip that ticks ✓ on something the pipeline has not run. ✓ keeps
  meaning "done by the pipeline"; ◐ is the only new meaning.
- Any citekey generated, guessed or rewritten, in code, tests or docs.

## Constraints

- CLI/webapp parity: the "filled" fact lives in core and reaches both
  surfaces; the webapp computes nothing the core does not report.
- Webapp types are generated from core TypedDicts (#1276); regenerate.
- One branch (`1475-wizard-followups`), one PR. *My call:* a **PATCH**
  bump and no release, since every item fixes a defect. The new done
  rules change what users see; if the owner counts that as new
  behaviour, it becomes the issue's one MINOR bump instead.
- House style: minimal comments, none in tests.

## Owner decisions (2026-12-14)

1. **Help bundle cap:** raise `HELP_CAP` in `frontend/build/help-docs.ts`
   by 1 MB, 7_700_000 → 8_700_000. The "lasting answer" item is closed
   with this as its recorded reason.
2. **Docs:** correct `docs/WRITE-A-SURVEY.md` and every other doc that is
   wrong, `WRITE-A-*` guides included. This overrides the standing "never
   change `WRITE-A-*`" rule for this issue only.
3. **Strip:** option **B**, a third ◐ state.
4. **How B is built:** approach **1**, a `filled` fact in the core steps
   report.
5. **✓ means actually done (choice b).** Today ✓ also shows for work the
   pipeline never ran: an outline with no queries is done at once, and a
   typed language finishes Scope. The owner chose to change the done
   rules (section A) rather than layer ◐ over them, accepting that
   `dossier status --steps` and the Steps screen change for every draft,
   and that existing drafts can lose ticks.
6. **Done rules (approved as proposed):** see section A. They follow the
   skills' own "Done when" lines, not who typed the content.

## Approaches considered for the strip's ◐ state

| | Approach | Trade-off | Verdict |
| --- | --- | --- | --- |
| 1 | Core `dossier status --steps` reports `filled` per stage from dossier content | Parity with CLI; correct; needs a core change and regenerated types | **Picked** |
| 2 | Browser infers ◐ from "some task done, stage not done" | No server change; wrong for Scope (`scope.md` always exists, so ◐ shows with nothing filled); webapp only | Rejected |
| 3 | Browser remembers what the dialog sent | Lost across machines/storage; stays "filled" after content is deleted | Rejected |

## Design

### A. Strip: `filled` in the steps report (core, CLI, webapp)

- `StepStage` (`chitragupta/core/draft/dossier/_status_entries.py`) gains
  `filled: bool`. It is true only for the three prep stages when the
  person has put content there; false for every other stage.
  - **scope**: `scope.md` holds a non-empty value for any field
    `NewScope` can set (reader, covers, does_not_cover, language,
    condition, consequence, question, key_terms, objections). Title,
    topic and genre do not count: the Simple tab always writes those.
    Placeholder text does not count.
  - **outline**: `outline.md` has at least one section with a brief,
    claim, queries or picks (the same "not empty" rule `_outline.py`
    applies).
  - **evidence**: at least one section in `outline.md` has a pick.
- **New done rules** (change `_steps.py` / `_steps_table.py`; these apply
  to every genre's steps report, not only the strip):

  | Stage | ✓ done | ◐ filled, not done | ○ |
  | --- | --- | --- | --- |
  | Scope | reader, covers and language all recorded (survey-writer `SKILL.md` step 0's "Done when") | any person-set field filled | none |
  | Outline | every section done (below) | at least one non-empty section | `outline.md` empty or missing |
  | Pick evidence | unchanged: retrieval logged and `evidence.md` has blocks | a pick recorded in a section | none |

  An outline section is done when: with `queries:`, its queries have run
  **and** the draft has its heading; with only `brief:`, `claim:` or
  `picks:`, the draft has its heading. Heading match uses the same
  comparison `_outline_drift.py` uses between outline and draft.
- **Accepted consequences:** Outline stays ◐ until the draft is written,
  so the Steps screen's "▸ current" stays on Outline while the agent
  drafts. Existing drafts whose scope lacks the reader or coverage, or
  whose outline has a section with no heading in the draft, lose a ✓.
  `genre-steps.md` and the skills' "Done when" lines are unchanged; the
  steps table test (`test_dossier_steps_skills.py`) must still pass.
- `dossier status --steps` (CLI text output) marks a filled, not-done
  stage the same way the webapp does: `◐ filled in, not run yet`.
- `frontend/src/steps/marks.ts` gains a `FILLED_MARK` (◐, words "filled
  in, not run yet"). `PrepStrip.vue` shows ✓ when done, ◐ when filled and
  not done, ○ otherwise, with the screen-reader text to match.
  `doneMarks` becomes a function returning each prep step's mark.
- Regenerate the generated types; update the strip's e2e screenshot.

### B. Webapp: the new-draft dialog

- **Collection counts:** core's collections view reports a parsed count
  per collection, so the CLI shows it too (my call, for parity);
  `listCollections` stops reading every collection's rows.
- **Close after navigating:** `NewDraftDialog.vue` resolves
  `draftLocation` and runs `router.push` before setting `open = false`;
  a failure stays visible in the open dialog.
- **Remove-row button** on each outline row in `OutlineStep.vue`.

### C. Webapp: the draft page

- `DraftWorkspace.vue` `loadText`: the `catch` branch ignores a failure
  for a draft the page has left, like the success branch.
- `useHand.ts`: a failed lazy import of `useFillPrompt` sets `problem`
  instead of rejecting unhandled.
- `useHand.ts`: "could not be filled in" only when a fill was due and
  failed; a failed draft-text read gets its own message.
- `PrepStrip.vue`: rename the `useHand` binding to `boundTo`.

### D. Core and CLI: `dossier init` create mode

- `learnt_from` runs once: `_validated` returns its result and
  `init_styled` takes it.
- Move `init_styled` into a new module so `_init_create` and
  `_init_style` no longer import each other; drop the pylint suppression.
- Restore the old refusal order: `check_genre` (figure conventions) runs
  before style and outline validation; a test pins it.
- `"language": ""` in a `--prepare` file means "settle later", like the
  dialog's empty field.
- Every malformed `--prepare` input exits **2** (`UsageRefused`),
  scope-field refusals included. *My call:* convert `DossierError` to
  `UsageRefused` on the `--prepare` path only; `check_scope` and
  `checked_outline` keep raising `DossierError`, so the webapp route's
  responses do not change.
- *My call:* `check_genre` runs first, as in the old `build_dossier_init`.

### E. Webapp routes

- Find out whether an app-level request-size limit exists. Add tests that
  an over-long field and an over-long list are refused by
  `init_draft_authored.py`'s caps. If no app-level limit exists, record
  that in the PR; adding one is out of scope unless trivial.

### F. Docs, help bundle, tests

- `HELP_CAP` → 8_700_000.
- Re-crop `docs/images/web/draft-strip-desktop.png` in
  `frontend/e2e/docs-new-draft-screenshots.test.ts` (it is re-shot anyway
  for ◐).
- Rewrap `docs/DESIGN.md` lines over the wrap width that #1474 introduced.
- Correct the outline-section rule to "a brief, a claim, queries or picks"
  wherever it is stated: `WRITE-A-SURVEY.md`, `WRITE-A-TEXTBOOK-CHAPTER.md`,
  `WRITE-A-THESIS-CHAPTER.md`, `WRITE-A-TUTORIAL.md`, `DOSSIER.md`,
  `CLI.md`, `DESIGN.md` (each checked; only wrong statements change).
- Document the ◐ state and the new done rules wherever the strip,
  `dossier status --steps` and the Steps screen are described.
- Fix the flaky drag test in `frontend/e2e/screens.test.ts` at its cause.
  If no cause is found in bounded effort, close the item with what was
  measured.

## Left to the builder

- Where in `scope.md` parsing the "any person field set" check lives.
- The new module's name for `init_styled`.
- The exact CLI text layout of the ◐ line.
