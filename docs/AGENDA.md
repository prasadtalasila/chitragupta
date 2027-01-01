# 🗺 The agenda file, section by section

**Webapp twin:** [Review a draft in the webapp](web/REVIEW.md).

Status: **reference.**

**Written for** anyone reading an agenda report for the first time. The
flags are in [CLI.md](CLI.md#-chitragupta-review-agenda), what each aid
measures in [REVIEW.md](REVIEW.md), and the unattended-repair loop's
design in [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md).

An agenda is one ranked, deduplicated worklist merged from nine review
aids: every aid except itself, `union` (which reads a book),
`authorship` (which only a person reads) and `digest` (whose classes
describe a verbatim digest only). For the same reason `agenda-reviser`
must never run on a digest: its `verbatim-run` repair would paraphrase
the whole text ([VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)).

```bash
chitragupta review agenda content/drafts/dt/survey.md
```

This writes `content/review/dt/survey.agenda.md` and a `.json` sibling,
mirroring the draft's path. **It is a review aid, not a gate:** it exits
0 whatever it finds, blocks nothing and takes no lock.

## ⚠ The one thing to know before reading one

**The agenda reads the other aids' filed JSON. It does not run them.**

An aid with no written report is listed as not run in `## Sources`, so
run the aids you want with `--write` first (`provenance` files its report
without it):

```bash
chitragupta review verbatim scan content/drafts/dt/survey.md --write
chitragupta review uncited content/drafts/dt/survey.md --write
chitragupta review support content/drafts/dt/survey.md --write
chitragupta review agenda content/drafts/dt/survey.md
```

Only `--baseline` re-runs the aids
([Acting on an agenda](#-acting-on-an-agenda)). The prose check, the
dossier's drift and its recorded-but-uncited citekeys are computed on
every run.

## 📄 A complete agenda

The sample project's
[`survey.agenda.md`](examples/sample-project/content/review/dt-overview/survey.agenda.md),
without its banner, its "How to read this" note and most of its items:

```markdown
# Agenda: content/drafts/dt-overview/survey.md

- Draft: `content/drafts/dt-overview/survey.md`
- Command: `python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --formats md --json`
- chitragupta 9.40.1

## Sources

- Citation provenance: read
- Verbatim scan: read
- Citation coverage: read
- Multi-source synthesis: read, no item class defined
- TikZ layout check: not run
- Uncited prose: read
- Quotation integrity: read
- Claim support: read
- Prose (style_check): read
- Dossier drift: read
- Recorded-but-uncited citekeys: read
- Accepted items: none recorded for this draft

## Summary

- 11 verbatim-run
- 1 prose
- 8 unsupported-claim
- 8 uncited-claim

## Findings

### verbatim-run

- `6bdcbebedc51` [unattended] (1. Introduction): 13-word verbatim run citing `sample_dt_overview_2024`

    *source p.1, draft line 7, paragraph 3*

    > a digital model exchanges data with its physical counterpart only through manual steps

- `91bce1eac368` [unattended] (2. Keeping the twin true): 13-word skip-gram match citing `sample_dt_factory_2022`, 5 matched

    *source p.1, draft line 37, paragraph 7*

    > **draft** -- **showing** supervisors agreeing with the twin in over ninety five percent **of cases**

    > **source** -- **showed** supervisors agreeing with the twin’*s choice* in over ninety-five percent

### unsupported-claim

- `289df3c9be7c` [surfaced] (5. Gaps): `[@sample_dt_overview_2024]` scores weak: `Fidelity is argued to be purchased "decision by decision", yet no paper offers a`

### uncited-claim

- `13645296d189` [surfaced] (5. Gaps): `Three gaps stand out.`
```

## 🔍 Section by section

| Section | What it is | What to do with it |
| --- | --- | --- |
| the header | the draft, the command and the version | check it is the draft you meant; re-run the `Command:` line to reproduce the report |
| `## Sources` | per input (each aid, the prose check, dossier drift, recorded-but-uncited citekeys, the acceptance record): whether it was read, and its state | **read this before the findings.** A short agenda with four aids "not run" is not a clean draft |
| `## Refused as stale`, `## Accepted` | what is not on the worklist, and why | [see below](#-two-sections-that-appear-only-sometimes) |
| `## Summary` | counts per class, worst first | see the shape of the work |
| `## Findings` | the items, grouped and ranked by class then severity | work down it |

An aid's line in `## Sources` says one of:

- **read**: its report was found and merged.
- **not run**: no report exists, or it could not be read, with the
  reason. Its absence is not evidence of anything. A report that is not
  valid UTF-8 JSON, is not an object, lists findings that are not
  objects, or holds a finding field of the wrong type (a `line` that is
  text, say) is not run with that reason, rather than half-read; so is a
  report whose `draft` names another file, such as `a.md`'s report read
  for `a.tex`, which share report files
  ([REVIEW.md](REVIEW.md#-what-every-report-looks-like)).
- **read, no item class defined**: `synthesis` and `figure` are for a
  human and deliberately add no item.
- **read, nothing checked**: the quotation aid had no dossier, or no
  quote the draft cites, and no prose quotation. **Only prose quotations
  checked** says it had those.
- **stale**: the report is older than the draft. Re-run that aid. The
  reader report is stale when any card's part is: the draft, the card or
  an earlier chapter changed since that part was read.
- **not refreshed**: under `--baseline`, its refresh failed, so its
  findings are an earlier run's and are not counted.

The prose check is **partial** without `vale` on `PATH`. Dossier drift
and recorded-but-uncited citekeys are **not available** without a
dossier, and drift is read without the ledger when the corpus is
unavailable. The accepted items line gives the count of acceptances, or
says the record is **unreadable**, in which case nothing is suppressed.

## 📌 The item line

Every finding is one line with four parts:

```text
- `289df3c9be7c` [surfaced] (5. Gaps): `[@sample_dt_overview_2024]` scores weak: `Fidelity is argued to be ...`
   └─ id         └─ disposition └─ section anchor  └─ summary
```

| Part | Meaning |
| --- | --- |
| **id** (`289df3c9be7c`) | a stable 12-character handle: what `--accept` takes |
| **disposition** | `[unattended]` or `[surfaced]`; see below |
| **section anchor** | the draft heading the finding sits under; absent if it concerns no one section |
| **summary** | one deliberately thin line; the full payload is in the raising aid's report |

A `verbatim-run` line is followed by its excerpt: its place in source
and draft, then the copied words, or both sides with the differing words
marked. The id hashes the class, the section heading, the citekey and the
matched words, never a line number, so an edit elsewhere keeps it. Edit
the sentence and it gets a new id, so an acceptance cannot carry over to
rewritten text.

## 🏷 The classes

In rank order; within a class, items rank by severity, then by position.

| Class | Raised by | Means |
| --- | --- | --- |
| `missing-citekey` | dossier drift | the draft cites a citekey the corpus does not hold |
| `recorded-but-uncited` | dossier | `evidence.md` or `sections.md` records a source the draft cites nowhere |
| `verbatim-run` | verbatim scan | a run of words the draft shares with a parsed source, unless it is quoted and cited |
| `prose` | `draft style` | a finding of the prose check: a defect marker, an unexpanded acronym, dialect drift against `scope.md` and the rest. Spelling is left out |
| `reader-correction` | reader read-through | a number, count, reference or statement an agent reading the draft as the reader on a card, or as its own, found wrong; one item, naming every card whose reader found it |
| `unsupported-claim` | citation provenance | the cited source does not lexically support the claim citing it (`no support found` / `weak`) |
| `claim-support` | claim support | the same question asked by an entailment model: one item per scored citation, ranked rather than banded |
| `uncited-claim` | uncited prose | a sentence that reads as a factual claim with no citation |
| `misquoted` | quotation integrity | a quoted span that does not match the source it cites |
| `reader-wording` | reader read-through | wording that reader cannot follow |

A key the corpus no longer holds also fails provenance; that finding is
folded into its `missing-citekey` item. Items of different classes on one
line stay separate, each naming the other under `also_flagged`.
[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-item-classes) gives the reason
behind each class's disposition.

## ⚖ Unattended versus surfaced

`[unattended]` means mechanically re-checkable: an automated pass may
repair it **without asking first**. `[surfaced]` is a judgement only a
person can make. The line is whether a re-run of a check can verify the
repair, not whether it is easy: whether a source supports a claim is
settled by no re-run, so no loop may close it for you.

| Class | Unattended | Surfaced |
| --- | --- | --- |
| `missing-citekey` | always | |
| `verbatim-run` | severity `short` (under 15 matched words), from the `exact` or `skip-gram` tier | severity `long`, an `embedding`-tier run, or one marked `names` (mostly proper names) |
| `prose` | the rest | findings marked `repair: "review"`: a rule whose right repair may be to leave the text (`WideCodeLine` and `AcronymCase` among many), a `BareCitekey` set as code, inside a quotation or naming a key with no parsed PDF, a `TexMathDelimiter` inside a quotation, and a dialect finding whose dialect came from `config.toml` or whose match starts with a capital |
| the other seven | | always |

`draft style --json` gives each finding's `repair`. A finding your [style
preferences](CLI.md#-chitragupta-draft-preferences) leave out is no item,
and the `Prose` line under `## Sources` says how many there are.

A `missing-citekey` is unattended, but its repair is to **de-cite the
sentence**, which surfaces as an `uncited-claim` on the next agenda for
you to decide. The `missing-citekey` item, and the
`recorded-but-uncited` item the removed marker leaves, persist while
`evidence.md` or `sections.md` hold the key. The author clears them
with `dossier prune` for an `evidence.md` block, or `dossier sections
--citekeys --write` for a key only in `sections.md`, which `prune`
refuses.

## 🔁 Two sections that appear only sometimes

**`## Refused as stale`.** An item whose draft text has changed since
the aid found it is listed here (id, class, section, summary) instead of
in the worklist, because a repair aimed at text that no longer exists
could overwrite an author's edit. Only a `verbatim-run` can be refused.
It is not counted and is re-derived on the next run. An aid marked
`stale` in `## Sources` is different: its whole report is older than the
draft file.

**`## Accepted`.** An item you decide stands is recorded, and is absent
from the worklist while its id is unchanged. The section lists every
acceptance, marked `suppressed` or `not raised by this run`:

```bash
chitragupta review agenda content/drafts/dt/survey.md --accept 289df3c9be7c
chitragupta review agenda content/drafts/dt/survey.md --unaccept 289df3c9be7c
```

Only `claim-support`, `reader-correction`, `reader-wording`,
`uncited-claim`, `unsupported-claim` and `verbatim-run` may be accepted.
Accepting a reader's item settles it in the reader report too: wording
for its card, a correction for every card. Any other class exits **2**, so you
cannot accept away a misquotation or a missing citekey. `--unaccept`
takes an acceptance back, and the agenda raises the item again. Both
flags repeat, and one run may hold both. An id that neither the record
nor this run's `--accept` holds exits **2**, and nothing is written, the
run's `--accept` ids included. The record is written whole or not at
all: one that cannot be written exits **1** with the earlier record
intact.

A run with `--accept` or `--unaccept` files the agenda's `.md` and
`.json` only, so it answers in about a second, and it removes the
agenda's earlier `.tex` and `.pdf` of that draft, which would no longer
match. A note names what it removed and the bare `review agenda <draft>`
that renders them again. The webapp's Accept and Undo do the same.

## ✅ Accepting a citation from its card

**Accept** on a Source card
([REVIEW.md](REVIEW.md#-the-evidence-beside-each-sentence-review-sources))
marked weak, no support or check is `review agenda --accept`, writing the
same record, `<stem>.accepted.json` beside the draft's reports, so the
card and the agenda never disagree. A card carries up to two ids, its
`unsupported-claim` item and, once `support` has scored it, its
`claim-support` item, and Accept records both. **Un-accept** and **Undo**
are `--unaccept`.

These rules hold for every kind of card:

- **Accepting is the author's call.** An agent that runs `--accept` or
  `--unaccept` is asked about every time, under any scope
  ([the approval model](APPROVAL-MODEL.md#the-draft-scopes-rows)).
- **The draft is not changed.** Accept records a judgement.
- **It lasts while the sentence and its section heading do**, since both
  are in [the id](#-the-item-line).
- **It stays with this draft.** `dossier export` bundles the record and
  `dossier restore` brings it back
  ([MIGRATION.md](MIGRATION.md#what-goes-in-the-bundle)). Text carried to
  another draft with `draft carry` starts unaccepted there.

**A later `support` run does not undo an accepted citation.** The card
stays accepted when `support` scores it later, and comes back only when
that score puts it among the `check` citations and its `claim-support` id
is not yet accepted. The agenda lists the new `claim-support` item until
it is accepted there too, as it lists every scored citation.

## ✅ Accepting a sentence from its card

**Accept** on an Uncited card
([REVIEW.md](REVIEW.md#-the-uncited-sentences-beside-the-text-review-uncited-cards))
is `review agenda --accept` with the sentence's `uncited-claim` id, which
the card shows unchanged. It waits until the filed `uncited` report is
current, because the agenda resolves ids against that report.

## ✅ Accepting a passage from its card

**Accept** on a Verbatim card
([REVIEW.md](REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards))
records a `verbatim-run` id for each finding the card stands for: a card
that merges the same words from several papers holds several. The card is
accepted only when every one of its ids is recorded, so a new paper that
matches the same words brings it back.

An accepted run leaves the agenda, so `agenda-reviser` no longer works on
it. Accepting is the judgement that the run stands, whether it is common
phrasing, a false match or a restatement you mean to keep.

Accept resolves the ids against the filed `verbatim.json`. When that
report lacks one, the webapp files its quick half again first, `review
verbatim scan <draft> --write --lexical`, and the card's command in the
CLI says to run it first. That replaces the filed report, which `recheck`
reads as its "before" ([PLAGIARISM.md](PLAGIARISM.md#-verbatim-cards)).

A `verbatim-run` whose words changed is refused as stale before the
acceptance record is read, so it is reported as refused, never as
`suppressed`.

## 🧾 The JSON sibling

The `.json` serialises exactly what the Markdown prints, never a second
computation: every aid's envelope (`notice`, `aid`, `verb`, `draft`,
`command`, `version`; [CLI.md](CLI.md#-structured-output---json) has
them), plus:

| Key | What it holds |
| --- | --- |
| `view` | first after the envelope: `report`. A `--baseline` comparison prints `recheck` instead, so a reader tells the two documents apart by it. A report filed before 7.6.1 has none, and still reads as a baseline |
| `sources` | `aids`, per aid: `available`, `stale`, `refreshed`, `refresh_error`; `style` has `partial` and `silenced`, how many style findings [your preferences](CLI.md#-chitragupta-draft-preferences) left out; `drift` has `corpus_available`; `accepted` has `count` |
| `pass_bound` | the backstop on repair passes |
| `objective_class_count` | how many `unattended` items there are; a repair loop watches it fall |
| `items` | per entry: `id`, `class`, `section`, `citekey`, `line`, `page`, `end_page`, `paragraph`, `end_paragraph`, `unattended`, `summary`, and a class-specific `detail` object |
| `stale_spans` | what this run refused as stale |
| `accepted` | each stored acceptance, with a `suppressed` flag for whether it shortened this worklist |
| `notes` | last: the lines the run wrote to stderr as notes before filing, `[]` when none |

`--json` prints this document with what this run did inserted before
`notes`: `written`, the files it filed, and `accepted_now` and
`unaccepted_now`, which the sibling does not carry.

The count and bound are data because a skill cannot import a Python
constant, and a number hardcoded in its prose goes stale silently. An
item's `detail` is thin by design: a `verbatim-run`'s holds its
`severity` and a `verbatim_id`, the key to the full repair payload in the
raising aid's report (`survey.verbatim.json`).

## 🛠 Acting on an agenda

Read `## Sources`, then `## Summary`, then the `[surfaced]` items,
which need your judgement. To hand off the `[unattended]` ones, ask to
"work the review agenda": `agenda-reviser` repairs them one at a time,
re-running `chitragupta draft gate` and a baseline recheck after each,
and logs every attempt (refusals and reverts included) in
`revisions.md`. To check that a round of edits helped:

```bash
chitragupta review agenda content/drafts/dt/survey.md \
    --baseline content/review/dt/survey.agenda.json
```

This re-runs the aids, all but `reader`, which needs an agent (at
`--formats md`, so their `.tex`/`.pdf` go stale until a full-format run;
`coverage` with the draft's recorded queries, or not at all when it has
none) and reports each finding as `resolved`, `persisting`, `new` or
`accepted`, with `objective_before`, `objective_after` and
`objective_delta`. Without a synced ledger it says to run
`chitragupta corpus sync` and exits 1, changing nothing; plain
`review agenda` needs no ledger. A baseline filed for another draft (its
`draft` names a different file name) is refused with exit 2 before any aid
re-runs; a baseline with no `draft`, or one naming this draft from another
checkout, is read as before.

**Read `not_refreshed` first**: the aids whose refresh failed (a refusal,
an exit 0 that wrote nothing, as `support` does without the enrich stack,
or an exception). Their `.json` is an earlier run's, so their items are
left out of all four groups and both counts, on both sides, and the filed
report marks them `refreshed: false` under `sources.aids` and **not
refreshed** in its header. A driver must stop or surface such an aid,
never count its missing items as progress; `verbatim` matters most, being
the only aid with unattended items. An aid that raised does not stop the
run: `refresh_errors` gives the exception's one-line reason.

**Read `notes` too**: four classes can be left out of the comparison
although every aid refreshed, and `notes` says which and why. They are
left out of all four groups and both counts on both sides, as an
unrefreshed aid's are, but they are not named in `not_refreshed`, which
lists only aids whose refresh failed:

- **`prose`**, when the style check ran a different rule set for the
  baseline than now: `vale` on `PATH` for one run only, or the check
  unavailable on one side. Vale's findings would otherwise vanish and read
  as repaired. With `vale` absent on both sides the house rules are
  compared as usual.
- **`verbatim-run`**, when this run's verbatim scan says its exact and
  skip-gram tiers could not read everything (parsed text missing, or a
  draft largely in a script written without spaces; see
  [PLAGIARISM.md](PLAGIARISM.md)): a run can vanish from
  that scan without an edit. Also when the baseline was written by
  another release series (another `major.minor`), whose scan may read
  words otherwise and so give an unchanged run another id.
- **`reader-correction`** and **`reader-wording`**, whenever a reader
  report is on file on either side: no recheck can read the draft again.

**Read `objective_new` too**: a repair that resolves one finding and adds
another leaves `objective_delta` at 0, but `objective_new` (the
unattended items in `new`) shows 1, as in `3 -> 3 (+0), 1 new`. Under
`--baseline --json`, stdout carries the comparison payload with no
`items` key; the worklist still lands in the filed `.json`.
