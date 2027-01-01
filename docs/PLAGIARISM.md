# 🔍 Plagiarism / verbatim-reuse detection

**Webapp twin:** [Review a draft in the webapp](web/REVIEW.md).

Status: **implemented.**

**Written for** someone deciding whether the verbatim `overlap` and
`scan` checks are enough review before presenting a draft, or tuning
them, or choosing `[parser].backend`. It assumes a synced corpus and a
draft that passes the gate. Flags, JSON fields and exit codes are in
[CLI.md](CLI.md#-chitragupta-review-verbatim); you need [How the tiers
were chosen](#-how-the-tiers-were-chosen) only to change a tier.

Findings come from three detectors, and every finding names the one that
produced it. Every available tier runs, and the findings are unioned:

- **exact** is a verbatim word-run.
- **skip-gram** is a tolerant stemmed match. It also catches a passage
  with a handful of words substituted.
- **embedding** matches meaning rather than wording. It is the only one
  that sees a genuine restatement, and the narrowest. It runs only where
  the optional enrichment layer, its embedded corpus (`content/chroma/`),
  a synced ledger, the draft's own dossier and a Docling sidecar for at
  least one cited source are all present. It compares a section only with
  the sources the dossier's `sections.md` records for it that have a
  sidecar, at most the five nearest, and reports at most **one** passage
  per section, the strongest.

`exact` shows one unmarked block of text; where a run has a changed word
in it, the heading says how many words matched. The other two tiers print
a `Draft:` block and a `Source:` block, and in the written report the
markup says which words did what:

| Markup | Means |
| --- | --- |
| **Bold**, either side | a word that side has and the other does not (substituted, or added by the draft) |
| *Italic*, source side | a word the source has that the draft dropped |
| unmarked | the wording the two share (the overlap) |

The overlap is left bare so that the eye finds it first. The comparison
runs on normalized words on both sides, so a difference in casing,
apostrophes or hyphens is never reported as a substitution. The markup
is Markdown emphasis and nothing else: `~~strikeout~~` compiles to
`\st{}`, which needs `soul.sty`, and on a TeX install without it the PDF
would be skipped. The terminal prints the same two passages, labelled and
unmarked.

An `embedding` finding's word count says `aligned`, not `matched`: the
number is the width of the aligned sentences, not a count of words the
two sides share, so a long `aligned` count beside a low `score` is a weak
alignment over a long sentence rather than a long lift. The `score` is
comparable with nothing the other tiers report.

## 🏷 What "plagiarism" means here, and what it deliberately doesn't

The citation gate answers "is every citation genuine". It says nothing
about whether the wording around a citation belongs to whoever it
credits. `overlap` and `scan` answer that second question mechanically.

The deterministic tiers catch verbatim and light-paraphrase reuse only:
a copied run, a synonym swapped every few words, an inflection changed.
Genuine restatement in new sentence structure is invisible to both by
construction. That gap matters here because the drafts this pipeline
produces are LLM-written, and literal paraphrase is an LLM's default
failure mode when it drifts too close to a source.

**Treat a clean `scan` as** "no exact or near-exact copying, no
word-swapped paraphrase, and (where tier 3 ran) no close restatement of a
source a section's dossier records", and never as "no borrowed wording
found". It is no license to leave borrowed wording in place because a
tier didn't catch it: copying a source's wording without quoting it is
still that, whether or not it slipped past three detectors.

`scan` names what did not run at all, and what ran against only part of
the draft's citations, with the reason, in its printed and written forms
and as `tiers_not_run` in the JSON. It reports a heading renamed since
`sections.md` was last written, a cited source `enrich` has not embedded,
and how many cited sources have no Docling sidecar, which is where tier 3
reads a source's sentences. Where none has one (a corpus parsed with
`pdftotext`, where `enrich --stages docling` never ran), tier 3 did not
run: the entry's `partial` is false, and the cards do not count the scan
as a full run. Without a ledger no tier has anything to compare with, so
`scan` exits 1 and files nothing.

The exact and skip-gram tiers name what *they* could not read, one entry
for each tier with the same reason, so an empty findings list is never
mistaken for a checked draft:

- **Parsed text missing.** A ledger with no parsed source, or one whose
  `content/parsed/` text files are gone, leaves nothing to compare with:
  `partial` is false. Some files gone is `partial` true, naming up to
  three of the citekeys and how many more. Restore `content/parsed/`, or
  re-parse with `chitragupta corpus sync --reparse`.
