# 🔍 The review layer

**Webapp twin:** [Review a draft in the webapp](web/REVIEW.md).

Status: **reference.**

**Written for** you, after a draft is finished: is it good enough to hand
over? Why a review aid may never become a gate is in
[ARCHITECTURE.md](ARCHITECTURE.md#-layer-4-the-review-layer).

A dossier ([DOSSIER.md](DOSSIER.md)) is working state a *model* reloads
to keep drafting, and an unread one costs the next revision. A review
report, under `content/review/`, is evidence *you* weigh, on demand.

## 🔑 The one thing to understand first

**None of these is a gate, and none may become one.** Each produces
evidence for a human judgement, never a verdict, and each exits 0 whether
it finds something or not. The agenda and `agenda-reviser` read reports
to build a worklist, but no draft is blocked by what one says.

So **an aid that finds nothing is not a clean bill of health, and an aid
that finds something is not an accusation** ([SOUL.md](../SOUL.md)). The
aids take no lock, so any of them runs while `chitragupta corpus sync` is
rebuilding the corpus.

## 🧩 The thirteen aids

**`review provenance`: does the cited paper say this?** The gate answers
only "is this citekey real?", so a claim that drifted from its source
passes it. This report quotes, for each citation, the passage in the
cited source that best matches the claim, and its page.
[CITATION-PROVENANCE.md](CITATION-PROVENANCE.md) has the scoring.

**`review verbatim`: how much wording came along with the ideas.**
`overlap` and `locate` compare the draft, or a phrase, against *one*
source; `scan` compares the draft against **any** parsed source, so it
finds reuse from a paper the paragraph never cites. `recheck` compares a
fresh scan with a recorded one, so a repair is judged by what it
resolved. Detection runs in three tiers (exact n-gram, skip-gram,
embedding). [PLAGIARISM.md](PLAGIARISM.md) has the tiers, their limits
and their cost.

**`review coverage`: did the draft use what retrieval found?** Given the
queries, it reports which surfaced candidates were cited. An uncited
high-scorer is a source the draft skipped or a query that was too broad,
and the report deliberately does not decide which. It also lists
citekeys cited but surfaced by none of your queries, normally *not* a
gap (the skill ran other queries). Without `--query` it re-runs the
queries the draft's `retrieval.md` recorded. Each uncited candidate keeps
the queries and ranks that found it, so `review candidates` can show it
beside the section those queries belong to, and `--reject` records it in
`rejected.md` as considered and left out. Nothing here ever adds a
citation.

**`review synthesis`: how many sources is each unit standing on?** Prose
fusing two or more sources cannot be a transcription of any one, which
is the guarantee the writing standards ask for. The *unit* is the
section for a textbook chapter, the whole document for a tutorial (whose
body carries no citations by design), and the paragraph for every other
genre. The header names the unit used and where it came from.

**`review figure`: what a TikZ figure's own geometry says.** It reports
a figure that does not compile, overlapping nodes, content past the
frame, node text too long to fit, an arrowhead stranded mid-line where
one arrow is built from two `\draw`s, the edge list, and a figure file
that loads a TikZ library by hand (which renders alone but multiplies
node spacing once a second figure joins it). A picture naming no node is
reported as unmeasured, not as passed. It leaves taste to you
([TIKZ-STYLE.md](TIKZ-STYLE.md)).

It runs over a whole draft and reports 7 of the figure rule ids;
`chitragupta figure check` checks one figure file against all 36 rules
and measures every drawn node, not only named ones. Run `figure check`
on each figure as you draw it
([figure-checks/README.md](figure-checks/README.md)).

It **measures and never places**: fix a finding by changing what you
asked TikZ for, not by nudging a coordinate towards a threshold
([CLI.md](CLI.md#-chitragupta-review-figure)). `assets/tikz/` ships a
known-good starting file per layout metaphor.

**`review uncited`: which sentences rest on nothing at all.** Like
`synthesis` and `figure`, it reads no corpus, so it runs before you have
parsed anything. A finding's `id` is the id the agenda gives the same
sentence, so one id names it in both places.

**`review quotation`: is each quoted span in the source it cites?** The
only aid whose answer is binary. A quotation attributed to a source that
does not contain it is the same failure class as a fabricated citekey,
and one the gate cannot see, because the citekey *is* real. A dossier's
`quote:` is verbatim by contract, and a rendered evidence sidecar prints
it in quotation marks.

Every `quote:` in a block is checked on its own; a block with several
names each as `quote N of M`. There are three outcomes:

- **found** gives the page and how it matched. Spacing, hyphenation,
  ligatures and quote style are ignored in the comparison; numbers (with
  their decimal point and sign), operators such as `≤` and letters
  outside a-z such as `β` are not: the matched span itself must carry the
  quote's, so "15 dB when β ≤ 0.05" is not found in a source reading
  "1.5 dB when α ≥ 0.05", even when "15 dB" appears elsewhere on the page.
  `>=`, `<=` and `!=` read as `≥`, `≤` and `≠`, while `=` for `≠` is a
  change. Commas in numbers follow three rules:
  - a comma that cannot be a thousands separator is a decimal point:
    `1.5` matches a source's `1,5`, and `15` does not;
  - a comma that can only be a thousands separator is ignored:
    `1200000` matches `1,200,000`, and `1200.5` matches `1,200.5`;
  - a comma that could be either, as in `1,200`, must be copied as
    written: a quote of `1200` no longer matches a source's `1,200`, and
    is absent. That is a false alarm by design, never a misquote let
    through;
- **absent** is the finding, with the page its distinctive words
  concentrate on, so you can tell a fabrication from an edited quotation;
- **not checkable**: where the only text is `pdftotext -layout` output, a
  two-column page splices its columns and a correct quotation is not
  contiguous. This outcome is why the check stays advisory
  ([ARCHITECTURE.md](ARCHITECTURE.md)).

`quote:` is optional, so there may be nothing to check. The report's
`universe` is `no-dossier` for a draft with no dossier, `no-quotes` for
a dossier that publishes no quote the draft cites, and `checked`
otherwise. Only `checked` means a quote was looked at.

It also checks **the draft's own quotations**. A prose quotation is a
double-quoted span, or LaTeX's ``` ``...'' ```, of four or more words in
a sentence that cites at least one citekey. A block quotation counts when
its paragraph or the sentence that introduces it cites. Fewer than four
words is a scare quote or a quoted term and is skipped, and so is an
inline quotation ending in "?", read as the author's own question. A
paraphrase put in quotation marks is still checked, and comes back
absent; so does a quotation that drops a "not".

Each is matched against the parsed text of the keys its sentence cites,
with an ellipsis and square-bracketed insertions allowed; a short piece
between them must still be in the source as whole words. It is found if
any cited key contains it, absent if a checkable key lacks it, and not
checkable otherwise. One equal to a dossier `quote:` of one of its keys
is checked once, under the dossier, so one error is one finding. The
`prose_universe` is `no-prose-quotes`, `checked`, or `digest`, since a
digest's copied text is `review digest`'s to check. Each quote and
finding carries an `origin`, `dossier` or `prose`.

**`review agenda`: one ranked, deduplicated worklist.** It reads nine of
the other twelve aids (not `union`, which reads a book, nor `digest`,
whose classes mean nothing outside a digest, nor `authorship`, which only
a person reads), plus the prose check, the dossier's drift report and its
recorded-but-uncited citekeys. In its bare form it **reads, never runs, an
aid**, and names a stale or missing input in its header; `--baseline`
re-runs them, all but `reader`, and compares with a previous agenda. Every
item is either `unattended` (safe for an automated pass) or surfaced for a
person. [AGENDA.md](AGENDA.md) walks one report and owns the class table.

**`review support`: does the source entail this claim?** `provenance`
scores lexical overlap, enough to catch a citekey pointing at the wrong
paper. `support` uses an NLI entailment model, which catches a paraphrase
that subtly misstates a related paper: too reworded for a verbatim scan,
too on-topic for a lexical check. `provenance` bands its findings;
`support` publishes a bare ranked score with no bands. Retrieval already
selected these passages by similarity, which weakens the score as a
discriminator, so a band would claim a precision this corpus does not
support. It needs the `enrich` extra.

**`review union`: did assembling the book lose a source?** The only aid
that reads a *book*. `python -m chitragupta.draft unit accept` records
the citekeys each unit's prose stands on, and `book.tex` `\input`s the
units, so what can go missing with no error is a *unit*, with every
source only it stood on. The finding is located: "`02-twin-shadow` was
left out, and 33 sources went with it." The other direction is a citekey
in the assembly's **own** material (a title page, an appendix, an
included preamble file), which no acceptance record holds and the gate
cannot see, because the citekey is real.

A unit whose acceptance record no longer describes its prose (unwritten,
never accepted, or edited since) is **named as unchecked rather than
compared against**; if it was also left out, the report says both, since
the fixes differ. The appeared direction is **withheld entirely while any
unit is unchecked**, because that unit may record the citekey after all.
The report also names every non-unit file it read and every include it
could not find. An `\input` the build skips is not an include: one in a
TeX comment (`% \input{ch2}`) or between `\iffalse` and `\fi` leaves its
unit omitted, so the sources only it stood on are reported dropped.

**`review authorship`: who wrote the words, equations, code and
figures?** The only aid about authorship rather than evidence, and a
**continuous** one: a person reads it, and no agenda, baseline or loop
acts on it. It gives one row for each person and one for all agents: how
many words, displayed equations, code blocks and figures of each are in
the draft, how many each ever wrote, and the share of the draft each
holds. Every one of those counts as one. An equation, a code block and a
figure stay with whoever created them, whatever is changed in them later;
an agent's rewrite of your sentence is the agent's words. Citekeys,
comments and inline code are not counted.

It reads the record in the dossier's `authorship/` folder and writes
nothing there. The draft's changes are recorded when an agent run starts
or ends, at a Save in the webapp, a snapshot, a rollback, a carry, or an
export of a draft that already has a record. A change is an agent's only
when its run's start and end were both recorded, or when it is an
agent's rewrite you accepted in the webapp. So text of unknown origin,
such as an agent edit made outside any skill, counts as yours until you
say who wrote it with `draft dossier declare-author`
([CLI.md](CLI.md#-declaring-an-author)); a line under the table then
says how much was declared. The opposite error has one case: what you
type in another editor while a run is open counts as that run's. An
older draft's record is worked out from its snapshots the first time
something is recorded. Several people are told apart once each has set
`[author].id` in their own `config.toml`; words recorded with no name
set stay in a row named `person`
([DOSSIER.md](DOSSIER.md#-sharing-a-draft-with-a-co-author)). The
webapp's Read view can tint each author's text
([web/REVIEW.md](web/REVIEW.md#-who-wrote-what)). The rules and the file
formats are in
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md),
and the inspiration and caveats in
[INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md).

**`review reader`: can the reader on a card follow this draft?** An
agent reads the draft as that reader, or as the one the draft's own
`scope.md` describes, who has read the book's earlier chapters and knows the
words you marked, and hands over two kinds of finding: `wording` the reader
cannot follow, and a `correction` to a wrong number, count or statement.
The command checks that each quote is in the draft once and names no
paper the ledger lacks, and files them beside what other cards' readers
found. The `reader-read-through` skill starts a separate agent for the
reading, which knows nothing of the conversation that asked, and
`reader-card-writer` writes a card. Every finding is a model's judgement.
On each run it says which parts were read before the draft, its reader or an
earlier chapter changed. [PROFILES.md](PROFILES.md) goes from a card to
answering a finding, with the limits; [CLI.md](CLI.md#-chitragupta-review-reader)
has the flags and the JSON.

**`review digest`: how much of a verbatim digest is not the sources'
own words?** A digest ([VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)) is
private study text whose body is copied from the corpus, each copied run
closed by a citation. The aid finds each run in its cited source, leads
with the unsupported fraction (words of sentences that are neither
verified source text nor the drafter's own words a cited source supports,
over all words), and lists each such sentence as a `[surfaced]` item in
five classes: `unsupported-text`, `copy-mismatch`, `dangling-reference`,
`repeated-text` and `unquoted-text`. `--baseline` compares with an
earlier run. It is the digest's own worklist; the agenda never reads it.

## 🗓 Activity across every draft (`review activity`)

`python -m chitragupta.review activity` is not an aid: it files no
report, stores nothing and takes no lock. It answers the question of
someone coming back after weeks away, one row per draft:

- **last change**: the newer of the latest dated entry in the dossier's
  `revisions.md` and the draft file's own date (marked `*` when it is the
  file's);
- **step**: the current stage of the draft's genre, as [`dossier status
  --steps`](DOSSIER.md#-the-drafts-steps-dossier-status---steps) prints
  it, or *done* when every stage is;
- **gate**: pass, or how many distinct citekeys fail it, checked on the
  call;
- **agenda**: how many items the filed agenda holds, marked stale when
  the agenda is older than the draft;
- **reviews**: each filed report, and which of them are **stale**: older
  than the draft file, so they may describe text that is gone. A
  `reader` report is stale when the draft, a card or an earlier chapter
  changed since any part of it was read.

A filed `.json` records the digest of the draft its run started from, and
such a report is stale when the draft's bytes differ from it. A report with
no digest, filed by an earlier release, is judged by file modification time,
which a `git checkout` or a copied project resets. Read a stale mark as "run
this again to be sure", never as a finding.
[CLI.md](CLI.md#-chitragupta-review-activity) has the filters; `--json`
prints what the webapp's Activity screen shows.

## 🧾 What every check last found (`review results`)

`python -m chitragupta.review results <draft>` says in one sentence what
each filed report of a draft counted, and how old the report is. It is not
an aid: it runs nothing and files nothing. `--aid uncited` also lists that
check's findings. The webapp's Checks page
([web/REVIEW.md](web/REVIEW.md#-the-checks-page)) is drawn from it.

A sentence is a count and never a verdict, and it says what the report did
not look at: a tier that did not run, a source with no readable text, a list
cut at a limit. [CLI.md](CLI.md#-chitragupta-review-results) has the rest.

## 🃏 The evidence beside each sentence (`review sources`)

`python -m chitragupta.review sources <draft>` puts the findings of
`provenance` and `support` back beside the sentences: one **Source card**
per cited paper per sentence, which the webapp draws in the margin
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#sources) has what you
can do there). It is not an aid: it reads the two filed reports and the
agenda's acceptance record, scores nothing and files nothing. With no
provenance report filed it says `provenance report: missing` and shows
every citation's card as `unchecked`, so an unchecked draft reads
neither as checked nor as one that cites nothing.

A card holds:

- **the passage** `provenance` matched, with its page and its place in
  the paper (`passage [12] of 80`);
- **the wording band**, `supported`, `weak` or `no support found`, from
  `provenance`'s lexical overlap;
- **the entailment score** from the last `support` run, as a bare
  number, never labelled "entailed".

Each card has one state. `supported`, `weak` and `no support` are the
wording band. The other four take its place, in this order:

- **`unchecked`**: no provenance report is filed yet. The card has no
  band and no passage. It reads "not checked yet".
- **`edited`**: the filed provenance report does not hold this sentence,
  because it changed since. The card shows no passage until `provenance`
  runs again.
- **`accepted`**: the agenda's acceptance record holds the citation
  ([AGENDA.md](AGENDA.md#-accepting-a-citation-from-its-card)).
- **`check`**: the band is `supported`, but the entailment score is among
  the lowest of the draft's well-worded citations. "Same words, different
  claim: read the passage before trusting this citation."

**Check is a rank, not a cutoff.** It marks the `[review] check_count`
lowest scores among well-worded citations, default 5
([CONFIG.md](CONFIG.md#-review----the-source-cards-check-rank)), however
high they are: a fixed threshold such as 0.5 would band a score this
layer publishes as ranked only. Only a score computed for the sentence as
it now stands is ranked. Accepted citations stay in the rank, so
accepting one does not promote the next into `check`, and a sentence that
cites the same key twice counts once.

A card says so when a score is not the shown passage's own:

- **A different passage.** `support` picks the premise its model entails
  best, which need not be the passage `provenance` matched. The card
  names that page, "0.88 · p. 6 -- the 0.88 is for a different passage,
  on p. 6".
- **Passage not recorded.** A support report filed by an earlier version
  does not say which passage it scored. The card reads "scored passage
  not recorded: re-run review support", and the score stays out of the
  `check` rank until then.

A sentence edited since `support` last ran reads "support not run since
this sentence changed"; nothing re-runs `support` for you, because it
loads a model and takes minutes. When a new parse of the paper no longer
holds the passage, the card says it is gone rather than show another. A
source that cannot be read, or whose best match is a whole page rather
than a passage, says that too, with no score.

```bash
chitragupta review sources content/drafts/<slug>.md                 # every card, in line order
chitragupta review provenance content/drafts/<slug>.md --line 42    # the cards of the paragraph holding line 42
chitragupta draft paper <citekey> --passage <digest> --context 1    # the passage a card names
chitragupta draft paper <citekey> --page <n>                        # the page, when no passage was matched
```

Each card ends with the `draft paper` command that shows its source: with
`--passage`, the passage, marked `*`, and `N` passages either side, or
with `--page` when a whole page is all that matched. It exits 2 when a
re-parse removed the passage or the page. `review provenance --recheck` scores
only the sentences the filed report has no finding for, and any whose
filed passage the paper no longer holds, reuses the rest, and files the
report again; the webapp runs it after each save.
[CLI.md](CLI.md#-chitragupta-review-sources) has the flags and the JSON.

The webapp also opens the same evidence from the citekey itself
([web/REVIEW.md](web/REVIEW.md#-from-a-citekey-to-its-paper)).

## 🪧 The uncited sentences beside the text (`review uncited-cards`)

`python -m chitragupta.review uncited-cards <draft>` gives the findings
of `review uncited` as one **Uncited card** per sentence
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#uncited) has what you
can do with one in the webapp). It is not an aid and files nothing. It
runs the check on the saved draft, so the cards are as current as the
file, and its JSON says whether the filed `uncited` report is `current`,
`stale` or `missing`.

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

Each card also carries the `draft retrieve search` command that searches
the corpus for the sentence, or says the sentence is too long to search
(over 512 characters). Nothing is ever inserted: the choice of source is
the author's, and the gate checks whatever citekey they add.

In a genre where uncited prose is ordinary (`textbook-chapter`,
`tutorial`, `research-paper`, `digest`) there are no cards, and the
payload's `note` says so. An author's `--genre` override survives: the
cards, and the webapp's re-file after each save, reuse the genre the
filed report was read under.

```bash
chitragupta review uncited-cards content/drafts/<slug>.md         # every card, bare blocks first
chitragupta review uncited content/drafts/<slug>.md --line 42     # the cards of the paragraph holding line 42
```

[CLI.md](CLI.md#-chitragupta-review-uncited-cards) has the flags and the
JSON.

## 🪧 The flagged passages beside the text (`review verbatim-cards`)

`python -m chitragupta.review verbatim-cards <draft>` gives the findings
of `review verbatim scan` as one **Verbatim card** per flagged passage
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#verbatim) has what you
can do with one in the webapp). It is not an aid and files nothing.
[PLAGIARISM.md](PLAGIARISM.md#-verbatim-cards) says how findings become
cards, when a passage can be quoted, and what replaces the filed report.

A card says which paper and pages the passage matches, and has one kind:

- **copied**: every matched word is the source's, so the card shows the
  words once;
- **near copy**: a skip-gram match, shown as the draft's words beside the
  source's with the words that differ marked; or an exact run with a word
  changed in it, shown as the draft's words alone, since the scan keeps
  no source text for one;
- **restated**: an embedding finding, the same idea in other words, shown
  on both sides.

and one state:

- **open**: a copied or near-copied passage, or a restatement whose
  paragraph cites no paper that the passage matches;
- **cited**: a restatement whose paragraph cites one;
- **accepted**: you recorded that it stands
  ([AGENDA.md](AGENDA.md#-accepting-a-passage-from-its-card)).

A passage that is already in quotation marks and cited has no card. A
passage that several papers or several pages of one paper match is one
card, with the others listed under "the same words are in". The cards
never add a citation, and none is accepted for you: an agent that runs
`--accept` is asked about every time.

**What is current.** The copied and near-copied passages are read from
the saved text on each call, so they are as current as the file. The
restatements come from the last full run of `verbatim scan`, which embeds
the sources and takes minutes, so a save does not repeat it. A
restatement is shown only where its exact words are still in the draft.
The JSON's `restatements` counts those that no longer match, since that
run and not since the last re-file, and dates the run; a report filed
before run times were kept has no date. When the full scan has never run,
the cards say the restatement tier has not run, so that no card list
reads as "checked".

**A review digest has no cards.** Its body is copied source text by
design, so the read returns none and says so.

```bash
chitragupta review verbatim-cards content/drafts/<slug>.md                 # every card, in draft order
chitragupta review verbatim scan content/drafts/<slug>.md --line 42        # the scan, then the cards of the block holding line 42
chitragupta review verbatim scan content/drafts/<slug>.md --write --lexical   # file the quick half again, keeping filed restatements
```

Each card prints its accept command, and, where the filed report lacks
an id the command needs, the `--write --lexical` command to run first.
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
shown, and a rewrite may cite only what its section already cites. With
`--ground` it may also cite a paper the draft's `evidence.md` keeps.

**The comments are temporary.** They are kept nowhere: the agent hands
them over in a file the command deletes, and no snapshot or export holds
them. In the webapp they are cards beside the text until you discard
them, their sentence changes in a Save, or the page reloads
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
In a terminal the conversation is the only copy: say "apply 2, drop the
rest", and `draft-reviser` makes that one edit.

A rewrite you accept is your decision and the agent's wording, so [`review
authorship`](#-the-thirteen-aids) credits its new words to the agent's
run and what you type over it to you.
[CLI.md](CLI.md#-chitragupta-review-feedback) has the flags and the JSON.

### 🪄 Rewriting one passage

You can also ask for one rewrite and no critique. In the webapp, select the
words in Edit and press **Tighten**, **Clarify**, **Add citation** or an action
of your own
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-rewriting-words-you-select)).
In a terminal, ask in words, such as "tighten the second sentence of section
2": the same skill reads the action's instruction from [`draft
actions`](CLI.md#-chitragupta-draft-actions), writes one rewrite and has
`review feedback` check it. Say "again, and lead with the result" to refine
it, and "accept" to have `draft-reviser` put it in the draft.

## 📋 What every report looks like

A report mirrors the draft's path, as `content/rendered/` and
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
     content/review/<topic>/survey.reader.md       (+ .tex/.pdf, .json)
```

`union` reads a book, so its report mirrors the book's path:

```text
content/rendered/<book>/book.tex
  -> content/review/<book>/book.union.md           (+ .tex/.pdf, .json)
```

`review provenance`, `review agenda`, `review digest` and a read that
`review reader` takes in write by default; the rest print, and write only
under `--write`.

The name is the draft's stem, so `a.md` and `a.tex` in one folder **share
every report file**, and a dossier too. Each report records the draft it
is of (`draft` in the `.json`), and every reader, the agenda, the cards,
`review activity` and `dossier steps` included, treats a report filed for
the other draft as absent rather than reading it as this draft's; so do
the run times beside them. Filing a report over the other draft's is
refused (exit 1) and writes nothing, as is `dossier init`, or a coverage
`--reject`, on a draft whose stem's dossier names the other file in its
`- draft:` line. A report or dossier that names no draft is read and
replaced as before. A thesis chapter's rendered preview lives under
`content/rendered/`, which no aid files a report for, so it never meets
the refusal. Keep one draft per stem in a folder to keep both sets of
reports.

Other files sit beside them: `<stem>.accepted.json`, the acceptance
record ([AGENDA.md](AGENDA.md#-accepting-a-citation-from-its-card));
`<stem>.<aid>.run.json` for `verbatim` (its last full scan), `support`
and `coverage`, which holds how long the last filed run took, and for
`reader`, when each part was read; `<stem>.reader.lock` and
`<stem>.accepted.lock`, which hold nothing; and the
`<stem>.diff.*` files of `draft diff`
([REVIEWER-COPY.md](REVIEWER-COPY.md#-compare-two-versions)).

`docs/examples/sample-project/content/review/dt-overview/` holds the
`.md` and `.json` reports of four real drafts, from every draft-reading
aid but `figure`, `digest` and `authorship`; the `reader` one is of
[`staleness-chapter.md`](examples/sample-project/content/review/dt-overview/staleness-chapter.reader.md)
alone. Compare
[`trust-chapter.agenda.md`](examples/sample-project/content/review/dt-overview/trust-chapter.agenda.md),
a draft with nothing to repair unattended, with
[`survey.agenda.md`](examples/sample-project/content/review/dt-overview/survey.agenda.md),
whose verbatim runs give a reviser items it may act on unasked.

Every report **opens with a banner saying it is not a verdict**, because
a report found on disk months later is beyond documentation's reach, and
**carries no timestamp**, so it diffs cleanly against the next
revision's. The `.json` is the same findings as data; the `.tex` and
`.pdf` are renders of the `.md`. A render that fails (no pandoc or
LuaLaTeX, or a LaTeX error) is skipped with a warning and the run still
exits 0. A run at `--formats md`, or one whose render failed, leaves the
older render in place: it is older than the `.md`, and the webapp no
longer offers it.

**A run files its report only when it finishes.** One that fails, is
interrupted with Ctrl-C or is stopped in the webapp leaves the last report
as it was; a stopped `agenda` run keeps the checks it had already
refreshed. The files are written to a `.staging-…` folder beside the
reports and moved into place at the end.

## ⏱ What the layer costs

The layer costs zero tokens. Twelve of the thirteen aids are
deterministic Python with no model call; `support`'s NLI model, like the
embedding model of `verbatim`'s tier 3, scores rather than generates.
Those two are the only ones with a real wall-clock and memory floor, and
the rest can be run to exhaustion before anything expensive begins
([LADDERS.md](LADDERS.md)).

Across five real drafts of 1,258 to 18,061 words, a full pass took 35 to
106 s, and two aids made up nearly all of it:

- **`verbatim`** is 447 ms where its embedding tier cannot run and
  19.7-41.0 s where it can
  ([PLAGIARISM.md](PLAGIARISM.md#-what-a-scan-costs)).
- **`support`** always loads the entailment model and scores every
  *citation* (two citations of one paper are two calls), costing
  21.2-62.3 s on every draft measured. That cost tracks the number of
  quotable passages per cited source, so it moves with how finely the
  corpus was parsed. `[enrich].support_premise_topk` caps the premises
  per citation and is uncapped by default ([CONFIG.md](CONFIG.md)).

Every other aid took between 88 ms and 1.3 s, most of the smallest being
interpreter startup. `coverage` grows with the queries it re-runs.
[PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs) has the
per-aid table, the method and the caveats.

## 🚫 Three limits worth knowing

- **A clean verbatim scan is not a clean bill of health**
  ([PLAGIARISM.md](PLAGIARISM.md#-what-plagiarism-means-here-and-what-it-deliberately-doesnt)
  says what it leaves out). Read the lines naming a tier that did not
  run.
- **`coverage` is not a gap-finder.** An uncited high-scorer may be a
  source the draft should have used, or a query that was too broad.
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

> **A finding can be absent for three reasons (there was nothing to
> find, the check could not run, or the case was out of scope), and an
> aid that collapses them is lying by omission.**

"Nothing found" and "not checked" look identical in a report that prints
only findings, and the second is the one a reader would act on. So an aid
names what it did not check, and **something not measured is never
counted as a zero** in an aggregate: a zero says the check ran and found
nothing. An aggregate that cannot say what share of its inputs were
assessable should say so beside itself.

The distinction is credited to
[K-Dense-AI/scientific-agent-skills](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md),
and is the reporting-side companion to
[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-the-requirements)'s **R3**,
which forbids a continuous score from being the thing optimised.

## ➡ Where to go next

- Reading a verbatim report: [PLAGIARISM.md](PLAGIARISM.md); a
  provenance report: [CITATION-PROVENANCE.md](CITATION-PROVENANCE.md);
  an agenda: [AGENDA.md](AGENDA.md).
- Fixing what a verbatim scan found: the `agenda-reviser` skill
  ([GENRE.md](GENRE.md#-working-the-agenda-agenda-reviser)).
- The commands and their flags: [CLI.md](CLI.md).
