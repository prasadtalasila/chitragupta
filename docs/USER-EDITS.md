# ✏ Hand-editing a draft, and handing it back

**Webapp twin:** [Iterating on a draft in the webapp](web/DRAFT-ITERATION.md).

Status: **reference.**

How to edit `content/drafts/<slug>.md` in your own editor, and have the
pipeline pick the edit up cleanly on the next revision. This page assumes
a finished, gated draft with a dossier
([WRITING-PROCESS.md](WRITING-PROCESS.md#-phase-2-write-a-first-draft)).
To ask a skill for the change instead, see
[Phase 3](WRITING-PROCESS.md#-phase-3-revise-a-draft).

[WRITING-STANDARDS.md](WRITING-STANDARDS.md) binds a hand edit as much
as a skill's own.

## 🎯 Why hand-edit at all

If you already know the three words you want changed, changing them
yourself is cheaper than a model turn. What you give up is the
bookkeeping: nothing updates `sections.md`, `evidence.md` or
`steering.md` for you. You do not have to restore it by hand, but knowing
what is out of step keeps the *next* revision cheap.

## ✅ Step 1: edit the file, at the same path

- **Keep the path.** There is no `dossier rename`. Saving under a
  different filename orphans the dossier at
  `content/dossiers/<the old path minus its suffix>/`, and a fresh
  `dossier init` on the new path starts from nothing.
- **Ordinary prose changes are always safe.** The one mechanical gate,
  the citation gate, reads the file you saved, whoever wrote it.

Nothing runs when you save, and you need not tell the pipeline anything
yet.

## 🗂 Step 2: leave the dossier alone

Of the files under `content/dossiers/<slug>/`, only `outline.md`,
`scope.md`'s argument fields and `style.md`'s `low` and `high` are yours
to edit ([DOSSIER.md](DOSSIER.md)). Leave the rest:

- **A fabricated `evidence.md` block is the same failure as a fabricated
  citekey.** A `claim:`/`quote:` pair for a source you have not
  re-checked is what [CLAUDE.md](../CLAUDE.md)'s one rule exists to
  prevent, even though no gate catches it.
- **The bookkeeping is generated.** `sections.md` is rebuilt wholesale
  by `draft dossier sections <draft> --citekeys --write`, so a hand edit
  to it survives only until the next run.
- **Say *why* you made a change** in the request you hand the draft back
  with. `draft-reviser` appends it to `steering.md`, dated.

## 🔁 Step 3: hand it back

You don't need a special phrase. Ask for whatever you want next:

- "I tightened the intro. Can you check the rest reads consistently
  with it?"
- "I fixed a typo in section 3, no other changes."
- "I reworded the claim about latency in section 2. Can you find a
  source for the new number?"

`draft-reviser` starts with the same status check you can run yourself:

```bash
python -m chitragupta.draft dossier status content/drafts/<slug>.md
```

It compares a digest of the draft's text with the one recorded at the
last `dossier stamp`
([the draft fingerprint](DOSSIER.md#-the-draft-fingerprint-feature-roadmapmds-e3)).

## 🔍 What `draft-reviser` finds, and offers one at a time

A changed digest is not a problem by itself. It opens five more specific
checks:

| What changed by hand | What `status` reports | What `draft-reviser` offers |
| --- | --- | --- |
| You added a citation | a citekey cited with no `evidence.md` block | add a block for it, treated like a newly kept citation, so you'll be asked what the source actually says |
| You removed a citation | an `evidence.md` block whose citekey is no longer cited | `python -m chitragupta.draft dossier prune content/drafts/<slug>.md --citekey <key> --apply` (dry-run without `--apply`), or note that the citation belongs back in the draft |
| You added a heading | a heading with no row in `sections.md` | `python -m chitragupta.draft dossier sections content/drafts/<slug>.md --citekeys --write` |
| You deleted a heading | a `sections.md` row with no matching heading | the same command. A rename shows up as one row of each kind |
| You reworded or deleted text `math.md` maps to LaTeX | a `math.md` row appearing nowhere in the draft or its glossary | update the row's key to the new span text, or drop the row if the quantity was cut |

A renamed heading that `outline.md` still has under its old name is
reported too, on any draft and whether or not it was stamped.
`draft-reviser` offers `dossier rename-heading`, which carries the new
name into the outline once you approve it
([DOSSIER.md](DOSSIER.md#outlinemd-the-humans-own-structure-declared-instead-of-guessed)).

Moving a section without renaming it reports nothing, because the check
compares the set of heading titles, not their order.

- **One at a time, acting only on what you agree to.** It never applies a
  repair unasked and never blocks your revision on an unanswered finding.
- **`not recorded` is not the same as `CHANGED`.** A draft never stamped
  has nothing to compare against, so `status` says so and runs none of
  the five checks. `python -m chitragupta.review agenda <draft>` still
  notices a removed citation: its `recorded-but-uncited` item needs no
  stamp.
- **`dossier status --json` holds the findings too**, under
  `fingerprint`.

Nothing here is a gate. A hand-edited draft never re-stamped makes the
next revision less efficient, never the draft wrong: `draft gate` still
checks its citekeys on every render.

## 🎯 The one thing it offers separately: re-grounding your new wording

If the section you edited has a `queries:` line in `outline.md`,
`draft-reviser` makes a second offer once the findings are settled:

> *"Since you hand-edited `<heading>`, I can also re-run that section's
> own declared query (currently `<query, shown to you verbatim>`)
> with your new wording appended. Want me to?"*

Accepting runs the query in two rounds, the second with your new prose
beside it, once per section per revision
([how it works](DOSSIER.md#-the-fingerprint-as-a-retrieval-trigger-feature-roadmapmds-e4)).
Declining, or having no `outline.md`, is the common case.

## 🗺 Edit by edit: what the dossier records and what notices

| Your edit | What the dossier records about it | What notices | The repair |
| --- | --- | --- | --- |
| Delete a sentence or passage that cites a source | the citekey's `evidence.md` block and its `sections.md` entry; both stay | `dossier status` (stamped draft only) and `review agenda` (any draft). `draft gate` never reads the dossier | `dossier prune`, then `dossier sections --citekeys --write`. `rejected.md` is never touched |
| Move a section or a subsection | `sections.md` rows, keyed by heading title alone; `evidence.md` has no section field | nothing, if the titles are unchanged. A figure, table or equation moved away from the sentence that refers to it shows as `*RefOutsideSection` in `draft style` | optional `dossier sections --citekeys --write`, which puts the rows back in draft order; the order in `outline.md` by hand, since nothing checks it. To move a section to another draft, use [`draft carry`](CARRY-TEXT.md) |
| Add, delete or change a figure | nothing: a figure lives in the draft's `<!-- figure: name -->` marker and `figures/<name>.tex` / `figures/<name>.txt` | `draft style` (`FigureNoCaption`, `FigureUnreferenced`, `FigureUnknownRef`, `FigureDuplicateId`), `draft render` (a marker whose file is missing) and `figure check` (a label, edge tag or panel letter one form has and the other lacks). Nothing reports a figure file no marker uses | update both forms by hand, or ask for the change in words: `draft-reviser` logs it and `figure-drawer` redraws it ([FIGURE-DRAWER.md](FIGURE-DRAWER.md)) |
| Add, delete or change an equation | `math.md` rows mapping exact span text to LaTeX; numbered equations are draft markers, not dossier rows | `dossier status` reports a `math.md` row whose span is gone. `draft render` warns on that and on a span with no row, and fails outright on a displayed `<!-- math -->` block with no row or no `math.md` at all. `draft style` checks `<!-- equation: id -->` markers | edit the `math.md` row; there is no command for it |

The table, figure and equation checks of `draft style` cover Markdown
drafts only: a `.tex` fragment's `\label`/`\eqref` pairs are not checked.
Only the book track's `python -m chitragupta.draft spec align <book>`
notices a reordering, comparing a chapter's headings with the sections
its `spec.md` declares.

## ⚠ Traps specific to a hand edit

Nothing watches for these while you type. `python -m chitragupta.draft
style` and `render` report them after:

- **A figure exists twice**, as TikZ in `figures/<name>.tex` and ASCII
  in `figures/<name>.txt`. Update both forms, or the PDF and the Markdown
  preview silently disagree. Adding or reordering a panel re-letters
  every panel after it, in both.
- **Ids don't renumber themselves the way displayed numbers do.** A
  literal "Table 3" typed into your prose is wrong once another table is
  inserted above it; write `<!-- tableref: <id> -->` /
  `<!-- figureref: <id> -->` instead. What a hand edit can break is the
  id itself: deleting a table, figure or numbered equation something
  still points at (`*UnknownRef`), leaving one nothing points at
  (`*Unreferenced`), or copying one along with its id (`*DuplicateId`).
- **A number in the prose can stop matching its table**
  (`TableNumberAbsent`), and a caption can start arguing instead of
  describing (`CaptionInterprets`).
- **Ask a skill for a whole-document pass (grammar, dialect, hedging).**
  `draft-reviser`'s copy-edit mode applies `scope.md`'s recorded
  `language:` and refuses to let a wording pass change a claim
  ([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-the-copy-edit-pass-and-the-entry-it-leaves)).
  A hand edit has no such guardrail.

## 🚫 What this is not

- **Not a way to add a new claim for free.** A new uncited fact is what
  [REVIEW.md](REVIEW.md)'s uncited-claim aid and the review agenda catch
  on the next pass.
- **Not a way to introduce a citekey.** The gate refuses one that was
  never synced from your own `.bib` export. If the fact needs a source,
  ask `draft-reviser` for it instead of typing a citekey you remember.
- **Not a substitute for the gate.** Run (or have `draft-reviser` run)
  `draft gate`, `draft references` and `draft render` before treating the
  draft as finished again.

## 🧪 Worked example

You open `content/drafts/dt-overview/survey.md`, reword the topic
sentence of section 2, delete every citation to a paper you decided
doesn't support the draft, and save. Later you ask: *"I tightened section
2 and cut the factory paper's citations. Can you check the rest of the
draft still reads consistently?"*

`draft-reviser` runs `dossier status`, sees `CHANGED since last stamp`,
and reports one finding: `sample_dt_factory_2022` has an `evidence.md`
block with no matching citation. It offers to prune the block, and you
agree. If section 2 has a declared query, it offers once to re-run it
with your new topic sentence; you decline. It reads the rest of the draft
for the check you asked for, records your request in `steering.md` and
the pass in `revisions.md`, runs the gate, and re-stamps the fingerprint
once it passes.