- **Scripts written without spaces.** Both tiers read words: letters and
  digits in any script, with their accents and vowel signs, after NFKC
  and case folding, so a ligature (`ﬁ`), a math-italic letter (`𝑇`) and
  an accent read the same on both sides. Chinese, Japanese, Thai, Lao,
  Khmer and Myanmar put no spaces between words, so these tiers do not
  read them. When at least a fifth of the draft's letters are in those
  scripts, the entry gives the share; `partial` is false if the draft
  gave the tiers no word at all.

These entries come after tier 3's in `tiers_not_run`, and every scan,
`--lexical` included, works them out afresh rather than carrying a filed
one forward. The webapp's Verbatim cards build their quick half live and
show only tier 3's entries.

## ⚖ The two tools, and when each is right

| | `overlap` | `scan` |
| --- | --- | --- |
| Compares against | One citekey's own source, in paragraphs citing it | The whole corpus, against the whole draft |
| Sees an uncited source's wording? | No; structurally cannot, by design | Yes |
| Sees connective prose citing nothing? | No | Yes |
| Typical use | Quick check on one citation while drafting | Full-draft pass before presenting |
| Cost | Sub-second, even cold | 447 ms, or 19.7-41.0 s where tier 3 runs |

### ⏱ What a scan costs

A scan costs zero tokens; the cost is wall-clock time and memory. Whether
tier 3 can run decides it, and then the number of citekeys, not words.
Measured 2026-08-27 across five drafts on a 642-document corpus
([PERFORMANCE.md](PERFORMANCE.md#-what-a-review-pass-costs) has the
method):

| Draft | Distinct citekeys | `scan` |
| ---: | ---: | ---: |
| 1,258 words, no dossier | 11 | 447 ms |
| 2,448 words, no dossier | 33 | 474 ms |
| 5,723 words, dossier | 13 | 19.7 s |
| 10,003 words, dossier | 40 | 41.0 s |
| 18,061 words, dossier | 28 | 35.7 s |

On a first scan tier 3 embeds each cited source once, at roughly
1.0-1.5 s per distinct citekey: the longest draft here scans faster than
the 10,003-word one because it cites twelve fewer sources. A scan with
tier 3 peaks at about 1.5 GB of RAM (2.4-3.1 GB on the 2026-12-20 runs in
PERFORMANCE.md, on a 57,560-chunk corpus with a GPU embedder), against
23-73 MB for every other review aid but `support`.

**A repeat scan is much cheaper.** Tier 3 keeps each source's sentence
vectors under `content/overlap/vectors/`, and embeds a source again only
when its sentences or `[enrich].embedding_model` change. A sentence that
appears twice in one scan is embedded once. The draft's own sentences are
embedded every time. On a survey citing 174 sources, measured 2027-01-01,
a scan that took 188 s on a GPU took 181 s the first time and 44 s after
that; on the CPU the repeat scan took 66 s. The vectors for that draft
are 596 MB, and deleting the folder only costs the next scan its time.

Two written reports over the sample corpus to read alongside this page:
[`survey.verbatim.md`](examples/sample-project/content/review/dt-overview/survey.verbatim.md),
where runs are found and each names its tier, and
[`trust-chapter.verbatim.md`](examples/sample-project/content/review/dt-overview/trust-chapter.verbatim.md),
where nothing is. Read what the second says it did not check before its
result.

## ⚖ Advisory, never blocking

Both tools exit 0 whatever they find ([REVIEW.md](REVIEW.md) has what
that means); a malformed invocation exits 2, which is a usage error and
not a verdict. Whether long verbatim runs should gate was
[measured](#-measured-what-a-blocking-overlap-gate-would-block) and
declined
([REQUIREMENTS.md §5.1](https://github.com/prasadtalasila/chitragupta/blob/main/docs/REQUIREMENTS.md#-51-current-position)).

## ⚙ How it works

Both modes compare the draft against a **fingerprint** of each source:
its text reduced to hashed, overlapping word n-grams, cached under
`content/overlap/` and rebuilt only when the source changes
([Fingerprinting](#-fingerprinting-word-n-grams-hashed-deterministically)).

### ⌨ `overlap`: one citekey, exact-match runs

Takes the draft's paragraphs that cite the citekey and reports, longest
first, each unbroken run of `n` or more words they share with that
source, with its page. At most 25 runs are shown.

### ⌨ `scan`: the whole draft against the whole corpus

It normalizes the draft once, [masking](#-what-the-scan-masks-before-it-measures)
what is not its prose, then looks up every draft position's gram in every
parsed document, including those the surrounding paragraph does not cite.

`--write` also files the findings as
`content/review/<topic>/<stem>.verbatim.md` and a `.json` sibling, with
the banner, and no timestamp, that
[every report](REVIEW.md#-what-every-report-looks-like) has. Printing
stays the default, since the usual use is a question asked and answered
in one sitting.

**The gap-tolerant merge.** Two matches in step with each other (the same
distance apart in the draft and the source) with at most `--gap`
non-matching words between them (default 1) are one run. A single edited
word inside an otherwise-verbatim passage therefore reports as one
finding instead of two truncated ones, which matters because a
single-word edit is what an LLM's light editing of a lifted passage tends
to look like. Positions are counted over the whole source, not per page,
so a source page break never splits a run, whatever `--gap` and
`--min-run` are.

Each finding reports:

- **The run's total span and its matched-word count**, so a gapped run is
  distinguishable from a pure one.
- **The citekey and page range.** `page`/`end_page` are the lowest and
  highest page an n-gram in the run *starts* on. A remainder shorter than
  the n-gram size can reach the next page without moving `end_page`.
- **Whether the containing paragraph cites a source the passage
  matches**, shown as `UNCITED SOURCE` if it does not. A definition that
  several papers reproduce counts as cited when the paragraph cites any
  one of them.
- **Whether the run touches quote delimiters**, shown as `quoted`:
  straight or curly double quotes, a LaTeX ` ``...'' ` pair in a `.tex`
  draft, or a Markdown blockquote line. A double quote straight after a
  digit is an inch or second mark (`a 6" pipe`) and opens no span, and no
  span crosses a blank line, so one stray delimiter cannot hide real
  findings.
- **`tier`**, and in the JSON `severity` (below), `id`, and the fields
  that locate it in the draft as written
  ([CLI.md](CLI.md#-chitragupta-review-verbatim)).

`quoted` reads as overlap, not containment: a matched run routinely opens
a word or two before the opening mark, in the draft's own framing prose,
so a containment rule would report `quoted: false` on correctly quoted,
correctly credited passages. Four hand-labelled `attributed-quotation`
findings across tiers 1 and 2 have that shape, two of them with the
quoted words a minority of the span, so a majority-of-span rule does not
reach them either.

## ⚠ Severity buckets, and the boilerplate allowlist

The written report groups findings **most-damning-first**, and the JSON
gives each its bucket as `severity`; the terminal stays longest-first.

- **long**: 15 matched words or more (`LONG_RUN_WORDS`), whatever the
  span;
- **short**: fewer;
- **quoted**: touching quote delimiters *and* in a paragraph that cites a
  source it matches. A quoted run from a source the paragraph does *not*
  cite stays `long` or `short`, since it is the finding `overlap`
  structurally cannot make.

`--limit` truncates the longest-first list *before* grouping, so a capped
report can show an empty or absent bucket. The report says so.

### 🔒 The boilerplate allowlist

Every corpus accumulates boilerplate a scan will always flag and a
reviewer will always wave through: a standard's own name, an acronym
expansion, a field's fixed defined-term sentence, a dataset's boilerplate
methodology paragraph.

`scan` reads `content/verbatim_allowlist.toml` if present. Like
`config.toml` it is **per-host, gitignored data**: never committed,
never shared across clones. Its absence means no suppressions. The four
categories exist only to record *why* something is allowlisted:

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

**Suppression is mask-and-remeasure, not exact-match.** Every word of a
finding covered by an allowlisted phrase is masked out, and the finding
is dropped only if what is *left* would no longer clear `--min-run` on
its own. A 40-word lift that happens to contain a 3-word defined term
still shows up.

A file with bad TOML, an unknown category or a category that isn't a list
of strings is a usage error, exit 2, rather than a silent "no
suppressions". The written report records the allowlist's path and how
many findings it suppressed, since the file is per-host and not part of
the recorded command.

### 🎭 What the scan masks before it measures

Code (fences and inline) and the References section are blanked: neither
is the draft's prose. Three more kinds of text are blanked or discounted
because rewording them cannot repair anything:

- **LaTeX cites.** In a `.tex` draft, `\cite…{key}` commands are blanked
  the way a Markdown `[@key]` marker is, so the key is not read as words
  and a run that cites its source is seen to cite it.
- **Bare citekeys.** A token equal to a corpus citekey is blanked, so a
  reference-list line or a prose mention cannot form a run. A key that is
  a plain word (letters only, such as `theta`) is blanked only after `@`,
  as in `@theta`, or inside a cite command: anywhere else it is that word,
  and blanking it would cut a copied run short. A key with a digit, `_`,
  `:` or `-` is blanked wherever it stands.
- **Declared terms.** Every phrase in
  `content/style/style_exceptions.toml`'s `terms`, and every acronym
  expansion in the vocabulary, is masked like an allowlist phrase: a run
  must clear `--min-run` words *beyond* those names. The scan is slightly
  less sensitive around such words, which was accepted.

**Names are surfaced, not suppressed.** A finding carries `"names": true`
when at least two content words remain and half or more of them start
with a capital letter and are not sentence-initial (stopwords such as
"of" and "and" are left out of both counts). An undeclared organisation
name copied from sources is not repaired by rewording, so a short run
flagged `names` is surfaced to a person instead of being marked
`unattended` for `agenda-reviser`. A Title-Case heading, or a phrase like
"Figure 3 and Table 2 of Section 4", also counts; that only surfaces the
run, never hides it.

## 🪧 Verbatim cards

`python -m chitragupta.review verbatim-cards <draft>` gives the scan's
findings as **Verbatim cards**, one per flagged passage.
[REVIEW.md](REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards)
says what a card holds and
[web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#verbatim) what you can do
with one. This section says where the cards come from and what they do
not do.

The read runs tiers 1 and 2 on the saved draft, at the filed report's
floor, and adds the filed report's embedding findings whose exact words
are still in the draft. It never runs tier 3, and it files nothing, so a
report you keep as a `recheck` baseline is not touched by it. A filed
restatement whose words have changed is dropped, never moved to the
nearest similar text, and the read counts it. It works out `quoted` and
`cites_source` again on the current draft, so adding the missing citation
moves a restated passage out of the open cards without a new tier 3 run.
What tiers 1 and 2 could not read (a source whose parsed text is gone,
or a script they do not read) is in the read's notes, in the scan's
words, so no cards never reads as a clean draft.

**Several papers, one card.** Exact and skip-gram runs that contain one
another are one passage. The longest is shown; among runs as long, a
paper the paragraph cites comes first, then citekey order. The others
are listed as "the same words are in". Runs that overlap without one
containing the other stay two cards, and a restatement is always its own
card.

**A review digest has no cards**: it is copied source text by design.

**Not every card can quote.** Quote it is offered only for a `copied`
passage, since a near copy has words the source does not, and quoting it
would misquote. The paragraph must cite the paper the card shows, no word
of the passage may be in quotation marks already, and the passage must
read the same in the paper's own text, symbols and numbers included. It
must also stay in one paragraph, with no citation marker, no double
quotation mark and no unbalanced markup in it, and it must not be cut out
of a longer word or number. The marks are `"..."`, or ` ``...'' ` for
LaTeX.

**Accepting** a card is `review agenda --accept` with every id the card
stands for ([AGENDA.md](AGENDA.md#-accepting-a-passage-from-its-card)).
It resolves an id against the filed `verbatim.json`. When that report
lacks one of the card's ids, the webapp first files the quick half again
with `review verbatim scan <draft> --write --lexical`, which re-runs
tiers 1 and 2 and keeps the filed restatements whose words are still in
the draft. The re-filed report says in `tiers_not_run` that tier 3 did
not run on this text. Where an earlier full run had filed restatements,
the entry has `partial` and `earlier` both true and counts in `changed`
the ones dropped since because their words changed; the next full scan
starts that count again.

**`--lexical`, Accept and Run verbatim replace the filed report.**
`recheck`, and the repair loop a genre skill runs before the gate, read
it as their "before", so copy it first if you mean to compare a repair
against it. Saving a draft never replaces it.

## 🛠 Repairing what the scan found

The `agenda-reviser` skill
([GENRE.md](GENRE.md#-working-the-agenda-agenda-reviser)) works a scan's
findings one at a time. The buckets, not the model, decide what may be
repaired without asking:

- a `short` run from a deterministic tier, not marked `names`, is
  reworded unattended;
- a `long` one stops and asks the human whether to paraphrase or to
  quote, a choice that is authorial (some things the field states one
  particular way, and [SOUL.md](../SOUL.md) puts deciding that for
  someone under *what you will not do*);
- an `embedding`-tier one, or one marked `names`, is surfaced;
- a `quoted` one is already correct.

**Locating a finding.** `line`, `char_start`, `char_end` and `draft_text`
(the passage exactly as written, citation markers and line breaks
included) are what an editor uses; `start`, `fragment` and `context`
describe the normalised word stream. `id` is a digest of `(citekey, page,
fragment)`, position-free, so repairing one finding does not rename the
rest. `source_text` is the matched passage in the document's own text,
`null` on the `exact` tier. `aligned_citekeys` lists the papers whose
text aligns at the position; the cards use it to work out again whether
the paragraph cites one. A report filed before that field existed has
none, and a card then counts the passage as cited when the filed
`cites_source` says so or the paragraph now cites the paper shown.

**`recheck` is an acceptance test, not a second scan.** Given a baseline
payload, it re-scans at that baseline's own floor, because comparing a
strict run against a lax one would read as progress, and reports each
finding as `resolved`, `persisting` or `new`, plus the change in the
count of *objective* findings: the `long` and `short` buckets. Two kinds
are left out of that count:

- a `quoted` run, or converting a lift into a properly attributed
  quotation would score as no improvement;
- every `embedding` finding, since those move with tier availability and
  the embedding model as much as with an edit.

It refuses, with exit 2, a baseline it cannot compare against:

- another aid's payload;
- one written under `--limit`, where truncation makes "absent" ambiguous;
- one missing a field the comparison prints, such as `id`, a locator,
  `tier` or `end_page`;
- one from a different `major.minor` release, since what counts as one
  finding can change between them;
- one filed for another draft: the baseline's `draft` names a different
  file. Only the file name is compared, so a project moved or restored
  elsewhere still rechecks against its own baselines, and a baseline with
  no `draft` is read as before. `a.md` and `a.tex` are different drafts
  here;
- one that is unreadable or not JSON.

A baseline finding whose source has no parsed text to scan now (its
`content/parsed/` file is gone, or the paper left the corpus) is neither
`resolved` nor counted in `objective_before`, and a warning names its
citekey: its absence from the rescan is the corpus's doing, not a
repair.

It warns, rather than refusing, when the baseline's `tiers_not_run` or
`corpus_key` (the Chroma collection tier 3 reads, named for
`[enrich].embedding_model`) disagree with this rescan's own: an
`embedding` entry in `resolved`/`new` may then reflect the enrich group
being installed or removed, or the corpus being rebuilt under a different
model, rather than an edit. A baseline with no `corpus_key` raises no
warning.

`recheck` exits 0 whatever it finds. Repairing every finding leaves
untouched everything the tiers cannot see, so an empty findings list is
not a clean bill of health.

## 📊 Measured: does the corpus's parser backend change the answer?

`[parser].backend` is `pdftotext` or `docling`. Both write the same `\f`
page breaks, so page-locating works either way, but they extract
different text. Measured on the 26 real papers cited by this project's
two full-length benchmark chapters: the same PDFs, extracted fresh with
`pdftotext -layout` and compared with the corpus's `docling` text, with
`scan` run over both.

- **Page counts matched exactly for all 26 documents.** docling can
  under-count pages when a page contributes no extracted item (a blank
  or pure-image page); that was not observed on this sample.
- **docling produced zero false positives from running headers;
  `pdftotext` produced seven, from one document alone.** An IEEE
  Transactions paper repeats its own title in the header of every even
  page. `pdftotext -layout` keeps that 8-word phrase as page text, so a
  draft that discusses the paper matched it once per even page: 8
  findings instead of 1 on the cloud-computing chapter. docling drops
  running headers as page furniture; its single finding was the paper's
  own title on page 1.
- **Where a document has no running-header artifact, the two backends
  agreed exactly.** The planted uncited sentence was found by both, and a
  22-word quote planted to prove parity reported the same span,
  matched-word count and page under both.

**Conclusion: keep `docling`.** With `pdftotext`, a reviewer on a corpus
with running headers (common in IEEE/ACM templates) has to discard a
repeating artifact before trusting the rest of the list, the alarm
fatigue that makes them skim past real findings. This was 26 of ~500
corpus documents, one of which carried the artifact: evidence that the
failure mode is real, not a census of how common it is.

Both chapters are committed at
`bench/fixtures/recalibration-of-models-for-digital-twins.md` and
`bench/fixtures/cloud-computing-for-digital-twins.md`; the comparison
script is not. To repeat it: extract fresh `pdftotext -layout` text for
each cited citekey, build a throwaway ledger pointing at it, run `scan`
against that ledger and against the corpus's own, with unshared
`OVERLAP_DIR`s, and diff the findings.

## Tuning, given the stated priority: catch more, and checking time is not the constraint

- **`--gap` (default 1).** Raising it to 2 tolerates two edited words per
  gap, at a slightly higher chance of bridging two unrelated short
  matches into one false run. Where recall matters more than speed, 2 is
  the value to try first; the merge cost is negligible either way.
- **`--min-run` (default 8, the index's own n-gram size).** This is the
  reporting floor, and it cannot be lowered without a corpus-wide reindex
  at smaller `n`. Shorter n-grams match by coincidence far more often
  over a ~7M-gram corpus, so treat it as a deliberate reindex decision
  rather than a flag.

## 🧪 How the tiers were chosen

The rest of this page is for someone changing
`chitragupta/core/overlap/` or `chitragupta/core/review/verbatim_check/`,
or deciding whether a fourth tier is worth building. Every figure comes
from
[bench/RESULTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/bench/RESULTS.md).

### 🧬 Fingerprinting: word n-grams, hashed deterministically

`chitragupta/core/overlap/` tokenizes every parsed document into
words (NFKC, case-folded, letters and digits of any script read with
spaces, `_` a separator; on ASCII text exactly lowercase `[a-z0-9]+`)
and hashes every 8-word window (`n=8`) to a 64-bit integer: a rolling
polynomial hash over each word's `blake2b` digest. Unlike Python's
salted `hash()`, it is stable across processes, so it can be cached.
At about 7,000,000 grams the collision probability is on the order of
1e-6.

Two caches sit under `content/overlap/`, gitignored and regenerable: a
per-document fingerprint, `docs/<citekey>.fpr`, keyed by the ledger's
`pdf_hash` plus the parsed file's stat (so a re-parse or a backend
switch invalidates it); and a merged, binary-searchable index,
`index.bin`/`index.json`, of sorted gram hashes with citekey, page and
position postings. `overlap` needs only the first; `scan` builds and
reuses the second. Tier 2 keeps its own pair. Both record the tokenizer
version and the Unicode tables of the Python that built them, so a
release that reads words differently, or a Python with newer tables,
rebuilds them once on the next scan, which says so in a note. Tier 3's
`vectors/<citekey>.npz` sits beside them
([What a scan costs](#-what-a-scan-costs)).

### 📊 Measured: what a blocking overlap gate would block

Should a long verbatim run block a draft the way an unknown citekey
does? No: the gate is declined
([AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-build-order)).
`bench/bench_overlap_gate.py` ran `scan` over this project's own
15-chapter book (178,077 words, no planted reuse) against the
497-document corpus it was written from.

- **Mask the reference list first.** Unmasked, the bibliography was 97.7%
  of one chapter's findings, so the scan blanks the References section,
  including per-chapter numbered headings such as `## 1.14 References`.
- **No threshold separates the cases.** With References masked, the book
  gave 16 runs of 15 words or more, 14 of them gateable, all false
  positives, at 15 to 29 words. The only true positive in the repository,
  the planted lift in `bench/fixtures/`, is 18 words. A threshold that
  catches it admits nine longer false positives.
- **The false positives are structural.** They reduce to seven passages,
  mostly two canonical definitions (ISO 23247's, and VanDerHorn &
  Mahadevan's) that several corpus papers quote and attribute. A draft
  cites one source for a definition that N papers reproduce, and the
  other N-1 then read as uncited sources, so a correctly quoted,
  correctly credited passage would block. (The scan has since counted a
  paragraph that cites any matching paper as citing the source.) Five
  allowlist entries take the 14 to 1, but the allowlist is per-host and
  absent on a fresh clone.

None of this shows the book borrows no wording. It is also one book, one
topic and one generator, with no organic true positive, so it measures
how often a gate would fire wrongly far better than how often it would
fire rightly.

### 📊 Measured: document frequency, and what a single-field corpus changes

The corpus is deep and single-field, and the drafts are written from it.
That makes cosine similarity a weak discriminator (a draft segment's
nearest neighbours are the passages it was legitimately grounded in) and
document frequency a strong one: an 8-gram in one paper is distinctive,
an 8-gram in thirty is how the field writes. DF is free:
`overlap.postings_for_gram` returns every posting for a gram.
Scored by the median DF over each finding's 8-grams, on the same book and
labels:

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
book), a recall claim (the recall arm is one planted finding), or a gate:
DF moves whenever the corpus does, so a clean run can turn dirty with no
draft edit.

### 🗺 Where this sits in a bigger plan

[Contributor discussion #115](https://github.com/prasadtalasila/chitragupta/discussions/115)
surveyed the benchmark literature before the exact tier was built:

| Source | What it established | Where it lands here |
| --- | --- | --- |
| Torrejón & Ramos, [CoReMo 2.1](https://www.semanticscholar.org/paper/Text-Alignment-Module-in-CoReMo-2.1-Plagiarism-for-Torrej%C3%B3n-Ramos/84e09d5dc31e01f070c7dfb31170142e6e038414) (PAN 2013) | Contextual n-grams with odd/even skip-grams; fast at comparable quality; tolerant of single-word edits | Tier 1 is this family; skip-grams are tier 2 |
| Sánchez-Pérez et al., [PAN 2014/2015](https://ceur-ws.org/Vol-1180/CLEF2014wn-Pan-SanchezPerezEt2014.pdf) | TF-IDF sentence similarity; wins only on obfuscated reuse | Not used |
| [PAN 2025 generated plagiarism](https://arxiv.org/abs/2510.06805) | Exact matching misses LLM paraphrase; embedding alignment is the answer for that tier | Why a clean `scan` is not "no borrowed wording" |
| Schleimer, Wilkerson & Aiken, [winnowing / MOSS](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf) | Keep the minimum hash per window; the index shrinks with detection still guaranteed | Deferred: the full index fits in RAM at ~500 papers |

**Only deterministic checks may ever block a draft.** Embedding
similarity changes with `[enrich].embedding_model`, so it can only
advise. That gives three cumulative tiers:

1. **Exact.** The word-8-gram index, whole-corpus `scan`, gap-tolerant
   merge.
2. **Skip-gram.** Stemmed, stopword-filtered odd/even skip-grams,
   `chitragupta/core/overlap/skipgram.py`. Advisory: over a real
   15-chapter book, 2 of 27 findings were reuse a reviewer would act on,
   and tier 1 had already reported both.
3. **Embedding.** `chitragupta/core/review/verbatim_check/_embed_match.py`
   and its helpers. Not whole-corpus k-NN and a threshold, which the DF result
   argues against:
   - It compares each section only with the citekeys its dossier records.
   - It uses ~20-word overlapping windows, because at sentence level the
     one hand-verified paraphrase scored 0.55 against its source while
     unrelated sentences of the same paper scored 0.59-0.61 (windowed:
     0.71 against 0.40).
   - It runs a Smith-Waterman local alignment, so a finding has a span,
     and ranks the strongest alignment per section instead of
     thresholding.
   - It drops any alignment that an exact or skip-gram finding for the
     same paper overlaps.
   - It may never gate: `bench/bench_overlap_gate.py::eligible()` admits
     `exact` only.
   - A source's window vectors are cached, keyed by the model and the
     windows' own text ([What a scan costs](#-what-a-scan-costs)).

Deliberately not tiers: a cross-encoder reranker (it can only reorder
findings, and DF already suppresses the population it would rerank);
BERTopic (far too coarse for overlap); and suffix arrays or Greedy
String Tiling (pairwise, where a 1-vs-500 comparison needs the inverted
index anyway).

## 🔗 See also

- [CLI.md](CLI.md#-chitragupta-review-verbatim): flags and usage. Most
  drafting skills run `scan` as one of their own final checks;
  `review-digest` does not, because a digest is copied text by design
  ([VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)).
- [LADDERS.md](LADDERS.md): *ladder*, *rung* and *tier* as this project
  uses them. This is its one tier set whose options are not mutually
  exclusive ([ARCHITECTURE.md](ARCHITECTURE.md#-ladders-and-tiers)).
