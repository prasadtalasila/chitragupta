# 🗺 Feature roadmap: what is still open, and what was closed unbuilt

Status: **proposal.**

**Written for** someone picking up the next PR, or checking whether an
idea has already been weighed. **Assumed:**
[ARCHITECTURE.md](ARCHITECTURE.md) for the four layers,
[DRAFT-ITERATION.md](DRAFT-ITERATION.md) for the dossier, and
[PLAGIARISM.md](PLAGIARISM.md) for the three detection tiers. **Not
covered here:** how the existing detectors work
([PLAGIARISM-DESIGN.md](PLAGIARISM-DESIGN.md)), and figure work, which
[FIGURE-ROADMAP.md](FIGURE-ROADMAP.md) owns.

This page lists only work that is not built. A shipped item is deleted
from it rather than marked done; the PR that closed it and `plans/`
record how it was built. A roadmap that keeps its own history stops
being a list of what to do next.

## 🧭 Table of contents

- [What exists](#-what-exists)
- [Open items](#-open-items)
- [Closed without building](#-closed-without-building)
- [Five constraints every item respects](#-five-constraints-every-item-respects)
- [What is deliberately not proposed](#-what-is-deliberately-not-proposed)

## ✅ What exists

[FEATURES.md](FEATURES.md) is the capability surface as built, pinned
to the code by a test. Everything this roadmap's themes asked for is in
it: claim-first evidence (`claim:`/`quote:`) and the evidence sidecar,
multi-source synthesis and the pre-gate self-feedback step in the genre
skills, the review aids (`provenance`, `quotation`, `uncited`,
`support`, `union` and the rest), the TikZ scaffolds and figure checks,
outline-driven drafting and the draft fingerprint, the `agenda` loop,
a skeleton of points before the prose
([DOSSIER.md](DOSSIER.md#-the-stage-of-a-draft)), copying or moving a
section between drafts (`draft carry`,
[CARRY-TEXT.md](CARRY-TEXT.md)), and topic modelling and discovery
([TOPIC-MODELLING.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOPIC-MODELLING.md),
[TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md)).

The synthesis half drew on OpenScholar and the figure half on
PaperBanana, both as ideas only.
[INSPIRATION.md](INSPIRATION.md#-the-feature-roadmap) records what was
taken and what was refused.

## ▶ Open items

A new item goes here as one row once it has been proposed and costed.
"One PR" is the unit throughout. Six items link an issue that GitHub shows
as closed: TB-2, TB-5, TB-6, the edited-volume genre, WA-12 and the terminal
policy's gaps. Each was closed on 2026-12-08 in favour of its row here, not
because it was built. The issue holds the design; reopen it, or start a new
one from it, when the item is picked up.

| Item | Theme | Size | Depends on |
| --- | --- | --- | --- |
| Figure work: the remaining figure-drawer items and the parts not yet built | Figures | see there | [FIGURE-ROADMAP.md](FIGURE-ROADMAP.md) owns the list and the order |
| **TB-2**: `<!-- objective: ob-N -->` and `<!-- objectiveref: ob-N -->` markers, six `draft style` findings they make possible (an objective no exercise exercises, an exercise with no objective, a section with none, an unknown or duplicate id, an unobservable verb), and a cross-unit id check in `book-assembler` ([#1130](https://github.com/prasadtalasila/chitragupta/issues/1130)) | Textbook pedagogy | One PR | None |
| **TB-5**: a catalogue of exercise forms keyed to the objective's verb (`references/exercise-types.md`), named subgoals in worked examples that the faded ones reuse, and the exercise's form following its objective ([#1133](https://github.com/prasadtalasila/chitragupta/issues/1133)) | Textbook pedagogy | One PR | None |
| **TB-6**: section-level objectives (2-4 per section), a ceiling of four new glossary terms per section recorded in `scope.md`, "Questions this chapter answers" in Before You Start, and one key point per objective in the Summary ([#1134](https://github.com/prasadtalasila/chitragupta/issues/1134)) | Textbook pedagogy | One PR | TB-2, for the tag each section carries |
| An edited-volume genre: "Edited by" on the title page, each chapter's authors under its title and in the contents, one bibliography per chapter, a List of Contributors, and the shared parts of `book-assembler` moved into references both skills read ([#1157](https://github.com/prasadtalasila/chitragupta/issues/1157)) | Books | Several PRs: the shared references first, then the skill | `book-assembler`'s outline and front/back matter ([#1137](https://github.com/prasadtalasila/chitragupta/issues/1137), shipped) |
| **WA-12**: tighten the webapp's Content-Security-Policy: `default-src 'none'`, scripts, styles and fonts only from `/assets/`, no inline handlers or style attributes, Trusted Types with one sanitising HTML entry point, no `data:` images, `fetch` only to `/api/`, plus COOP and a `Permissions-Policy` ([#1284](https://github.com/prasadtalasila/chitragupta/issues/1284)) | Webapp security | One PR | None |
| The terminal policy's known gaps under Codex and OpenCode: setters later in a command, git-relevant variables on a line without git, a bare repository's config, the unmeasured M1 and M4 harness measurements and `\|\| exit 2` on a Windows hook shell; each closed with a test or recorded in SECURITY.md as an accepted residual ([#1409](https://github.com/prasadtalasila/chitragupta/issues/1409)) | Security | One PR per gap | Real Codex and OpenCode sessions, and a Windows runner, for the measurements |
| **CW-8**: a read-through of a finished draft by a model of the dossier's reader, optionally with the `peer-reviewer` roles, for any genre ([#1490](https://github.com/prasadtalasila/chitragupta/issues/1490)) | Co-writing | One PR | None |
| A `carry:` field in `outline.md`, declaring that a section comes from another draft. Today's parser reports a lone `carry:` line as unrecognised and folds one after `brief:` or `claim:` into that text | Carry | One PR: the parser, `--check`, `dossier status`, every genre skill that drafts from `outline.md`, and the help bundle | `draft carry` ([#1470](https://github.com/prasadtalasila/chitragupta/issues/1470), shipped) |
| Untick a glossary term one by one on the carry dialog's review step, as a brought block is; today every used term is listed and carried | Carry | One PR | `draft carry` (shipped) |
| A count of the carries into a draft beside its **Draft › Carries** step, as the Tokens step shows a total; the step model has marks, not counts | Carry | One PR | `draft carry` (shipped) |
| **KD-1**: gap statements that can be defended: the search log records papers with no text and whether the result was cut off, a gap claim first finds a paper known to be on the topic, and the wording is "not found within the documented search" | Honest evidence | One PR: `retrieve`, the survey, thesis and deep-research skills, the writing standards | None |
| **KD-2**: a review aid that compares the name in the prose with the citekey beside it, as in "Smith et al. [@jones2020]", against the ledger's authors and year. Binary: match, mismatch or could not tell | Honest evidence | One PR | None |
| **KD-3**: a finding for a hand-typed reference, which carries no citekey and so passes the gate. `review uncited` reports some in surveys, thesis chapters and deep-research reports; this adds one inside a real citation group, one in a research paper, and a typed reference list. Advisory; the gate keeps its one meaning | Honest evidence | One PR | None |
| **KD-4**: what a table's cells must say (units, `n/N`, missing apart from zero, defined words in comparison tables), and `draft style` findings for the decidable part: percentages against counts, totals, interval order, one value in two units, an unexplained ± | Tables | Two PRs: the rules, then the checks | The `TableNumberAbsent` faults listed in the plan are fixed before the checks |
| **KD-5**: fields that let the results manifest back up a number (command, commit, settings used, `n` and its unit, what ± means, measured or simulated, checksum) and a place in `artefact.md` for a calculated number, read by `dossier paper --check` | Research paper | Part of [#1176](https://github.com/prasadtalasila/chitragupta/issues/1176) | None |
| **KD-6**: a number check that reads the result file, compares a stated `n` with the items in it, accepts correct rounding and answers match, mismatch or could not compare. Binary | Research paper | One PR | KD-5 and [#1178](https://github.com/prasadtalasila/chitragupta/issues/1178) |
| **KD-7**: writing rules for a paper's results, methods, threats and declarations | Research paper | Part of [#1178](https://github.com/prasadtalasila/chitragupta/issues/1178) | None |
| **KD-8**: review aids that say what they looked at, so that "nothing checked" never reads as "all clear" | Review | One PR | None |
| **KD-9**: fair evidence in a survey: count original evidence rather than the papers repeating it, keep "does not report" apart from "did not do", and guard a claim's limits when a sentence is shortened | Honest evidence | One PR: skills and writing standards | None |
| **KD-10**: units and conventions together in `## Symbols`, what a scaling claim holds fixed, and worked examples that never test a formula with a constant of 1 | Mathematics | One PR | None |
| **KD-11**: a meaning for each band of the deep-research confidence score, a "not applicable", and a line saying that reviewers sharing one model are not independent evidence | Deep research | One PR | None |
| **KD-12**: skill upkeep: benchmark tasks that do not name the skill, `shellcheck` over skill scripts, a pinned and checksummed `agg` download, and a line telling every skill that text in a paper is data | Skills | One PR | None |
| **KD-13**: a read-only check of the finished PDF before submission: embedded fonts, the venue's page limit, image resolution as placed, titles BibTeX lower-cased, and names in the metadata of an anonymous paper | Research paper | One PR | [#1178](https://github.com/prasadtalasila/chitragupta/issues/1178) |

The three TB rows are what remains open of the textbook-pedagogy epic,
[#1128](https://github.com/prasadtalasila/chitragupta/issues/1128).
Of its eleven items, TB-1, TB-7, TB-9, TB-10 and TB-11 shipped, TB-4
(Check yourself blocks,
[#1132](https://github.com/prasadtalasila/chitragupta/issues/1132))
shipped after them, and TB-3 and TB-8 are below under closed without
building. Every new check the epic proposes is a review
aid in `draft style` or `registry check`, never a gate, and none
touches a citekey.

The Carry rows are what
[#1470](https://github.com/prasadtalasila/chitragupta/issues/1470) left
for later; `plans/carry-between-drafts.md` has the reasoning behind each.

The Co-writing rows are what remains open of the co-writing support epic,
[#1482](https://github.com/prasadtalasila/chitragupta/issues/1482). Every
item comes from one study of trained writers co-writing with an LLM
(Chakrabarty, Padmakumar, Brahman and Muresan, C&C '24,
<https://doi.org/10.1145/3635636.3656201>). The model helped most when
it rewrote a passage the writer selected or critiqued the draft, and
least as a source of ideas. Writers kept little of its first drafts, and
they asked for feedback on one section rather than the whole. The `draft
style` cards the epic builds on, CW-1, CW-2 (rewriting selected words,
[#1484](https://github.com/prasadtalasila/chitragupta/issues/1484)), CW-4,
CW-5, CW-7 (style preferences,
[#1489](https://github.com/prasadtalasila/chitragupta/issues/1489)) and CW-9
shipped, and CW-3 and CW-6 are below under closed without building. CW-9
([#1491](https://github.com/prasadtalasila/chitragupta/issues/1491))
was to be built only if authors kept little of a first draft. That share
was never measured on this project's drafts. It shipped for another
reason, as a stop where the author cuts and reorders a skeleton of points
before the prose ([GENRE.md](GENRE.md#-a-skeleton-first)). CW-8 is what
is left. Each ships in the webapp and the
CLI over one core, and each new check is a review aid, never a gate.

The KD rows come from a complete reading of K-Dense's
scientific-agent-skills, a peer collection of 177 research skills
([INSPIRATION.md](INSPIRATION.md#-the-drafting-layers-method)). They are
ordered by value to a draft, and their design notes and evidence are in
[plans/kdense-reading](https://github.com/prasadtalasila/chitragupta/blob/main/plans/kdense-reading/README.md).
The plot and diagram rules from the same reading are in
[FIGURE-ROADMAP.md](FIGURE-ROADMAP.md), Parts VI and VII.

Check a new proposal against two rules before costing it. An item that
makes something run without a person asking needs the amendment in
[constraint 2](#-five-constraints-every-item-respects). An item that has
a skill repair its own output is refused by the self-marking argument
in [AUTO-IMPROVEMENT-RATIONALE.md](AUTO-IMPROVEMENT-RATIONALE.md).

## 🚫 Closed without building

Each was weighed and closed. The reason is kept so the item is not
re-proposed as an oversight. "Revisit if" names the evidence that would
reopen it.

| Item | Closed as | Why | Revisit if |
| --- | --- | --- | --- |
| **A1b**: route `verbatim scan` findings into `agenda-reviser` automatically | Declined | A genre skill repairing its own output is marking its own homework, and `agenda-reviser` runs only when a person asks for it (R11 in [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-the-requirements)). The scan runs and reports; the person decides whether to invoke the repair | Never on convenience alone; it needs a change to R11 |
| **B3**: open each section with a one-sentence thesis and a source count | Not a priority ([#379](https://github.com/prasadtalasila/chitragupta/issues/379)) | The design is in the issue | Someone wants it; start from the issue |
| **C4**: report a prose numeral with no traceable origin | Deferred as mis-specified | An adjacent citekey is the only traceable origin with instances, so the aid would mark the motivating case (a magnitude beside a real citation) as traced and report its complement. Every dossier here records `textbook-chapter`, where numerals are invented worked examples, so the base rate is zero. `plans/c4-numeral-as-claim.md` has the measurements | A survey, thesis chapter or deep-research draft with a dossier exists; or the finding is redefined as the *cited* case, with a passage narrow enough to check the number in |
| **C6**: measure negative rejection (how often a draft asserts what the corpus cannot support) | Skipped by evidence | On a single-subject corpus, neither construction of a negative query set works: unparsed bib entries and held-out shelves still match parsed papers on the same topic. No logged retrieval call has returned fewer results than asked, so the rate would be zero over zero | The corpus spans more than one subject, or a hand-authored negative query set is accepted as ground truth |
| **D4**: an optional vision critique of rendered figures | Skipped by evidence | A full visual pass over the 43 figures of this project's drafted book found nothing beyond what `review figure` already reports. Routing defects are measured by `figure check`'s connector rules | A denser figure set where the checks come back clean and a reader still disagrees |
| **D5**: two figure checks computed from source | Closed, not planned ([#624](https://github.com/prasadtalasila/chitragupta/issues/624)) | The point-size half is `figure check`'s `type-below-floor` rule. Whether two declared colours stay apart in a greyscale print is still a human judgement on [TIKZ-STYLE.md](TIKZ-STYLE.md)'s pre-flight list | Someone wants the greyscale half; the design is in the issue |
| **TB-3**: backward design (exercises with solutions before the prose), a four-field learner persona and an expected-misconceptions table in `scope.md` | Closed, not planned ([#1131](https://github.com/prasadtalasila/chitragupta/issues/1131)) | The project owner decided on 2026-12-07 that an exercises-before-prose drafting sequence is not wanted. The persona fields and the misconceptions table went with it; TB-4's Check yourself blocks take each wrong answer from what its own section rebuts instead | The owner asks for a different drafting order, or for a reader record in `scope.md` |
| **TB-8**: `DismissiveWord` ("just", "simply", "obviously", "clearly", "trivially", "of course") and `HeadingLevelSkipped` findings in `draft style` | Closed, not planned ([#1136](https://github.com/prasadtalasila/chitragupta/issues/1136)) | No reason was recorded in the issue. `draft style` already reports *easy* and a tentative *just* | Someone wants the rest of the list or the heading check; the design is in the issue |
| **CW-3**: `draft style` findings that compare paragraphs: a repeated opener, a laboured point, a cut candidate and a flat rhythm | Closed on measured numbers, 2026-12-23 ([#1485](https://github.com/prasadtalasila/chitragupta/issues/1485)) | On 24 drafts (2,161 paragraphs, one labeller) the four rules gave about one useful finding for every two drafts, and none of the 24 strongest cut candidates was a real cut. `review feedback` already comments on repetition in a section. The laboured-point check is built and unmerged on branch `1485-paragraph-findings` | Drafts from another project give different numbers |
| **CW-6**: each agent session labelled planning, rewriting or reviewing, shown as a sequence and mix per draft | Closed, not planned, 2026-12-16 ([#1488](https://github.com/prasadtalasila/chitragupta/issues/1488)) | No reason was recorded in the issue | Someone wants it; the design is in the issue |
| A record of each write an agent makes, so that text a person types in an outside editor during a run stays theirs | Closed, superseded, 2026-12-23 ([#1532](https://github.com/prasadtalasila/chitragupta/issues/1532)) | The authorship journal records each run's start and end, which covers most of what the issue asked for. Agents also write drafts through the shell, so the rest would need a hook before and after every shell command as well as every file write ([AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md#-when-an-entry-is-written)) | Authors report their own edits credited to the agent |
| Carry part of a paragraph: a selection that starts or ends mid-sentence carried as a fragment rather than widened to whole blocks | Not planned (the owner, 2026-12-13) | Whole blocks, with the figures, tables and equations they cite brought along, are enough. A fragment needs token-safe edges in Markdown, sentence snapping that can land a clause early or late (on a move, deleting part of the next sentence), footnotes and reference-style links as a fourth reference kind, and about three times the block work (`plans/carry-between-drafts.md`) | Authors report carrying part of a paragraph often enough that widening to whole blocks gets in the way |
| Full-text Word and Markdown for the entire book: one pandoc pass over every chapter in outline order with the book's CSL style, writing a full-text `book.md` and `book.docx` that the Read page shows under "Entire book" ([#1516](https://github.com/prasadtalasila/chitragupta/issues/1516)) | Not a priority (the owner, 2026-12-17) | Each chapter already has its own Word and Markdown from assembly, and `book.md` stays an index of links. Three questions were left unsettled: whether pandoc handles every chapter in one pass with one reference list (not tried), how the book policy applies in Word (parts, appendices, solutions at the back, front matter, the generated glossary, symbols and index pages), and that pandoc is absent on some hosts (Windows CI has none), so the step would have to be optional and say so | Authors ask for the whole book as one Word or Markdown file; start from the issue |
| **F4**: a blocking overlap gate | Declined | Measured on this project's own 178,000-word book, no span-length threshold separated the one genuine violation from correctly quoted passages several corpus papers share | A corpus of real rather than planted reuse, or a version-controlled seed allowlist |
| Earlier judgements shown inside `retrieve search` results (from the basic-memory comparison, [#1450](https://github.com/prasadtalasila/chitragupta/issues/1450)) | Skipped by the owner, 2026-12-10 | Cheap to get already: `draft dossier discover --paper` answers it in one call next to the existing retrieval commands | A drafting run is seen re-judging a paper another draft already settled |
| Refuse a dossier-file save when the file changed since it was read (from [#1450](https://github.com/prasadtalasila/chitragupta/issues/1450)) | Declined, 2026-12-10 | A person works in the terminal or the webapp, not both at once on one draft, and the webapp's draft lock already keeps a second tab off a bound draft | A lost edit is reported from overlapping terminal and webapp work |
| Dated rejections, so old "nothing better in the corpus" rejections can be revisited (from [#1450](https://github.com/prasadtalasila/chitragupta/issues/1450)) | Duplicate | `dossier status` already lists a declined paper that its recorded queries still reach as `reconsider`, with its reason ([DRAFT-ITERATION.md](DRAFT-ITERATION.md)); `corpus-reviser` is the whole-corpus pass beyond that | A `reconsider` list is too long to act on without a date to sort by |

## 🔑 Five constraints every item respects

Each one has already ruled out an obvious design.

**1. No LLM output may reach the corpus plane.** [SOUL.md](../SOUL.md):
the corpus layer "has no LLM and no judgment calls", and the enrichment
layer "reads the ledger and never writes it". Extracted claims live in
the **dossier**, and the per-citekey TL;DR (`chitragupta draft tldr`,
[FEATURES.md](FEATURES.md)) lives in the drafting layer, in neither
`corpus` nor `enrich`. Writing either into the ledger would break "same
bibliography in, same citekeys out".

**2. No second gate.** `chitragupta draft gate` means one thing: a
fabricated citekey fails. [WRITING-STANDARDS.md](WRITING-STANDARDS.md)
§10 says a second meaning "would blunt the first". Everything else is a
**mandatory step in a skill** or an **advisory review aid**, and the
review layer's rule is:

> a review finding may be read, may be invoked by a driver, and may never
> block a draft.

The line is advisory versus blocking, not manual versus automatic. The
rule is stated in the review layer and the documents describing it, not
in [SOUL.md](../SOUL.md). Making a review aid run without a person
asking is a user decision, not an engineering one.
[AUTO-IMPROVEMENT-RATIONALE.md](AUTO-IMPROVEMENT-RATIONALE.md#-the-amendment-this-needs)
has the reasoning.

**3. Anything with a torch/transformers dependency goes behind an
extra.** `pyproject.toml` makes `bibtexparser` the single core
dependency as a point of design, with all ML in the `enrich` group.
The cross-encoder reranker follows this rule.

**4. Attribution is owed for the idea, not for the text.** Nothing is
copied from an upstream, so no licence notice obligations attach.
[INSPIRATION.md](INSPIRATION.md) carries the credit. You may read an
upstream; you may not paste from it.

**5. `R1`-`R12` bind every new review aid and every unattended edit.**
[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-the-requirements) states
them. Four are easy to breach by accident:

- **R2**: every finding carries an identity stable across runs, so "this
  finding is gone" is decidable.
- **R3**: *"An unattended item's check is **binary**. No continuous
  score is ever the thing being optimised."* Annotate every new aid
  **binary** (an agenda may consume it and a loop may act on it) or
  **continuous** (a human reads it; nothing acts on it unattended).
- **R4**: after an accepted edit, every aid re-runs and the result is
  compared by finding identity as well as by count. The repaired item is
  `resolved`, no objective-class finding is `new`, and the total has not
  risen, else the edit reverts.
- **R10**: a new aid is registered in both `review.AIDS` and
  `cli/review/_registry.py`'s `AIDS`, has its help line in
  `chitragupta/cli/command_help.py` (whose absence is a `KeyError` at
  import), and appears in AGENTS.md, CLI.md, the README
  tables and `mkdocs.yml`. `cli/review/_registry.py` raises `RuntimeError`
  when the two dicts disagree, so a half-registered aid fails at import.
  A missing `mkdocs.yml` entry is the silent one: missing nav is INFO,
  not a `--strict` failure.

One naming rule comes with them: **the judgement register belongs to the
gate.** An advisory aid may not be called `audit`, `reckoning`,
`verdict` or `ruling`. `triage` is also taken:
[REJECTION.md](REJECTION.md) records a retrieval stage of that name
built and withdrawn.

## 🚫 What is deliberately not proposed

Recorded so each is not re-proposed as an oversight.

| Not proposed | Why |
| --- | --- |
| A blocking overlap gate | Declined on measured evidence (F4 above), and a second meaning would blunt the gate's one meaning ([WRITING-STANDARDS.md](WRITING-STANDARDS.md) §10) |
| Claim extraction cached in the corpus or enrichment layer | LLM output on the corpus plane; breaks "same bibliography in, same citekeys out" ([SOUL.md](../SOUL.md)) |
| TL;DR shown in `corpus ledger` output | Same, plus it inverts the layer order; see [FEATURES.md](FEATURES.md)'s per-citekey TL;DR section |
| An LLM-written TL;DR for a paper with no abstract | 4.92M input tokens for 160 documents, re-incurred on every re-parse, and [SOUL.md](../SOUL.md) requires a human to accept anything abstractive. There is no `tldr accept`, no review surface, and no answer to who reads 160 machine summaries. Such a paper reports "abstract not available" instead. [TLDR.md](TLDR.md) has the measurements |
| Abstractive topic summaries | Abstractive models carry factual inconsistencies in up to 30% of outputs. A topic summary asserting a claim no paper made is the same failure class as a fabricated citekey |
| An LLM transcribing document structure | Span *selection* (offsets to keep) is safe; span *transcription* is not, because a transcribed reference can be a fabricated one. [GROBID-CITATION-GRAPH.md](GROBID-CITATION-GRAPH.md) is the starting point if structural extraction is wanted |
| Image-generated figures | Non-deterministic, against the byte-identical output rule, and a raster cannot satisfy §10's two-form TikZ/ASCII contract. PaperBanana's own side-by-side shows the image route inverting a relationship, duplicating a category and drawing a bar taller than its gridline where the code route was correct |
| Installing K-Dense's scientific-agent-skills beside this project's own | Most of them ask the agent to add K-Dense's own paper to the author's references, which passes the gate as plain text. Several answer the same requests as the genre skills, with references from the web or citekeys of their own |
| Any ML dependency in the core | `bibtexparser` as sole core dependency is a design decision in `pyproject.toml`, not an accident |
| Fetching papers from arXiv or anywhere else | Admission is the reference manager's job alone ([AGENTS.md](../AGENTS.md)) |
| Copying from zotero-arxiv-daily | AGPLv3, and excluded by the project owner |
| Agent help that generates ideas, plot or an argument's structure | The co-writing study behind #1482 found planning output the least kept: 7 of the 10 least-retained instruction types were planning (§5.3) |
| Rewriting a passage in a named author's style | The same study's writers found the result shallow, "a shallow campy weird facsimile" (§7.2); learnt style from example papers already serves the need |
| An "Elaborate selection" action | It adds text with nothing behind it, which in a cited draft is the uncited claim the gate exists to stop; the bar over selected words offers Ground it instead |
| A tone control or a random-outcome mode | Asked for by fiction writers in the same study (§6.2); the house style fixes a draft's register |
| Positional `[n]` citation numbering | Upstream's scheme; reordering the passage list silently changes every citation's meaning. This project has real citekeys |
| OpenScholar's dead code paths | Its LLM reranker (`process_ranking_results`), `final_processing`, and `--use_abstract` are defined and never called; its `--norm_cite` adds a bounded `[0,1]` bonus to an unbounded cross-encoder logit |
