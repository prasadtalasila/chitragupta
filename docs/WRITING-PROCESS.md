# ✍ Writing process: from a bare corpus to a finished draft or book

**Webapp twin:**
[Outline and retrieval in the webapp](web/OUTLINE-AND-RETRIEVAL.md).

Status: **reference.**

This page gives the order the phases of writing happen in, and which
document has the detail for each. If your corpus is already synced, skip
to the phase you are at.

## 📚 Phase 1: set up your corpus

1. **Fill `papers/`** with `chitragupta-importer` or Zotero's BibTeX
   export ([IMPORT-CORPUS.md](IMPORT-CORPUS.md)).
2. **Sync the corpus layer**: `chitragupta corpus sync`. A citekey that
   later drops out of your `.bib` file is only reported, never deleted,
   unless you pass `--remove-stale`. The citation gate fails on it until
   an export restores it.
3. **Inspect what it found**: `chitragupta corpus ledger` (read-only).
4. **Optional: the enrichment layer.** Layout-aware parsing, semantic
   search and topic clustering are a second, deliberate pass that
   nothing in Phase 2 needs and no skill builds for you:
   `chitragupta enrich --stages docling,embed`.
   [RETRIEVAL.md](RETRIEVAL.md) says which stage is worth the cost.

## ✍ Phase 2: write a first draft

| Step | What | Command | Who runs it |
| --- | --- | --- | --- |
| 1 | Optional: declare your own structure | `chitragupta draft dossier init content/drafts/<slug>.md --genre <genre> --outline`, then edit the `outline.md` it writes | you |
| 2 | Ask for the draft, in plain words | e.g. "write a survey section on digital twin composability" | you |
| 3 | Retrieve evidence, write the draft, then gate, references and render | `chitragupta draft gate`, `chitragupta draft references`, `chitragupta draft render` | the matching skill |
| 4 | Read what it wrote | the draft under `content/drafts/`, its dossier under `content/dossiers/`, and (for four of the six genres) its evidence sidecar | you |

If you are unsure which of the six genres you want,
[GENRE.md](GENRE.md#-picking-one) matches it to what your reader is doing
while they read.

Step 1's `outline.md` is where you set out each section's `brief:`, one
or more `claim:` blocks, and optionally the exact `queries:` to search;
the skill runs those verbatim instead of inventing sub-themes.
[DOSSIER.md](DOSSIER.md) has the format, and what the dossier holds: the
working state a later session reloads instead of re-running everything.

For a survey, a thesis chapter or a textbook chapter you can put a stop
between steps 2 and 3. Ask for a skeleton ("write a survey skeleton on
...") and you get one point per paragraph, with its sources and no prose.
Cut and reorder the points, then ask to "expand the skeleton"
([GENRE.md](GENRE.md#-a-skeleton-first)).

## 🔁 Phase 3: revise a draft

**Never re-run the genre skill that wrote it.** Ask for the change in
plain words ("shorten the third section", "fix the grammar") and the
matching reviser picks it up, working from the dossier:

| You want... | Ask for | What it does |
| --- | --- | --- |
| An ordinary change: shorten, expand, restructure, correct, copy-edit | `draft-reviser` (the default) | Edits only the affected sections from the dossier; re-searches only for new ground. The cheapest path |
| The whole corpus re-searched, cost regardless | say so explicitly, e.g. "re-check the entire draft against the corpus" | `corpus-reviser`. Re-runs every recorded sub-theme query, honouring what was already rejected |
| A repair queued by a review scan | "work the review agenda" | `agenda-reviser`. Fixes one unattended finding at a time and re-verifies every fix through the gate |

These are the commands `draft-reviser` runs;
[DRAFT-ITERATION.md](DRAFT-ITERATION.md#-revising-a-draft) has the
reasoning behind each step:

| Step | What | Command |
| --- | --- | --- |
| 1 | Check whether the corpus or the draft moved since the last stamp, and mark the revision | `chitragupta draft dossier status content/drafts/<slug>.md`, `chitragupta draft dossier mark-revision content/drafts/<slug>.md` |
| 2 | Read the recorded scope and steering | reads `scope.md`, `steering.md` |
| 3 | Find the affected sections, and edit only those | `chitragupta draft dossier sections content/drafts/<slug>.md --citekeys --write` |
| 4 | Re-search only if the change opens new ground, honouring `rejected.md` first | `chitragupta draft retrieve search "<query>" --log content/drafts/<slug>.md` |
| 5 | Update the dossier for whatever changed | writes `evidence.md`, `rejected.md`, `sections.md`, `revisions.md`, `steering.md` |
| 6 | Re-gate, rebuild references, re-render, then stamp (only once the gate passes) | `chitragupta draft gate`, `chitragupta draft references`, `chitragupta draft render`, `chitragupta draft dossier stamp content/drafts/<slug>.md` |

The copy-edit pass (grammar, dialect, a style rephrase) is the one
exception: it edits the whole draft, searches nothing, and leaves one
`revisions.md` entry naming the convention applied
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-the-copy-edit-pass-and-the-entry-it-leaves)).

`draft-reviser` also handles **re-grounding**: when a corpus sync
removes a paper your draft cites, or when you want a section you
hand-edited to drive one extra retrieval round with its own new wording
([DOSSIER.md](DOSSIER.md#-the-fingerprint-as-a-retrieval-trigger-feature-roadmapmds-e4)).

### ✏ Handing a hand-edited draft back for the next iteration

You can also edit `content/drafts/<slug>.md` in your own editor or the
webapp's, at the same path. There is no `dossier rename`, so saving it
under a different path orphans its dossier, and every equation in the
draft silently reverts to typewriter text on the next render
([DOSSIER.md](DOSSIER.md#-the-draft-fingerprint-feature-roadmapmds-e3)).

Nothing runs when you save in your own editor. The next time you ask for
a revision, or run `chitragupta draft dossier status` yourself, it
compares the draft's text with the last `dossier stamp` and reports what
your edit may have left out of step with the dossier. `draft-reviser`
offers each finding one at a time and never applies a repair unasked
([USER-EDITS.md](USER-EDITS.md)). None of this is a gate.

Before you decide a draft is finished, [REVIEW.md](REVIEW.md) is the
human-facing check: thirteen advisory aids (verbatim overlap, citation
provenance, uncited claims, and more) that only report and never block.
Whether a section works for its reader is a separate question: ask an
agent for [feedback on
it](REVIEW.md#-feedback-on-one-section-review-feedback).

## 📕 Phase 4: write book chapters

A book is the same pipeline at a larger scale: one outline you sign off
once (`chitragupta draft spec`), then one generation contract per chapter,
each accepted on its own (`chitragupta draft unit`). Nothing downstream
starts without your sign-off on the outline.
[WRITE-A-BOOK.md](WRITE-A-BOOK.md#-the-steps-at-a-glance) has every step,
its command and who runs it.

## 📖 Phase 5: assemble the book

Once every chapter is accepted, `chitragupta draft book assemble` checks
the chapters against each other, composes and gates the book, and builds
the PDF. The `book-assembler` skill, or the webapp's Book screen, runs it
for you and shows what it found. Then you read the book: that is the
track's second human sign-off, and only you can make it.
