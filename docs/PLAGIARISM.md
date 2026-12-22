# 🔍 Plagiarism / verbatim-reuse detection

**Webapp twin:** [Review a draft in the webapp](web/REVIEW.md).

Status: **implemented.**

Three detection tiers are built. The second and third are advisory
only.

**Written for** someone deciding whether the verbatim `overlap` and
`scan` checks are enough review before presenting a draft, or
tuning `--min-run`/`--gap`, or choosing `[parser].backend`. **Assumed:**
a synced corpus (`python -m chitragupta.corpus sync`) and a citekey-verified draft
(`python -m chitragupta.draft gate`).

**Not covered here, deliberately:**

- **How to invoke the tools day to day.** [CLI.md](CLI.md) covers that:
  the flags, the JSON payload's fields, the exit codes.
- **How the detection works, and what was measured.** That is
  [How the tiers were chosen](#-how-the-tiers-were-chosen), at the end
  of this page. You do not need it to read a report; you need it to
  change one.

Findings come from three detectors, and every finding names the one that
produced it:

- **exact** is a verbatim word-run.
- **skip-gram** is a tolerant stemmed match. It also catches a passage
  with a handful of words substituted.
- **embedding** matches meaning rather than wording. It is the only one
  that sees a genuine restatement.

That third tier is also the narrowest. It runs only where the optional
enrichment layer, the Docling passage sidecars, a synced ledger and the
draft's own dossier are all present, and it compares a section only against the
sources that section already cites.

A finding whose two sides differ shows both, marked up. `skip-gram` and
`embedding` findings print a `Draft:` block and a `Source:` block,
because on those tiers the two are by construction *not* the same
wording: had they been, the exact tier would have caught it and the
other would have stood aside. `exact` shows one unmarked block, since
there is no second side to show.

Within the two blocks, the markup says which words did what:

| Markup | Means |
| --- | --- |
| **Bold**, either side | a word that side has and the other does not (substituted, or added by the draft) |
| *Italic*, source side | a word the source has that the draft dropped |
| unmarked | the wording the two share (the overlap) |

The overlap is left bare on purpose. On a marked-up finding it is the
only unmarked text on the line, so the eye finds it first; collating two
paragraphs to find a swapped word is work a reader will do carefully
twice and then stop doing.

The comparison behind the markup runs on normalized words on both
sides, while the markup itself lands on the real ones. The source
therefore keeps its own casing, apostrophes and hyphens on the page, and
a difference in any of those is never reported as a substitution.
Diffing the normalized draft against the raw source directly would mark
nearly every word (`Configuration` against `configuration`,
`machine's DT` against `machine s dt`), which looks convincing and means
nothing.

An `embedding` finding's word count says `aligned`, not `matched`: the
number is the width of the aligned sentences, not a count of words the
two sides share, so a long `aligned` count beside a low `score` is a weak
alignment over a long sentence rather than a long lift.

The markup uses emphasis and strong emphasis and nothing else.
`~~strikeout~~` would be the obvious mark for a dropped word, but it is
unusable here: pandoc compiles it to `\st{}`, which needs `soul.sty`. A
TeX install carrying neither that nor `ulem` is not exotic, and on one
the PDF is skipped with only a warning while the report's other three
formats write normally.

The markup is Markdown-only. The terminal form of a scan prints the same
two passages, labelled and unmarked: `chitragupta` emits no ANSI anywhere,
and `**`/`*` in a shell are noise rather than emphasis.

This is the one **tier set** in this project whose options
are not mutually exclusive
([ARCHITECTURE.md](ARCHITECTURE.md#-ladders-and-tiers)): nobody picks one,
every available tier runs, and the findings are unioned. A tier that
could not run says so, by name, in every form of the report.

## 🏷 What "plagiarism" means here, and what it deliberately doesn't

This pipeline draws citekeys from a synced bibliography and gates on them
(`chitragupta/core/draft/citation_gate.py`): a draft cannot cite a source that
isn't real. That answers "is every citation genuine" and says nothing about
"does the wording around a citation belong to whoever it credits, or to someone
else". `chitragupta/core/review/verbatim_check/`'s `overlap` and `scan` modes
answer the second question mechanically, over what is currently checked:
verbatim word n-grams (tier 1), stemmed skip-grams (tier 2) and, where the
`enrich` group is installed, embedding similarity (tier 3).

The deterministic tiers catch verbatim and light-paraphrase reuse only.
Tier 2's stemmed skip-grams (`chitragupta/core/overlap_skipgram.py`) catch a
synonym swapped every few words, or an inflection changed. Genuine
restatement in new sentence structure (the same claim, said differently)
is invisible to both deterministic tiers by construction.

That gap matters here because the drafts this pipeline produces are
LLM-written, and literal paraphrase is an LLM's default failure mode
when it drifts too close to a source.

Treat a clean `scan` as "no exact or near-exact copying, no word-swapped
paraphrase, and (where tier 3 ran) no close restatement of a source a
section's dossier records", and never as "no borrowed wording found".

A clean `scan` reports what the tooling could see. It does not say what
is acceptable to publish, and it is no license to leave borrowed wording
in place because a tier didn't catch it: copying a source's wording into
a draft without quoting it is still that, whether or not it slipped past
three detectors.

Tier 3 below closes the restatement gap, but only within each section's
own recorded citekeys, and only where the optional stack it needs is
installed. A lift from a source a section never cited remains tiers 1 and
2's business alone.

That is this tier set's characteristic failure. It is why `scan` names
both what did not run at all and what ran against only part of what a
draft cites (a heading renamed since the dossier's `sections.md` was
last written, or a cited source the corpus grew since `enrich` last
embedded it), with the reason, in both its printed and written forms and
as `tiers_not_run` in the JSON payload. An unbuilt, unavailable or
partially-covering tier does not otherwise announce itself, so a thin
result and a thorough one look identical.

## ⚖ The two tools, and when each is right

| | `overlap` | `scan` |
| --- | --- | --- |
| Compares against | One citekey's own source, in paragraphs citing it | The whole corpus, against the whole draft |
| Sees an uncited source's wording? | No; structurally cannot, by design | Yes |
| Sees connective prose citing nothing? | No | Yes |
| Typical use | Quick check on one citation while drafting | Full-draft pass before presenting |
| Cost | Sub-second, even cold | **447 ms where tier 3 cannot run; 19.7--41.0 s where it can**, since it embeds each shortlisted source's sentences. Measured 2026-08-27 across five drafts on a 642-document corpus; see [What a scan costs](#-what-a-scan-costs) below, and [PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs) for the method |

### ⏱ What a scan costs

A scan costs zero tokens. Every tier is deterministic Python, so the
cost is wall-clock time and memory only.

Whether tier 3 can run decides the rest. It needs the `enrich` group,
`content/chroma/`, the Docling sidecars, the draft's own dossier and a
synced ledger, all five. Without any one of them a full-draft `scan` is
447 ms. With all of them it is 19.7--41.0 s, a 44--86x difference that
has nothing to do with the draft.

Where tier 3 runs, estimate the cost from citekeys, not words. Measured
2026-08-27:

| Draft | Distinct citekeys | `scan` |
| ---: | ---: | ---: |
| 1,258 words, no dossier | 11 | 447 ms |
| 2,448 words, no dossier | 33 | 474 ms |
| 5,723 words, dossier | 13 | 19.7 s |
| 10,003 words, dossier | 40 | 41.0 s |
| 18,061 words, dossier | 28 | 35.7 s |

The 18,061-word chapter scans faster than the 10,003-word one, because
it cites twelve fewer sources. Tier 3 embeds each cited source once per
scanned draft, so the cost is roughly 1.0--1.5 s per distinct citekey.

A scan with tier 3 peaks at about 1.5 GB of RAM (2.4--3.1 GB on the
2026-12-20 runs in [PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs),
which used a 57,560-chunk corpus and a GPU embedder; each cited source's
cached vectors add about 0.5 MB), against 23--73 MB for
every other review aid, which matters when running it beside anything
else.

Re-scanning is not free. Tiers 1 and 2 are cached and sub-second
after the first run, but tier 3 is deliberately not cached at all
([why](#-where-this-sits-in-a-bigger-plan)).
Three consecutive scans of an unchanged draft measured 20,172 /
20,141 / 20,340 ms. **Anything that re-scans in a loop pays this every
time**, and that is the figure to plan a repair loop against.

Two written scan reports to read alongside this page, both real
whole-draft scans over the sample corpus, banner and tier report
included:
[`survey.verbatim.md`](examples/sample-project/content/review/dt-overview/survey.verbatim.md)
is the draft that quotes its sources, so its runs are found and each
names the tier that found it, and
[`trust-chapter.verbatim.md`](examples/sample-project/content/review/dt-overview/trust-chapter.verbatim.md)
is the other outcome: nothing found, by every tier that ran. Read the
second one's tier list before its result: reading them in that order
shows the "a clean run is not a clean bill of health" rule below in
practice.

## ⚖ Advisory, never blocking

Both belong to the review layer, so both are advisory and neither
blocks; [REVIEW.md](REVIEW.md) has what that guarantees, and what it
does not. One detail is specific to these two: a malformed invocation (a
bad flag, a missing argument) exits 2. That is ordinary CLI-usage error
handling, not a verdict on the draft.

Whether long verbatim runs should gate was measured and declined: no
span-length threshold separated real reuse from correctly quoted,
correctly attributed passages
([REQUIREMENTS.md §5.1](https://github.com/prasadtalasila/chitragupta/blob/main/docs/REQUIREMENTS.md#-51-current-position)).

## ⚙ How it works

Both modes compare the draft against a **fingerprint** of each source:
its text reduced to hashed, overlapping word n-grams, cached under
`content/overlap/` and rebuilt only when the source changes. That is
enough to read the rest of this page; the scheme itself is in
[Fingerprinting](#-fingerprinting-word-n-grams-hashed-deterministically).

### ⌨ `overlap`: one citekey, exact-match runs

For one citekey, builds a `{gram_hash: page}` map from that document's
fingerprint and slides the draft's own paragraphs (that cite the
citekey) across it, reporting maximal verbatim runs of `n` or more words
in an unbroken match. It is fast because it never looks past the one
source named.

### ⌨ `scan`: the whole draft against the whole corpus

Normalizes the entire draft once, masking code fences and inline code the
same way `chitragupta/core/draft/citation_gate.py` does, and masking the generated
References section so a source's own title page never reads as "overlap
with itself". Then, for every draft position, it looks up every posting
for that position's gram hash across every parsed document, including
those the surrounding paragraph does not cite.

`--write` also files the findings as
`content/review/<topic>/<stem>.verbatim.md`, beside the same draft's
provenance and coverage reports. Printing stays the default, since the
usual use is a question asked and answered in one sitting. The written
report opens with a banner saying it is not a verdict and repeats the
"not a clean bill of health" caveat above, so a file found on disk months
later cannot be read as a clearance. It carries no timestamp, so two runs
over an unchanged draft and corpus diff to nothing.

`--json` prints the same findings as data instead of as text, and
`--write` files them as the report's `.json` sibling. Both carry the same
not-a-verdict notice and the same absence of a timestamp.

Each payload finding also carries `severity`: the same
`long`/`short`/`quoted` bucket the written report groups by, derived the
same way. A programmatic consumer (the remediation loop below)
therefore reads the same severity a human reviewer sees,
without regex-parsing the printed lines or recomputing the threshold.

It also carries `id`, a position-free name for the finding, and four
fields that locate it in the draft as written. One of those is easy to
misread: `start` is a word offset into the normalised stream, not a
position in the draft file, and the locators are what to use instead. All
of them are in [CLI.md](CLI.md#-chitragupta-review-verbatim).

Matches are grouped by `(citekey, diagonal)`, where `diagonal =
source_position - draft_position`. That `source_position` is a *global*
token position in the source document, not reset at each page break
(`chitragupta/core/overlap_index.py`).

Two matches on the same diagonal are "in step" with each other even with
non-matching words between them. So a **gap-tolerant merge** collapses
same-diagonal hits within `--gap` non-matching words (default 1) into one
run, whether or not a source page break falls inside it. It is the same
idea as seed-and-extend alignment in the plagiarism-detection
literature. A single edited word inside an otherwise-verbatim passage
therefore reports as one finding instead of two truncated ones, which
matters because a single-word edit is what an LLM's light editing of a
lifted passage tends to look like.

The same merge recovers a lift that a source page break would otherwise
have split, including a remainder shorter than `--min-run` stranded
alone on one side of the break.

Each finding reports five things:

- **The run's total span and its matched-word count**, so a gapped run is
  distinguishable from a pure one.
- **The citekey and page range.** `page`/`end_page` are the lowest and
  highest page an n-gram in the run actually *starts* on. They are equal
  for an ordinary single-page run, and `end_page > page` for one spanning
  a source page break.
- **Whether the containing paragraph cites that source**, shown as
  `UNCITED SOURCE` if it does not.
- **Whether the run touches quote delimiters**: straight or curly
  double quotes, a LaTeX ` ``...'' ` pair in a `.tex` draft, or a
  Markdown blockquote line. This is a deterministic bit, not a severity
  judgment.

  Two things bound how far a quoted span may reach, so that a single
  stray delimiter cannot demote real findings into this bucket. A double
  quote straight after a digit is an inch or
  second mark (`a 6" pipe`) and does not open a span; and no span may
  cross a blank line, so an unclosed quotation costs at most its own
  paragraph rather than running on to the *opening* mark of the next
  real quotation. Mixed delimiters are still tolerated, since a
  half-applied smart-quote pass produces exactly that.

  In a `.tex` draft the scan reads two backticks and two apostrophes as
  a quotation, again never across a blank line. A LaTeX draft is also
  masked as LaTeX, so a backtick pair no longer blanks the words between
  two opening quotes as if it were Markdown inline code. The scan reads
  more of such a draft than it did, so a finding there can appear, merge
  differently or change whether it cites its source. A Markdown draft is
  read as before.
- **`tier`**, naming the detector that produced it.

The page range does not run the other way. A remainder shorter than the
index's own n-gram size has no gram starting on its page, so `scan`
recovers it into the run's word content without moving `end_page`.

`quoted` reads as overlap, not containment, and the difference is not
cosmetic. A matched run is wider than
the quotation that evidences it and routinely opens a word or two before
the opening mark, in the draft's own framing prose. A containment rule
would report `quoted: false` on correctly quoted, correctly credited
passages, which is precisely the material the flag exists to let a
reader skip. Four hand-labelled `attributed-quotation` findings across
tiers 1 and 2 have that shape, two of them with the quoted words a
minority of the span, so a majority-of-span rule does not reach them
either.

## ⚠ Severity buckets, and the boilerplate allowlist

Two mechanisms, both aimed at a tolerable false-positive rate.

Severity buckets appear in the written report only. stdout stays
longest-first, unchanged: it is read once, in a terminal, mid-review.

`--write`'s Markdown report instead groups findings
**most-damning-first**, into three sections: *long* verbatim runs,
*short* ones, and *quoted* ones. `LONG_RUN_WORDS`, currently 15 words, is
the boundary.

A run demotes to the low-priority *quoted* group only when it is both
touching quote delimiters and citing the source it matched. A quoted run
from a source the paragraph does *not* cite is still the finding
`overlap` structurally cannot make. It is grouped by length like any
other uncited run, rather than buried under `quoted` for sitting in quote
marks.

`--limit` truncates the longest-first list *before* grouping, so a capped
report can show only the `long` section with `short`/`quoted` empty or
absent. The report says so when `--limit` is set, rather than letting an
empty section read as "none exist."

### 🔒 The boilerplate allowlist

Every corpus accumulates boilerplate a verbatim scan will always flag
and a reviewer will always wave through: a standard's own name, an
acronym expansion, a field's fixed defined-term sentence, a dataset's
boilerplate methodology paragraph. Re-reviewing the same non-finding in
every draft is friction with no signal in it.

`scan` reads `content/verbatim_allowlist.toml` if present. Like
`config.toml` it is **per-host, gitignored data**: never committed,
never shared across clones. Its absence on a fresh clone is the normal
state (no suppressions configured), not an error. The file has four
categories, which exist purely so whoever edits it can record *why*
something is allowlisted; all four feed the same suppression mechanism:

```toml
# content/verbatim_allowlist.toml -- per-host, gitignored.
acronyms = [
    "IoT",
]
phrases = [
    "software defined networking",
]
definitions = [
    "A digital twin is a virtual representation of a physical asset that is kept synchronized with it.",
]
paragraphs = [
    """
    This dataset was collected in accordance with the methodology
    described in ISO/IEC 25010, using a stratified sampling approach
    across three sites.
    """,
]
```

Suppression is mask-and-remeasure, not exact-match. `scan` cannot drop a
finding whose text equals an allowlisted phrase. The gap-tolerant merge
above means the same boilerplate phrase produces a different-length
fragment depending on what non-matching prose sits next to it, so exact
equality would rarely fire twice. It could never touch the common real
case at all: a short standard's name sitting *inside* a much longer,
otherwise-unexplained lift. Instead, every word in a finding covered by
a contiguous allowlisted phrase is masked out, and the finding is
dropped only if what's *left* would no longer clear `--min-run` on its
own. A 40-word lift that happens to contain a 3-word defined term still
shows up; the allowlist only excuses a finding with nothing left once
boilerplate is discounted.

A present-but-malformed allowlist file (bad TOML, or a category that
isn't a list of strings) is a usage error, and `scan` exits 2 instead of
falling back silently to "no suppressions". A policy file that silently
stopped working surfaces months later as "why did this stop
suppressing", not as a clean scan.

The written report records the allowlist's path and how many findings it
suppressed, as a header line. The allowlist is per-host config rather
than a flag, so it is not part of the recorded, re-runnable command. A
report has to say what it consulted, or "what was waved through" stops
being visible from the report's own side.

### 🎭 What the scan masks before it measures

Four kinds of text are blanked or discounted before a run is measured,
because rewording them cannot repair anything (#1187):

- **LaTeX cites.** In a `.tex` draft, `\cite…{key}` commands are blanked
  the way a Markdown `[@key]` marker is, so the key is not read as words
  and a run that cites its source is seen to cite it.
- **Bare citekeys.** A token equal to a corpus citekey is blanked, so a
  reference-list line or a prose mention cannot form a run.
- **Declared terms.** Every phrase in `content/style_exceptions.toml`'s
  `terms`, and every acronym expansion in the vocabulary, is masked like
  an allowlist phrase: a run must clear `--min-run` words *beyond* those
  names. The scan is slightly less sensitive around such words, which
  was accepted.
- **Names are surfaced, not suppressed.** A finding carries
  `"names": true` when at least two content words remain and half or more
  of them start with a capital letter and are not sentence-initial
  (stopwords such as "of" and "and" are left out of both counts). An
  undeclared organisation name copied from sources is not repaired by
  rewording, so a short run flagged `names` is surfaced to a person
  instead of being marked `unattended` for `agenda-reviser`. A Title-Case
  heading, or a phrase like "Figure 3 and Table 2 of Section 4", also
  counts as names-heavy; that only surfaces the run to a person, never
  hides it.

## 🪧 Verbatim cards

`python -m chitragupta.review verbatim-cards <draft>` gives the scan's
findings as **Verbatim cards**, one per flagged passage, which the
webapp draws beside it in Edit and Read view
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
[REVIEW.md](REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards)
says what a card holds and what each action does. This section says
where the cards come from and what they do not do.

The read runs tiers 1 and 2 on the saved draft, and adds the filed
report's embedding findings whose exact words are still in the draft.
It never runs tier 3, and it files nothing, so a report you keep as a
`recheck` baseline is not touched by it. A filed restatement whose words
have changed is dropped, never moved to the nearest similar text, and
the read counts it. It works out `quoted` and `cites_source` again on
the current draft, so adding the missing citation moves a restated
passage out of the open cards without a new tier 3 run.

**Several papers, one card.** Exact and skip-gram runs that contain one
another are one passage. The longest is shown; among runs as long, a
paper the paragraph cites comes first, then citekey order. The others
are listed as "the same words are in". Runs that overlap without one
containing the other stay two cards, and a restatement is always its own
card.

**A review digest has no cards.** A digest is copied source text by
design, so the read returns none and says why.

**Not every card can quote.** Quote it is offered only for a `copied`
passage, where every matched word is the source's. A near copy has words
the source does not, and quoting it would misquote. The paragraph must
cite the paper the card shows, no word of the passage may be in
quotation marks already, and the passage must read the same in the
paper's own text, symbols and numbers included. It must also stay in one
paragraph, with no citation marker, no double quotation mark and no
unbalanced markup in it, and it must not be cut out of a longer word or
number. The core sends the edit, the passage in `"..."`
or in ` ``...'' ` for LaTeX, and the page applies it to the editor's
text only while the passage still reads as it did. Nothing is saved
until you save.

**Accepting.** A `verbatim-run` is one of the classes the agenda can
record as accepted. The card's ids are the agenda's, so accepting a card
is `review agenda --accept` with every id the card stands for, and the
agenda stops raising it while the words and their section heading are
unchanged. A card is accepted only when all its ids are recorded, so a
new paper that matches an accepted passage brings it back.

`agenda --accept` resolves an id against the filed `verbatim.json`. When
that report lacks one of the card's ids, the webapp first files the
quick half again with `review verbatim scan <draft> --write --lexical`,
which re-runs tiers 1 and 2 and keeps the filed restatements whose words
are still in the draft. The re-filed report says in `tiers_not_run` that
tier 3 did not run on this text, so it never claims a run it did not
make. Where an earlier full run had filed restatements, the entry has
`partial` and `earlier` both true, says the restatements are from that
run, and counts in `changed` the ones dropped since because their words
changed. The next full scan starts that count again. Where none had, the
entry says tier 3 did not run.

**`--lexical`, Accept and Run verbatim replace the filed report.**
`recheck` and `critique.md` read it as their "before", so copy it first
if you mean to compare a repair against it. Saving a draft never
replaces it.

## 🛠 Repairing what the scan found

Detection without remediation would leave the human doing the tedious
part, so the other half exists too: the `agenda-reviser` skill
([GENRE.md](GENRE.md#-working-the-agenda-agenda-reviser)) works a scan's
findings one at a time, and `python -m chitragupta.review verbatim recheck`
decides whether each repair may be kept.

The scan payload locates a finding precisely enough for an editor to act
on it, not just for a reader. `start`/`fragment`/`context` describe the
normalised word stream, which cannot be located in the file by position.
Alongside them each finding carries `line`, `char_start`, `char_end` and
`draft_text` (the passage exactly as written, citation markers and line
breaks included), plus `id`, a digest of `(citekey, page, fragment)`,
and `source_text`, the source passage the finding matched in the
document's own text rather than a normalized form. `source_text` is
`null` on the `exact` tier alone, where `fragment` already is the
source's wording and there is no second side to show; the `skip-gram`
and `embedding` tiers both carry it. `id` is deliberately position-free:
an identity built on `start` would rename every remaining finding the
moment the first was repaired, and nothing could then say whether a
finding had survived a revision.

`source_text` does not repeat a word where the source's windows overlap:
a long source sentence is cut into overlapping windows, and each word
appears once in the text joined from them.

Each finding also has `aligned_citekeys`, the papers whose text aligns
at its position. The cards ([below](#-verbatim-cards)) use it to work
out again, from the current draft, whether the paragraph cites a paper
the passage matches. A report filed before the field existed has none,
and a card then counts the passage as cited when the filed `cites_source`
says so or the paragraph now cites the paper shown.

`recheck` is an acceptance test, not a second scan. Given a baseline
payload, it re-scans at that baseline's own floor, because comparing a
strict run against a lax one would read as progress. It reports each
finding as `resolved`, `persisting` or `new`, plus the change in the
count of *objective* findings: the `long` and `short` buckets.

A run that is both quoted and cited is excluded from that count, since
otherwise converting a lift into a properly attributed quotation would
score as no improvement. Every `tier: "embedding"` finding is excluded
too. That tier is advisory only (see above), and its findings move with
tier availability and the embedding model as much as with an edit, so
counting them would stall the agenda-reviser loop (which continues only
while the count strictly falls) for reasons no edit caused.

It refuses a baseline it cannot compare against:

- another aid's payload;
- one written under `--limit`, where truncation makes "absent" ambiguous;
- one missing a field the comparison prints, such as `id`, a locator,
  `tier` or `end_page`;
- one from a different release series, since what counts as one finding
  can change between them;
- one that is unreadable or not JSON.

It warns, rather than refusing, when the baseline's `tiers_not_run` or
`corpus_key` (the Chroma collection name tier 3 reads or writes,
namespaced by `[enrich].embedding_model`) disagree with this rescan's
own. Unlike the cases above, tiers 1 and 2 are unaffected either way and
the objective count already excludes tier 3, so the baseline is still a
valid comparison basis. The warning only says that an `embedding` entry
in `resolved`/`new` may reflect the enrich group being installed or
removed, or the corpus being rebuilt under a different model, rather than
an edit. A baseline with no `corpus_key` is not treated as a mismatch,
since there is nothing recorded to compare against.

The buckets above, not the model, decide what may be repaired without
asking. A `short` run from a deterministic tier is reworded unattended;
an `embedding`-tier one is surfaced. A `long` one stops and
asks the human whether to paraphrase or to quote. A `quoted` one is
reported as already correct.

The paraphrase-or-quote choice is authorial (some things the field
states one particular way), and [SOUL.md](../SOUL.md) puts deciding that
for someone under *what you will not do*.

**None of this is a gate.** `recheck` exits 0 whatever it finds, like
every other review command. `python -m chitragupta.draft gate` remains the only
thing in this pipeline that blocks. Whether a long allowlist-filtered run
should join it was measured and declined;
[the gate measurement](#-measured-what-a-blocking-overlap-gate-would-block)
records what the measurement found.

One caveat governs the whole section: repairing every finding the exact
tier can see leaves untouched everything it cannot. The exact tier does not
detect paraphrase, and an empty findings list is not a clean bill of health.

## 📊 Measured: does the corpus's parser backend change the answer?

`[parser].backend` (`config.toml`) is `pdftotext` or `docling`. Both
backends' output gets the same `\f` page-break convention
(`chitragupta/core/corpus/pdf_text/`), so nothing about `overlap`/`scan`'s page-locating
breaks either way. The two do extract different text, though, and this
project's own corpus is configured for `docling`.

This was measured directly, against the 26 real papers cited by this
project's two full-length benchmark chapters
(`content/drafts/recalibration-of-models-for-digital-twins.md` and
`content/drafts/cloud-computing-for-digital-twins.md`). The same PDFs
were extracted fresh with `pdftotext -layout` and compared against the
corpus's existing `docling`-parsed text, with `scan` run over both.

Page counts matched exactly for all 26 documents. `chitragupta/core/corpus/pdf_text/`'s
own comment warns that docling can under-count pages relative to
pdftotext when a page contributes no extracted item at all (a blank
page, or a pure-image one). That is a real risk in principle but was not
observed on this sample, which is worth knowing before trusting it
blindly on a corpus with more image-only pages than this one has.

docling produced zero false positives from running headers; pdftotext
produced seven, from one document alone. `gigli_next_2024`, an IEEE
Transactions paper, has a running header on every even page:
`"GIGLI et al.: NEXT GENERATION EDGE-CLOUD CONTINUUM ARCHITECTURE FOR
STRUCTURAL HEALTH MONITORING"`. It repeats the paper's own title.

`pdftotext -layout` extracts running headers as literal page-top text.
That 8-word phrase is `edge cloud continuum architecture for structural
health monitoring`, which naturally shows up when a draft discusses the
paper. It therefore matched once per even page: 8 findings instead of 1
on the cloud-computing chapter alone, all the same non-finding repeated.

`docling`'s structural parsing recognizes running headers as page
furniture and drops them. Its single finding for the same citekey came
from the paper's own Markdown title heading on page 1, a single
legitimate echo.

The planted-reuse fixture told the same story in miniature: the real
finding (an uncited source's reused sentence) was found by both
backends, but `pdftotext`'s corpus carried the same 7 header artifacts
alongside it and `docling`'s did not.

Where a document has no running-header artifact, the two backends agreed
exactly. The recalibration chapter's one genuine finding, a 22-word
verbatim quote from `gomes_calibration_2024` planted deliberately to
prove parity, reported identical span, matched-word count and page under
both. The divergence is specific to the running-header failure mode, not
a general instability.

**Conclusion: keep `docling`.** For this measurement's purpose the choice
is not close. A reviewer working through `pdftotext`-backed `scan` output
on a corpus with running headers (common in IEEE/ACM journal templates)
has to notice and mentally discard a repeating artifact before trusting
the rest of the list, which is exactly the alarm fatigue that makes a
reviewer start skimming past real findings too.

This was measured on 26 of ~500 corpus documents, one of which carried
the artifact. It is evidence that the failure mode is real, not a census
of how common it is corpus-wide.

Reproduce: both fixture chapters are committed at
`bench/fixtures/recalibration-of-models-for-digital-twins.md` and
`bench/fixtures/cloud-computing-for-digital-twins.md`. They are the same
ones `bench/bench_overlap.py` uses for the exact tier's timing measurements
in `bench/RESULTS.md`. The backend-comparison script itself is not
committed; it was a one-off investigation, not a permanent bench tool.

The method, for each cited citekey: extract fresh `pdftotext -layout`
text from the real PDF, build a throwaway ledger pointing at it, then run
`scan` twice (against that ledger, and against one pointing at the
corpus's existing `docling`-parsed text) and diff the findings. The two
runs use unshared `OVERLAP_DIR`s, so neither cache contaminates the
other.

## Tuning, given the stated priority: catch more, and checking time is not the constraint

Two knobs, both at their defaults, are worth reconsidering once
wall-clock time is not the limiting factor:

- **`--gap` (default 1).** Recovers a single-edited-word near-verbatim
  run. Raising it to 2 (inside the "default 1-2" range named when this
  was scoped) tolerates two edited words per gap. The cost is a slightly
  higher chance of bridging two unrelated short matches into one false
  run. Since the priority is recall over speed, 2 is the value to try
  first. The merge cost is negligible either way: a constant-factor
  addition per diagonal group, not separated out in the measurements
  above.
- **`--min-run` (default 8, the index's own n-gram size).** This is the
  reporting floor, and it cannot be lowered without a corpus-wide
  reindex at smaller `n`. A smaller `n` raises the birthday-bound
  collision odds and, more importantly, the false-positive rate: shorter
  n-grams match by coincidence far more often over a ~7M-gram corpus. It
  is not recommended casually. If a shorter floor is needed, treat it as
  a deliberate reindex decision rather than a flag.

A source page break is not a recall gap: source positions are global,
so a lift split by a source page break is found as one run
(see the gap-tolerant merge above), whatever `--gap` and `--min-run` are
set to.

## 🧪 How the tiers were chosen

The rest of this page is for someone changing
`chitragupta/core/overlap_index.py`, `chitragupta/core/overlap_skipgram.py`,
`chitragupta/core/review/overlap_embed.py` or `chitragupta/core/review/verbatim_check/`,
or deciding whether a fourth tier is worth building. Every figure comes
from
[bench/RESULTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/bench/RESULTS.md).

### 🧬 Fingerprinting: word n-grams, hashed deterministically

`chitragupta/core/overlap_index.py` tokenizes every parsed document into
lowercase `[a-z0-9]+` words and hashes every 8-word window (`n=8`, the
smallest run either tool can detect) to a 64-bit integer: a rolling
polynomial hash over each word's `blake2b` digest. Unlike Python's
salted `hash()`, it is stable across processes, so it can be cached. At
about 7,000,000 grams the collision probability is on the order of 1e-6.

Two caches sit under `content/overlap/`, gitignored and regenerable: a
per-document fingerprint, `docs/<citekey>.fpr`, keyed by the ledger's
`pdf_hash` plus the parsed file's stat (so a re-parse or a backend
switch invalidates it); and a merged, binary-searchable index,
`index.bin`/`index.json`, of sorted gram hashes with citekey, page and
position postings. `overlap` needs only the first; `scan` builds and
reuses the second.

### 📊 Measured: what a blocking overlap gate would block

Should a long verbatim run block a draft the way an unknown citekey
does? No: the gate is declined
([AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-build-order)).
`bench/bench_overlap_gate.py` ran `scan` over this project's own
15-chapter book (178,077 words, no planted reuse) against the
497-document corpus it was written from.

- **Mask the reference list first.** `_mask_for_scan` blanks the draft's
  References section, including per-chapter numbered headings such as
  `## 1.14 References`. Unmasked, the bibliography was 97.7% of one
  chapter's findings. Findings clustered at the end of a draft, each
  naming a different source, are its reference list.
- **No threshold separates the cases.** With References masked, the book
  gave 16 runs of 15 words or more, 14 of them gateable, all false
  positives, at 15 to 29 words. The only true positive in the repository,
  the planted lift in `bench/fixtures/`, is 18 words. A threshold that
  catches it admits nine longer false positives.
- **The false positives are structural.** They reduce to seven passages,
  mostly two canonical definitions (ISO 23247's, and VanDerHorn &
  Mahadevan's) that several corpus papers quote and attribute. A draft
  can cite one source for a definition that N papers reproduce, so the
  other N-1 report as `UNCITED SOURCE`, and a correctly quoted,
  correctly credited passage would block. Five allowlist entries take the
  14 to 1, but the allowlist is per-host and absent on a fresh clone.

None of this shows the book borrows no wording: paraphrase is invisible
to the exact tier, and it is an LLM's normal failure mode. It is also one
book, one topic and one generator, with no organic true positive, so it
measures how often a gate would fire wrongly far better than how often
it would fire rightly.

### 📊 Measured: document frequency, and what a single-field corpus changes

The corpus this pipeline is pointed at is deep and single-field, and the
drafts are written from it. That makes cosine similarity a weak
discriminator (a draft segment's nearest neighbours are the passages it
was legitimately grounded in) and document frequency a strong one: an
8-gram in one paper is distinctive, an 8-gram in thirty is how the field
writes.

DF is free: `overlap_index.postings_for_gram` returns every posting for
a gram, so its distinct citekeys are its DF. Scored by the median DF
over each finding's 8-grams, on the same book and labels:

| `median_df >= D` | Suppressed, of 14 gateable | True positives lost, of 1 |
| --- | --- | --- |
| 2 | 12 | 0 |
| 3 | 11 | 0 |
| 4 | 8 | 0 |
| 5 | 0 | 0 |

DF finds the canonical definitions (median 3-4) and third-party echoes
(1-4), and is blind to attributed quotations (1), which are verbatim from
one source by nature and already exempt through `quoted and
cites_source`. The result does not license a threshold (one corpus, one
book), a recall claim (the recall arm is one planted finding), escape
from the paraphrase caveat, or a gate: DF moves whenever the corpus does,
so a clean run can turn dirty with no draft edit.

### 🗺 Where this sits in a bigger plan

[Contributor discussion #115](https://github.com/prasadtalasila/chitragupta/discussions/115)
surveyed the benchmark literature before the exact tier was built:

| Source | What it established | Where it lands here |
| --- | --- | --- |
| Torrejón & Ramos, [CoReMo 2.1](https://www.semanticscholar.org/paper/Text-Alignment-Module-in-CoReMo-2.1-Plagiarism-for-Torrej%C3%B3n-Ramos/84e09d5dc31e01f070c7dfb31170142e6e038414) (PAN 2013) | Contextual n-grams with odd/even skip-grams; fast at comparable quality; tolerant of single-word edits | Tier 1 is this family; skip-grams are tier 2 |
| Sánchez-Pérez et al., [PAN 2014/2015](https://ceur-ws.org/Vol-1180/CLEF2014wn-Pan-SanchezPerezEt2014.pdf) | TF-IDF sentence similarity; wins only on obfuscated reuse | Not used |
| [PAN 2025 generated plagiarism](https://arxiv.org/abs/2510.06805) | Exact matching misses LLM paraphrase; embedding alignment is the answer for that tier | Why a clean `scan` is not "no borrowed wording" |
| Schleimer, Wilkerson & Aiken, [winnowing / MOSS](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf) | Keep the minimum hash per window; the index shrinks with detection still guaranteed | Deferred: the full index fits in RAM at ~500 papers |

**Only deterministic checks may ever block a draft.** Exact and
skip-gram matching are deterministic; embedding similarity changes with
`[enrich].embedding_model`, so it can only advise. That gives three
cumulative tiers:

1. **Exact.** The word-8-gram index, whole-corpus `scan`, gap-tolerant
   merge.
2. **Skip-gram.** Stemmed, stopword-filtered odd/even skip-grams in the
   same index, `chitragupta/core/overlap_skipgram.py`. Advisory: over a real
   15-chapter book, 2 of 27 findings were reuse a reviewer would act on,
   and tier 1 had already reported both.
3. **Embedding.** `chitragupta/core/review/overlap_embed.py` and its helpers. Not
   the whole-corpus k-NN-and-threshold design first proposed, which the
   DF result argues against. Instead it compares each section only with
   the citekeys its dossier records; uses ~20-word overlapping windows,
   because at sentence level the one hand-verified paraphrase scored 0.55
   against its source while unrelated sentences of the same paper scored
   0.59-0.61 (windowed: 0.71 against 0.40); runs a Smith-Waterman local
   alignment so a finding has a span; ranks the strongest alignment per
   section instead of thresholding; and drops any alignment a real exact
   or skip-gram finding overlaps. It is advisory by construction
   (`bench/bench_overlap_gate.py::eligible()` admits `exact` only), needs
   the `enrich` group, `content/chroma/`, the Docling sidecars, a synced
   ledger and the dossier, and says which is missing when it cannot run.
   Its windows are embedded per scan and not cached: about 1.0-1.5 s per
   distinct cited source, peaking near 1.5 GB (more on a large corpus)
   ([PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs)).

Deliberately not tiers: a cross-encoder reranker (it can only reorder
findings, and DF already suppresses the population it would rerank);
BERTopic (far too coarse for overlap); and suffix arrays or Greedy
String Tiling (pairwise, where a 1-vs-500 comparison needs the inverted
index anyway).

## 🔗 See also

- [CLI.md](CLI.md): `overlap`/`scan` flags and usage, and the
  review-aid step of [The full first run, step by
  step](CLI.md#-the-full-first-run-step-by-step). Most skills
  run `scan` as one of their own final checks; `review-digest` does not,
  because a digest is copied text by design.
- [VERBATIM-DIGEST.md](VERBATIM-DIGEST.md): the one genre where verbatim
  reuse is the design, with a citation closing every copied run, and
  what keeps its wording out of every other draft.
- [LADDERS.md](LADDERS.md): *ladder*, *rung* and *tier* as this project
  uses them, and the other three tier sets these sit beside.
- [ARCHITECTURE.md](ARCHITECTURE.md): `content/overlap/`'s place in the
  reproducibility contract, and where `scan` sits against the citation
  gate.
- `bench/RESULTS.md`: wall-clock measurements for `overlap`/`scan`
  against this project's real corpus (separate from the backend
  comparison above, which is about detection quality, not speed), and the
  two label-scored sections behind the gate measurement and the
  document-frequency result.
