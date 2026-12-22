# 🔍 The review layer

**Webapp twin:** [Review a draft in the webapp](web/REVIEW.md).

Status: **reference.**

**Written for** you, after a draft is finished: someone deciding
whether it is good enough to hand over. **Assumed:**
[FEATURES.md](FEATURES.md) for where this sits among the pipeline's
features. **Not covered here:** why a review aid may never become a gate,
which is an architecture question and lives in
[ARCHITECTURE.md](ARCHITECTURE.md#-layer-4-the-review-layer); and how the
verbatim detector works internally, which is
[PLAGIARISM.md](PLAGIARISM.md#-how-the-tiers-were-chosen).

[DOSSIER.md](DOSSIER.md) documents working state a *model* reloads to
keep drafting; this page documents evidence *you* weigh before deciding
a draft is done. The two mirror the same draft path and are otherwise
unalike:

| | The dossier | A review report |
| --- | --- | --- |
| Read by | usually an LLM, resuming a run | you, once, near the end |
| Written | continuously, while drafting | on demand, after a draft exists |
| If nobody reads it | the next revision pays twice | nothing happened; it was advisory |
| Lives in | `content/dossiers/` | `content/review/` |

## 🔑 The one thing to understand first

**None of these is a gate, and none may become one.** Each produces
evidence for a human judgement, never a verdict, and each exits 0 whether
it finds something or not. The agenda and `agenda-reviser` read
reports to build a worklist, but no draft is blocked by what one says.

[SOUL.md](../SOUL.md) commits to this, and
[ARCHITECTURE.md](ARCHITECTURE.md#-layer-4-the-review-layer) argues why
decidability is not what earns a check the right to block. So **an aid
that finds nothing is not a clean bill of health, and an aid that finds
something is not an accusation.** They take no lock, so any of them runs
while `chitragupta corpus sync` is rebuilding the corpus.

## 🧩 The twelve aids

**`review provenance`: does the cited paper say this?** The gate answers
only "is this citekey real?", so a claim that drifted from its source
passes it. This report quotes, for each citation, the supporting passage
in the cited source and where it sits, making the check a two-minute
read.
[CITATION-PROVENANCE.md](CITATION-PROVENANCE.md) has the scoring.

**`review verbatim`: how much wording came along with the ideas.**
`overlap` and `locate` compare the draft against *one* cited source and
give the page a phrase is on; `scan` compares it against **any** parsed
source, so it finds reuse from a paper the paragraph never cites, and in
connective prose that cites nothing. `recheck` compares a fresh scan
with a recorded one, so a repair is judged by what it resolved.
Detection runs in three tiers (exact n-gram, skip-gram, embedding), and
the aid names any tier it could not run. The webapp shows each finding as
a card beside its passage
([the verbatim cards](#-the-flagged-passages-beside-the-text-review-verbatim-cards)).

**`review coverage`: did the draft use what retrieval found?** Given the
queries, it reports which surfaced candidates were cited. An uncited
high-scorer is a source the draft skipped or a query that was too broad,
and the report deliberately does not decide which. It also shows
citekeys cited but surfaced by none of your queries, normally *not* a
gap (the skill ran other queries). Without `--query` it re-runs the
queries the draft's `retrieval.md` recorded. Each uncited candidate keeps
the queries and ranks that found it, so `review candidates` can show it
beside the section those queries belong to, and `--reject` records it
in `rejected.md` as considered and left out. Nothing here ever adds a
citation.

**`review synthesis`: how many sources is each unit standing on?**
Prose fusing two or more sources cannot be a transcription of any one,
which is the guarantee the writing standards ask for; this makes it
observable. The *unit* is the paragraph for a survey, thesis chapter and
deep-research report, the section for a textbook chapter, and the whole
document for a tutorial (whose body carries no citations by design). The
header names the unit used and where it came from.

**`review figure`: what a TikZ figure's own geometry says.** It reports
overlapping nodes, content past the frame, node text too long to fit, an
arrowhead stranded mid-line where one arrow is built from two `\draw`s,
the edge list, and a figure file that loads a TikZ library by hand
(which renders alone but multiplies node spacing once a second figure
joins it). It checks what the compiled geometry can measure and leaves
taste to you ([TIKZ-STYLE.md](TIKZ-STYLE.md)), and says **how much of a
figure it could measure at all**: a picture naming no node is reported
as unmeasured, not as passed.

It runs over a whole draft and reports 7 of the figure rule ids;
`chitragupta figure check` checks one figure file against all 36 rules
and measures every drawn node, not only named ones. Run `figure check`
on each figure as you draw it
([figure-checks/README.md](figure-checks/README.md)).

It **measures and never places.** Its thresholds are not something to
draw towards: fix a finding by changing what you asked TikZ for, not by
nudging a coordinate. `assets/tikz/` ships a known-good starting file
per layout metaphor. [CLI.md](CLI.md#-chitragupta-review-figure) has the
boundary in full, including the one way a clean report can mislead.

**`review uncited`: which sentences rest on nothing at all.** The mirror
of `coverage`: that asks whether surfaced *candidates* were used; this
asks which *sentences* are supported by no citation. Like `synthesis`
and `figure`, it reads no corpus, so it runs before you have parsed
anything. A finding's `id` is the id the agenda gives the same sentence,
so one id names it in both places
([the uncited cards](#-the-uncited-sentences-beside-the-text-review-uncited-cards)).

**`review quotation`: is each quoted span in the source it cites?**
The only aid whose answer is binary. A dossier's `quote:` is verbatim by
contract and reaches a rendered evidence sidecar in quotation marks. A
quotation attributed to a source that does not contain it is the same
failure class as a fabricated citekey, and one the gate cannot see,
because the citekey *is* real.

Every `quote:` in a block is checked on its own; a block with several
names each as `quote N of M`. It reports three outcomes. **Found**
gives the page and how it matched.
**Absent** is the finding, with the page its distinctive words
concentrate on, so you can tell a fabrication from an edited quotation.
**Not checkable** is the honest third: where the only text is
`pdftotext -layout` output, a two-column page splices its columns and a
correct quotation is not contiguous, so the aid says it measured
nothing. That outcome is why this check stays advisory
([ARCHITECTURE.md](ARCHITECTURE.md)).

It often has nothing to check, because `quote:` is optional by design.
Its `universe` is
`no-dossier` for a draft with no dossier, `no-quotes` for a dossier
that publishes no quote the draft cites, and `checked` otherwise. Only
`checked` means a quote was looked at.

It also checks the draft's own quotations, as a second universe beside
the dossier's. A prose quotation is a double-quoted span, or LaTeX's
``` ``...'' ```, of four or more words in a sentence that cites at least
one citekey. A block quotation counts when its paragraph or the
sentence that introduces it cites. Fewer than four words is a scare
quote or a quoted term and is skipped, and so is an inline quotation
ending in "?", read as the author's own question. A paraphrase put in
quotation marks is still checked, and comes back absent. Each is
matched against the parsed text of the keys its sentence cites, with
an ellipsis and square-bracketed insertions allowed. It is found if
any cited key contains it, absent if a checkable key lacks it, and not
checkable otherwise. A quotation that drops a "not" is the case this catches. A
prose quotation equal to a dossier `quote:` of one of its keys is
checked once, under the dossier, so one error is one finding. Its
`prose_universe` is `no-prose-quotes`, `checked`, or `digest`, since
a digest's copied text is `review digest`'s to check. A draft with no
dossier is still checked for prose quotations. Each quote and finding
carries an `origin`, `dossier` or `prose`, and the report lists prose
quotations after the dossier's.

**`review agenda`: one ranked, deduplicated worklist across the eight it
reads.** It reads eight of the other eleven aids (not `union`, which
reads a book, nor `digest`, whose classes mean nothing outside a digest,
nor `authorship`, which only a person reads), plus the prose check, the
dossier's drift report and its recorded-but-uncited citekeys, and merges
them into one ordered list a person or the `agenda-reviser` skill can
work down. An aid that never ran is named as absent, not treated as
clean. In its bare form it **reads, never runs, an aid**: a stale or
missing input is named in the header. `--baseline` is the exception: it
re-runs the eight aids, then rebuilds and diffs against a previous
agenda. Every item is either `unattended` (safe for an automated pass)
or surfaced for a person, and some surfaced items can be accepted with
`--accept <id>`. [AGENDA.md](AGENDA.md) walks one report and owns the
class table.

**`review support`: does the source entail this claim?** `provenance`
scores lexical overlap, enough to catch a citekey pointing at the wrong
paper. `support` uses an NLI entailment model, which catches a
paraphrase that subtly misstates a related paper: too reworded for a
verbatim scan, too on-topic for a lexical check. `provenance` bands its
findings ("no support found" / "weak" / "supported"); `support`
publishes a bare ranked score with no bands, because retrieval already
selected these passages by similarity, weakening the discriminator as
[PLAGIARISM.md](PLAGIARISM.md#-how-the-tiers-were-chosen) records for
its tier 3, so a band would claim a precision this corpus does not
support.

**`review union`: did assembling the book lose a source?** The only aid
that reads a *book*, and the only one whose answer is pure set
arithmetic. `python -m chitragupta.draft unit accept` records the
citekeys each unit's prose stands on; `book-assembler` composes the
units, and a combining step is where a source goes missing with no error
([RAG.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/RAG.md)
catalogues why). `book.tex` `\input`s its units, whose citations stay
`\citep{key}` for one `bibtexu` pass, so what goes missing is a *unit*,
with every source only it stood on. The finding is located:
"`02-twin-shadow` was left out, and 33 sources went with it."

The other direction is the assembly's **own** material: a citekey in a
title page, an appendix or an included preamble file entered outside
every acceptance record, which the gate cannot see because the citekey
is real.

Two things it deliberately will not do. A unit whose acceptance record
no longer describes its prose (unwritten, never accepted, or edited
since) is **named as unchecked rather than compared against**, because a
stale record would report a drop that is not one; if it was also left
out, the report says both, since the fixes differ. And the appeared
direction is **withheld entirely while any unit is unchecked**, because
that unit may record the citekey after all. It also names every
non-unit file it read and every include it could not find, so a report
cannot be misread as covering prose it never opened.

**`review authorship`: who wrote the words, equations, code and
figures?** The only aid about authorship rather than evidence, and a
**continuous** one: a person reads it, and no agenda, baseline or loop
acts on it. It gives one row for each person and one for all agents: how
many words, displayed equations, code blocks and figures of each are in
the draft, how many each ever wrote, and the share of the draft each
holds. Every one of those counts as one. An equation, a code block and a
figure stay with whoever created them, whatever is changed in them later;
an agent's rewrite of your sentence is the agent's words.

It reads the record kept in the dossier's `authorship/` folder, which
grows by one entry when an agent run starts or ends, at a Save in the
webapp, a snapshot, a rollback or a carry. A change is an agent's only
when its run's start and end were both recorded, so text of unknown
origin, such as an agent edit made outside any skill, counts as yours; a
`corpus-reviser` run marks no start and counts as yours too. The
opposite error has one case: what you type in another editor while a run
is open counts as that run's. An older draft's record is worked out from
its snapshots the first time something is recorded. The report itself
writes nothing there. Citekeys, comments and inline code are not counted.
Several people are told apart once each has set `[author].id` in their
own `config.toml`; words recorded with no name set stay in a row named
`person`
([DOSSIER.md](DOSSIER.md#-sharing-a-draft-with-a-co-author)).
The webapp's Read view can tint each author's text from the same report
([web/REVIEW.md](web/REVIEW.md)). The rules and the file formats are in
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md),
and the inspiration and caveats in
[INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md).

**`review digest`: how much of a verbatim digest is not the sources'
own words?** A digest ([VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)) is
private study text, a survey whose body is copied from the corpus, each
copied run closed by a citation. The aid finds each run in its cited
source with the quotation matcher, leads with the unsupported fraction
(words of sentences that are neither verified source text nor the
drafter's own words a cited source supports, over all words), and lists
each such sentence as a `[surfaced]` item in five classes:
`unsupported-text`, `copy-mismatch`, `dangling-reference`,
`repeated-text` and `unquoted-text`. `--baseline` compares with an
earlier run. It is the digest's own worklist; the agenda never reads
it.

## 🗓 Activity across every draft (`review activity`)

`python -m chitragupta.review activity` is not an aid: it files no
report and writes nothing. It reads each draft as Draft › Steps does,
the gate included, in memory. It answers the question of someone
coming back after weeks away, one row per draft:

- **last change**: the newer of the latest dated entry in the dossier's
  `revisions.md` and the draft file's own date (marked `*` when it is the
  file's);
- **step**: where the draft stands in its genre's workflow, as Draft ›
  Steps shows it, or *done* when every step is;
- **gate**: pass, or how many distinct citekeys fail it;
- **agenda**: how many items the filed agenda holds, marked stale when
  the agenda is older than the draft;
- **reviews**: each filed report, and which of them are **stale**: older
  than the draft file, so they may describe text that is gone.

Stale compares file modification times, as Draft › Render does. A `git
checkout` or a copied project resets them, so read a stale mark as "run
this again to be sure", never as a finding. `--since YYYY-MM-DD`,
`--draft` (part of a dossier's name), `--stale` and `--limit` narrow the
rows, and `--json` prints the payload the webapp's Activity screen
shows. Nothing is stored and no lock is taken: every row is derived on
the call.

## 🃏 The evidence beside each sentence (`review sources`)

`provenance` and `support` are reports, read away from the text.
`python -m chitragupta.review sources <draft>` puts their findings back
beside the sentences: one **Source card** per citation, which the
webapp draws in the margin of Edit and Read view
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
Like `activity` it is not an aid: it reads the filed `provenance` and
`support` reports and the agenda's acceptance record, scores nothing and
files nothing. With no provenance report filed it shows no cards and
says `provenance report: missing`, so an unchecked draft never reads as
one that cites nothing.

A card holds:

- **the passage** `provenance` matched, with its page and its place in
  the paper (`passage [12] of 80`);
- **the wording band**, `supported`, `weak` or `no support found`, from
  `provenance`'s lexical overlap;
- **the entailment score** from the last `support` run, as a bare
  number. It is never labelled "entailed", for the reason `support` has
  no bands ([the twelve aids](#-the-twelve-aids)).

Each card has one state. `supported`, `weak` and `no support` are the
wording band. **`check`** is a citation whose band is `supported` but
whose entailment score is among the five lowest of the draft's
well-worded citations (`[review] check_count`): the same words,
perhaps a different claim, the one case only entailment catches. The
card then says "Same words, different claim: read the passage before
trusting this citation." **`edited`** is a
sentence the filed provenance report does not hold, because it changed
since; such a card shows no passage until `provenance` runs again.
**`accepted`** is a citation the agenda's acceptance record holds
([AGENDA.md](AGENDA.md#-accepting-a-citation-from-its-card)).

**Check is a rank, not a cutoff.** A fixed threshold such as 0.5 would
band a score this layer publishes as ranked, never banded, because
retrieval already chose these passages by similarity. So `check` marks
the `[review] check_count` lowest scores among well-worded citations,
default 5 ([CONFIG.md](CONFIG.md#-review----the-source-cards-check-rank)),
however high they are. Only a score computed for the sentence as it
now stands is ranked. Accepted citations stay in the rank, so accepting
one does not promote the next into `check`, and a sentence that cites
the same key twice counts once.

Two cases keep a score from being shown as the passage's own:

- **A different passage.** `support` picks the premise its model
  entails best, which need not be the passage `provenance` matched. The
  card then says so and names its page, "0.88 · p. 6 -- the 0.88 is
  for a different passage, on p. 6", and the webapp links to it.
- **Passage not recorded.** A support report filed by an earlier
  version does not say which passage it scored. The card shows the
  score with "scored passage not recorded: re-run review support", and
  the score stays out of the `check` rank until `support` runs again.

A sentence edited since `support` last ran reads "support not run since
this sentence changed"; nothing re-runs `support` for you, because it
loads a model and takes minutes. A paper parsed again since `provenance`
matched it may no longer hold the passage: the card says the passage is
gone rather than show another one. A source that cannot be read, or
whose best match is a whole page rather than a passage, says that too,
with no score.

From the terminal, three commands give the same evidence:

```bash
chitragupta review sources content/drafts/<slug>.md                 # every card, in line order
chitragupta review provenance content/drafts/<slug>.md --line 42     # one line's cards
chitragupta draft paper <citekey> --passage <digest> --context 1    # the passage a card names
```

`review provenance --line N` runs the report as usual, then prints the
cards of every citation in the paragraph (block) that holds line `N`,
each ending with the `draft paper --passage` command that shows its
source. `draft paper --passage DIGEST
--context N` prints that passage and `N` passages either side, the
matched one marked `*`, and exits 2 when a re-parse removed it.
`review provenance --recheck` scores the sentences the filed report
has no finding for, and any whose filed passage the paper no longer
holds, reuses the rest, and files the report again;
the webapp runs it after each save. [CLI.md](CLI.md#-chitragupta-review-sources)
has the flags and the JSON.

## 🪧 The uncited sentences beside the text (`review uncited-cards`)

`review uncited` is a report. `python -m chitragupta.review
uncited-cards <draft>` gives the same findings as one **Uncited card**
per sentence, which the webapp draws beside it in Edit and Read view
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
Like `sources` it is not an aid and files nothing. It runs the aid on the
saved draft, so the cards are as current as the file, and says whether
the filed `uncited` report is `current`, `stale` or `missing`.

A card holds the sentence, its line and section (or "before the first
heading"), and one state:

- **bare**: the sentence's paragraph cites nothing;
- **in a citing block**: the paragraph cites something, but not this
  sentence;
- **accepted**: the agenda's acceptance record holds its id.

The id is the agenda's `uncited-claim` id for the sentence
([AGENDA.md](AGENDA.md#-accepting-a-sentence-from-its-card)). Two
identical uncited sentences in one section share it, as they do in the
agenda, so accepting one accepts both.

Each card also carries the command that searches the corpus for the
sentence (`draft retrieve search`), or says the sentence is too long to
search. The webapp's **Find a source** runs that search and lists each
passage with its paper, page and snippet. **Copy citation** copies
`[@key]`, or `\citep{key}` in a LaTeX draft. Nothing is inserted into
the draft, since the choice of source is the author's: the draft gains a
citekey only when the author types or pastes it, and the gate still
checks it.

In a genre where uncited prose is ordinary (`textbook-chapter`,
`tutorial`, `research-paper`, `digest`), there are no cards, and the
payload's `note` says so. An author's `--genre` override survives: the
webapp's re-file after each save reuses the genre the filed report was
read under.

```bash
chitragupta review uncited-cards content/drafts/<slug>.md          # every card, bare blocks first
chitragupta review uncited content/drafts/<slug>.md --line 42      # the cards of the paragraph holding line 42
```

[CLI.md](CLI.md#-chitragupta-review-uncited-cards) has the flags and the
JSON.

## 🪧 The flagged passages beside the text (`review verbatim-cards`)

`review verbatim scan` is a report read away from the text.
`python -m chitragupta.review verbatim-cards <draft>` gives its findings
as one **Verbatim card** per flagged passage, which the webapp draws
beside it in Edit and Read view
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
Like `sources` and `uncited-cards` it is not an aid and files nothing.
[PLAGIARISM.md](PLAGIARISM.md#-verbatim-cards) says how the cards are
read and joined.

A card puts the draft's words beside the source's, with the words that
differ marked, and says which paper and pages. It has one kind:

- **copied**: every matched word is the source's, so the card shows the
  words once;
- **near copy**: a skip-gram match, or an exact run with a word changed
  in it, so some words of the passage are not the source's;
- **restated**: an embedding finding, the same idea in other words.

and one state:

- **open**: a copied or near-copied passage, or a restatement whose
  paragraph does not cite the paper;
- **cited**: a restatement whose paragraph cites the paper it matches;
- **accepted**: you recorded that it stands.

A passage that is already in quotation marks and cited is never shown. A
passage that several papers or several pages of one paper match is one
card, with the others listed under "the same words are in". The webapp's
filters are **Open**, which is the default, **Cited**, which adds the
cited restatements, and **Done**, which holds the accepted ones.

A card offers:

- **Quote it** puts the passage in quotation marks in the editor. It is
  offered only for a copied passage whose paragraph cites the paper
  shown, and only where the words read the same in the paper's own text.
  A near copy has words the source does not, so quoting it would
  misquote. Where it is not offered the card says "Add the citation
  first" or "Already in quotation marks", and says nothing where the
  words do not read the same in the paper. Nothing is saved until you
  save, and nothing is inserted but the marks.
- **See source** opens the paper on the passage that holds the words, as
  a Source card does, and on the whole paper where no passage does.
- **Accept** records that the passage stands, with `review agenda
  --accept` ([AGENDA.md](AGENDA.md#-accepting-a-passage-from-its-card)).
  **Undo** shows for a few seconds, and **Unaccept** under Done takes it
  back. A new paper that matches an accepted passage brings the card
  back, and so does a change to the words or to the section heading.
- **Rephrase** selects the passage in the editor.

The cards never add a citation, and no card is accepted for you: an agent
that runs `--accept` is asked about every time.

**What is current.** The copied and near-copied passages are read from
the saved text after each save, so they are as current as the file. The
restatements come from the last full run of `verbatim scan`, which
embeds the sources and takes minutes, so a save does not repeat it. A
restatement is shown only where its exact words are still in the draft,
and the report line says how many no longer match, counted since that
run even when an Accept has filed the report again. The webapp's **Run
verbatim...** runs the full scan after asking, with the time the last run
took. The status line reads "Verbatim 2 d" for the age of that run, and
"Verbatim: age unknown" for a report with no recorded run time, such
as one filed before run times were kept.
When the full scan has never run, it reads "Verbatim none" and the
report says the restatement tier has not run, so no card list reads as
"checked".

**A review digest has no cards.** Its body is copied source text by
design, so the read returns none and says so.

```bash
chitragupta review verbatim-cards content/drafts/<slug>.md                 # every card, in draft order
chitragupta review verbatim scan content/drafts/<slug>.md --line 42        # the scan, then the cards of the block holding line 42
chitragupta review verbatim scan content/drafts/<slug>.md --write --lexical   # file the quick half again, keeping filed restatements
```

Each card prints its accept command, and, where the filed report lacks
an id the command needs, the `--write --lexical` command to run first.
`--lexical`, a webapp Accept that needs it, and **Run verbatim...**
replace the filed report, which `verbatim recheck` and `critique.md`
read as their "before": copy it first to compare against it.
[CLI.md](CLI.md#-chitragupta-review-verbatim-cards) has the flags and
the JSON.

## 💬 Feedback on one section (`review feedback`)

The aids above ask whether a draft is honest about its sources. None says
whether a section works for its reader. For that, ask an agent for
feedback on one section: the `section-feedback` skill reads the dossier's
recorded reader, then writes questions, notes and suggested rewrites,
each tied to a sentence. You can say what it should look for, such as
"is the argument clear to a second-year student?".

`python -m chitragupta.review feedback <draft>` checks those comments and
prints them. It is not an aid, files no report and is never on the
agenda. A comment that names a citekey the ledger does not hold is never
shown, and a rewrite may cite only what its section already cites.

**The comments are temporary.** They are kept nowhere: the agent hands
them over in a file the command deletes, and no snapshot or export holds
them. In the webapp they are cards beside the text until you discard
them, their sentence changes in a Save, or the page reloads
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
In a terminal the conversation is the only copy: say "apply 2, drop the
rest", and `draft-reviser` makes that one edit.

A rewrite you accept is your decision and the agent's wording, so [`review
authorship`](#-the-twelve-aids) credits its new words to the agent's
run and what you type over it to you.
[CLI.md](CLI.md#-chitragupta-review-feedback) has the flags and the JSON.

## 📋 What every report looks like

One output contract mirrors the draft's path, as `content/rendered/` and
`content/dossiers/` do:

```text
content/drafts/<topic>/survey.md
  -> content/review/<topic>/survey.provenance.md   (+ .tex/.pdf, .json)
     content/review/<topic>/survey.verbatim.md     (+ .tex/.pdf, .json)
     content/review/<topic>/survey.coverage.md     (+ .tex/.pdf, .json)
     content/review/<topic>/survey.synthesis.md    (+ .tex/.pdf, .json)
     content/review/<topic>/survey.figure.md       (+ .tex/.pdf, .json)
     content/review/<topic>/survey.uncited.md      (+ .tex/.pdf, .json)
     content/review/<topic>/survey.quotation.md    (+ .tex/.pdf, .json)
     content/review/<topic>/survey.agenda.md       (+ .tex/.pdf, .json)
     content/review/<topic>/survey.support.md      (+ .tex/.pdf, .json)
     content/review/<topic>/survey.digest.md       (+ .tex/.pdf, .json)
     content/review/<topic>/survey.authorship.md   (+ .tex/.pdf, .json)
```

`union` reads a book, so its report mirrors the book's path:

```text
content/rendered/<book>/book.tex
  -> content/review/<book>/book.union.md           (+ .tex/.pdf, .json)
```

`review provenance`, `review agenda` and `review digest` write by
default; the rest print, and write only under `--write`.

`docs/examples/sample-project/content/review/dt-overview/` holds every
draft-reading aid's `.md` and `.json` for four real drafts (no `figure`
or `digest`: the samples have no TikZ figure and no digest). Compare
[`trust-chapter.agenda.md`](examples/sample-project/content/review/dt-overview/trust-chapter.agenda.md),
a draft that mostly passes, with
[`survey.agenda.md`](examples/sample-project/content/review/dt-overview/survey.agenda.md),
whose verbatim runs give a reviser items it may act on unasked.

Every report **opens with a banner saying it is not a verdict**, because
a report found on disk months later is beyond documentation's reach, and
**carries no timestamp**, so it diffs cleanly against the next
revision's. The `.json` beside it is the same findings as data, a
sibling of the report rather than a render; `.tex`/`.pdf` are another
document. A render that fails (no pandoc or LuaLaTeX, or a LaTeX error)
is skipped with a warning and the run still exits 0. The earlier run's
file in that format is deleted, so a `.pdf` beside a report is always
from the same run.

## ⏱ What the layer costs

The layer costs zero tokens, always. Eleven of the twelve aids are
deterministic Python with no model call. `support`'s NLI model scores
rather than generates, so it has no token cost either, but it is the
only aid besides `verbatim`'s tier 3 with a real wall-clock and memory
floor. That is what makes [LADDERS.md](LADDERS.md)'s first rung free to
run to exhaustion before anything expensive begins.

Across five real drafts of 1,258 to 18,061 words, a full pass took 35 to
106 s, and two aids made up nearly all of it:

- **`verbatim`** is 447 ms where its embedding tier cannot run and
  19.7-41.0 s where it can, depending on whether the dossier, Docling
  sidecars, ledger and enrichment layer are present, not on the draft.
  It and `provenance` fetch each source once, so they cost roughly
  **1.0-1.5 s per distinct citekey**.
- **`support`** always loads the entailment model and scores every
  *citation* (two citations of one paper are two calls), costing
  21.2-62.3 s on every draft measured. That cost tracks the number of
  quotable passages per cited source, so it moves with how finely the
  corpus was parsed. `[enrich].support_premise_topk` caps the premises
  per citation and is uncapped by default ([CONFIG.md](CONFIG.md)).

Every other aid took between 88 ms and 1.3 s, most of the smallest being
interpreter startup. [PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs)
has the per-aid table, the method and the caveats.

## 🚫 Three limits worth knowing

- **A clean verbatim scan is not a clean bill of health.** Detection runs
  in three tiers, and the third needs the optional enrichment layer. A
  scan names any tier it could not run instead of silently reporting
  less, so read that line ([PLAGIARISM.md](PLAGIARISM.md)).
- **`coverage` is not a gap-finder.** An uncited high-scorer may be a
  source the draft should have used, or a query that was too broad. The
  report deliberately declines to decide which.
- **`support`'s score is downstream of retrieval, and retrieval is the
  weaker link.** A human read of the 20 lowest-scored of 71 citations
  across four real drafts found the dominant failure was the
  passage-matching step handing the scorer the wrong passage from a
  relevant paper (a single index term, a bibliography entry), not the
  source failing to support the claim. Where the passage was right, the
  score separated cleanly (0.96-0.99 for genuine support). This is a
  qualitative read, not a precision number. Read a low score as "the
  matched passage doesn't say this" first, and "the source doesn't say
  this" only after checking the passage yourself.

## 🕳 The distinction all three limits are instances of

The three are one caveat, stated once as a rule the next aid should be
built to:

> **A finding can be absent for three reasons (there was nothing to
> find, the check could not run, or the case was out of scope), and an
> aid that collapses them is lying by omission.**

"Nothing found" and "not checked" look identical in any report that
prints only findings, and the second is the one a reader would act on.
This is why a verbatim scan names the tier it skipped, why `coverage`
declines to say which kind of gap it found, and why `support` reports a
score beside the passage it scored rather than alone.

**Where an aid publishes an aggregate, the same rule binds harder:
something not measured is never counted as a zero.** A zero says the
check ran and found nothing; averaging in an unmeasured item as zero
yields a number that is partly evidence of a missing dependency. An
aggregate that cannot say what share of its inputs were assessable
should say so beside itself.

Separating *rated* from *missing* from *not applicable* is credited to
[K-Dense-AI/scientific-agent-skills](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md).
It is the reporting-side companion to
[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md)'s **R3**, which forbids a
continuous score from being the thing optimised: if a number is
published, publish what it could not see next to it.

## ➡ Where to go next

- Reading a verbatim report: [PLAGIARISM.md](PLAGIARISM.md); how the
  detector works: [PLAGIARISM.md](PLAGIARISM.md#-how-the-tiers-were-chosen).
- Reading a provenance report:
  [CITATION-PROVENANCE.md](CITATION-PROVENANCE.md).
- Fixing what a verbatim scan found: the `agenda-reviser` skill
  ([GENRE.md](GENRE.md#-working-the-agenda-agenda-reviser)).
- The commands and their flags: [CLI.md](CLI.md).
- What the layer costs, in full:
  [PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs).
