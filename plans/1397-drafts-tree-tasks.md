# Drafts tree implementation plan (#1397)

**Goal:** the landing's Drafts tab and the top-bar selector show drafts
as genre ▸ folder ▸ draft by title, and a document with no dossier is
never listed and never opens the draft screen.

**Spec:** `plans/1397-drafts-tree.md` (the owner's decisions; this plan
argues from it). Version `7.8.2` → `7.8.3` (PATCH, the owner's "two fix
versions"); rebased onto #1396 before the PR.

## Global constraints

- The browser groups and sorts what the core sends; it derives no folder
  and no title from a path.
- C1 ≤25 statements per function, C2 ≤250 code lines per module.
- Python coverage 100%; vitest 100% line and branch; axe-core no serious
  or critical violation.
- No citekey is generated, guessed or rewritten, fixtures included.

## Tasks

1. **Core title.** A new `chitragupta/core/draft/draft_title.py`:
   `draft_title(path)` reads the first 200 lines; Markdown's first level-one `#`
   heading after YAML front matter and outside fences, LaTeX's first
   `\chapter`/`\section` (starred, `[short]`, nested braces), else the
   stem. Check: `tests/core/draft/test_draft_title.py`.
2. **`DossierEntry.folders` and `title`.** Check: `TestBuildDossierList`
   asserts both, a missing draft's title is `None`, a top-level dossier's
   folders are `[]`.
3. **`StepsEntry.title` and `dossier_missing`.** Check:
   `test_dossier_steps.py` asserts both for no dossier, a dossier and a
   missing draft.
4. **Schemas.** `python -m scripts.gen_schemas`; the schema tests pass;
   `node scripts/gen-api.mjs` regenerates the types.
5. **Tree model.** `frontend/src/landing/tree.ts`: genres in
   `genres.json` order, other genres alphabetical, Book, then "No genre
   recorded"; folders alphabetical; drafts newest first; books by title.
   Check: `tests/tree-pure.test.ts`.
6. **`DraftTree.vue`** on reka-ui `TreeRoot`/`TreeItem`, modes `open`
   and `choose`; 44px rows and no secondary line below 900px; groups
   collapsed below 900px except the newest's. The landing's Drafts tab
   uses it; `DraftRow.vue` and `BookRow.vue` go. Check: `landing.test.ts`.
7. **Selector as a popover.** `components/ui/popover/`; the tree in
   `choose` mode; title on the trigger, loaded when a draft is bound;
   no bound draft appended; rollback still after the popover closes.
   Check: `draft-selector.test.ts`, `draft-rollback.test.ts`.
8. **Titles elsewhere and no-dossier redirect.** Breadcrumb
   "Home ▸ genre ▸ title"; ConfirmBind, BindBanner and the step pane
   title use the title; `dossier_missing` replaces to `/` with a
   dismissable notice on the shell store. Check: `breadcrumb.test.ts`,
   `steps-screen.test.ts`.
9. **Landing medium tier.** "+ New" at medium and narrow, genre cards
   only at wide. Check: `landing.test.ts`.
10. **e2e and checks.** Update `frontend/e2e/` expectations; run the
    full local checks, the e2e suite, and a real smoke run of
    `draft dossier list --json` on the sample project.
