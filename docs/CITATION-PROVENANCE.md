# 📖 Citation provenance

**Webapp twin:** [Review a draft in the webapp](web/REVIEW.md).

Status: **implemented.**

**Written for** anyone reading a provenance report and deciding what to
do about a low-scoring claim. If you have a report open, the [worked
example](#-worked-example) and [the calibration
caveat](#-a-calibration-caveat-found-by-running-it) are the whole answer;
the rest is for whoever changes this feature.

It is a review aid: it reports for a human to judge and never blocks,
unlike `python -m chitragupta.draft gate`, which fails a draft whose
citekeys are not in the ledger. [REVIEW.md](REVIEW.md) covers the layer.

## ❗ The problem

For each citation in a draft, the gate answers "is this citekey real?".
The harder question is: **does the cited paper say this?** Answering it by
hand means reading the PDF until you find the passage. In practice that
does not get done, so a claim that drifted from its source ships.

### 💡 Why the existing tools don't cover it

`review coverage` asks the inverse: which of the sources retrieval
surfaced did the draft cite? The `verbatim` aid's `overlap <draft>
<citekey>` and `locate <citekey> "<phrase>"` take a citekey, so they
verify a suspicion you have already formed; they cannot tell you *which*
of a draft's forty citations deserve one. And `overlap` matches **exact
word n-grams (default n=8)**, right for catching borrowed wording but
wrong here: a correct paraphrase shares no 8-word run with its source and
scores zero, like a claim the source never made.

## 🎯 What it is for

The report goes through every citation of a draft and shows what in the
source supports it, worst match first, so you can go straight to the
doubtful ones.

## 🏗 What it does

```bash
python -m chitragupta.review provenance content/drafts/<slug>.md
```

This writes `<stem>.provenance.md` under `content/review/`, mirroring the
draft's path, with a `.json` sibling, and `.tex` and `.pdf` renders when
`pandoc` (and, for `.pdf`, LuaLaTeX) are available. It needs a synced
ledger and no venv. The sample project's
[`survey.provenance.md`](examples/sample-project/content/review/dt-overview/survey.provenance.md)
is one such report. A finding is one citekey in one sentence: a paper
cited in two sentences is scored against each, and one cited twice in a
sentence is scored once. Each finding gives:

| Field | Meaning |
| --- | --- |
| Draft location | Line number and the citing sentence or, where the citation sits in a table, a list or a heading (Markdown or LaTeX), that row, item or heading alone |
| Citekey | The key cited there |
| Score | The share of the claim's distinctive words found in the best-matching source passage |
| Band | **no support found** below 20%, **weak** below 50%, **supported** at or above ([CONFIG.md](CONFIG.md#-provenance----citation-support-bands) sets both) |
| Best-matching source passage | The span of that paper's text closest to the claim, quoted where the source has reading-ordered text |
| Page | Where that passage sits in the PDF |

In the webapp, a citekey in the draft shows this passage and opens the
paper at it ([web/REVIEW.md](web/REVIEW.md#-from-a-citekey-to-its-paper)).

A source that could not be read is listed with its reason, and its
citations score 0 because there was nothing to compare, not because the
claim is unsupported.

### ⚖ Design decisions

**Advisory, not a gate.** A lexical matcher cannot tell "this claim is
unsupported" from "this claim is supported in vocabulary the matcher
didn't recognise", and anything that blocks on that distinction would
train people to work around it. The gate avoids that by asserting only
what it can check exactly: ledger membership.

**Lexical overlap, not exact n-grams.** A paraphrase keeps most of its
content words, so counting the claim's distinctive words (stopwords
dropped by `passages.distinctive()`) lowers the score gradually, where
n-gram matching would drop it to zero.

**Source text and pages come from the passage ladder.**
`passages.source_passages()` picks the best text available for each
citekey, so a page is reported whichever parser backend produced
`content/parsed/`. [LADDERS.md](LADDERS.md#-ladder-1-evidence-passages)
has the four rungs: the enrichment sidecar, the corpus sidecar, the
parsed text split on form feeds, then a fresh `pdftotext -layout` run.
Only the first two yield a quotable passage.

**Stdlib only**, and deterministic.

## 🚫 What this deliberately does not do

**It does not judge whether the claim is true**, or whether the citation
is appropriate.

**It does not call an LLM.** A semantic matcher would be
non-deterministic and a new dependency, for output a human reads anyway.
(`review support` asks the same question of an entailment model.)

**It will not catch every drift.** A well-supported claim in different
vocabulary can score low, and a misrepresentation sharing vocabulary can
score high. The report is a reading order, not a verdict.

## 📄 The Docling provenance sidecar

Docling's document model carries full provenance: on a real 17-page
paper, **336 of 336 text items** had a page number, a bounding box and a
semantic label. `export_to_markdown()` discards all of it, so a sidecar
keeps it. Reading order is the part that matters here; nothing renders a
highlight from the bounding box.

### 💡 Reading order, and why it matters more than coordinates

`pdftotext -layout` preserves the *visual* arrangement of a page, not its
reading order. On a two-column paper that means two unrelated columns
share each output line:

```text
Ning and Wang provided an architecture of Future Internet    sequences transduce into different power management plan
of Things (IoT) using human neural network structure [10].   sequences. They used Moore's machine to represent power
```

Measured across a 10-paper sample:

| Papers | Long lines carrying two columns |
| --- | --- |
| 4 of 10 | **82%-89%** |
| 6 of 10 | 3%-9% (single-column; residue from tables) |

So roughly **40% of this corpus cannot yield a clean quotable passage**
from `pdftotext` text at all.

### ⚠ What this does and doesn't break

**Page-level locating survives interleaving.** A page is scored as an
order-independent bag of distinctive words, and splicing does not move
words to a different page, so it works on all ten papers.

**Passage quoting does not survive it.** On those four papers the
"best-matching source passage" would show two spliced half-sentences,
which is worse than nothing because it reads as evidence. The report
therefore quotes a passage only where a Docling sidecar supplies one,
and otherwise reports the page and the score without quoting.

## 📚 What the corpus layer keeps when it uses docling

With `[parser].backend = "docling"`, `corpus sync` keeps two things from
a parse that Markdown alone would lose:

- **Page boundaries**, written into `content/parsed/<citekey>.txt` as
  form feeds, so it has the same shape as `pdftotext`'s output. Checked
  on a real 51-page paper: 51 pages in the model, 51 segments in the
  file.
- **The structure**, in `content/parsed/<citekey>.passages.json`, the
  same records the enrichment layer's `docling` stage writes to its own
  directory. On that same paper: 592 records spanning pages 1 to 51,
  every one carrying both a page number and a bounding box.

A sidecar quotes the PDF *as parsed when it was written*, so it is
dropped before every re-parse instead of replaced after one. A switch
back to `pdftotext`, a failed parse, and a re-parse of an edited PDF all
end at "no sidecar", never at last week's sentences attributed to
today's document.

**Which backend to choose, then.** Choose `docling` if you want quotable
passages without running the enrichment layer; that is the only reason to
accept the slower parse
([PERFORMANCE.md](PERFORMANCE.md#-parserworkers----document-level-parallelism)).
`pdftotext` (the default) suits page-level locating and the fastest sync:
it reports a real page and refuses to quote.

One limit: a page carrying no Docling items contributes no form feed and
shifts the page numbers after it in the `.txt`. The sidecar records each
item's own page, so where the two disagree, the sidecar is right.

## 📝 Worked example

The [sample survey's
report](examples/sample-project/content/review/dt-overview/survey.provenance.md)
opens on its three worst citations of 20:

```markdown
## Summary

- 3 no support found
- 5 weak
- 12 supported

## Findings

### No support found

#### Line 88 -- `[@sample_ml_anomaly_2023]` (13% match)

> Across the sample corpus, the recurring finding is that twins succeed on honesty rather than sophistication: ...

Best match is on **page 1** of the source. The text for this citekey has no reading order ..., so the page is reported without quoting from it.
```

The sentence sums up five papers in the author's own words, so a low score
for each is expected: look, and leave it. With a Docling sidecar present,
the last line is replaced by the paragraph from the paper.

## ⚠ A calibration caveat, found by running it

Scores are comparable *within* a passage source, not across them. A
quoted paragraph is a far smaller haystack than a whole page, so the
same quality of support scores lower against a paragraph.

On one real 13-citation draft, the identical citations banded as **8
weak / 5 supported** with page-level fallback, and **12 weak / 1
supported** once Docling paragraphs were available. The matches did not
get worse; the denominator got smaller. This is why the bands are a
reading order and not a measurement.

## ✂ How a claim is cut from the draft

The claim a citation is scored against has a *correct size*: too small
matches nothing, too large dilutes the score.

### 📏 The unit is the block

Drafts are hard-wrapped, so a claim is reconstructed from its whole
block, then split into sentences with an abbreviation-aware splitter, so
`Fig. 1`, `e.g.` and `Smith et al. (2020)` do not end a sentence early.

A block is not everything between two blank lines: a citation in a table
cell would then take the **entire table** as its claim, cutting the
maximum score to roughly a quarter. So a table row and a list item are
each their own claim. A row is flattened to `cell -- cell -- cell`
prose, and a heading is not glued to the paragraph beneath it.

### 🧾 LaTeX follows the same rules

In a `.tex` draft, structure such as `\toprule` would otherwise reach the
scorer as content words. The rules mirror the Markdown ones, except that
a `tabular` row ends at `\\`, not at a newline.

| | Markdown | LaTeX |
| --- | --- | --- |
| Row | a `\|` line | text up to `\\` |
| Cells | split on unescaped `\|` | split on unescaped `&` |
| List item | `-`, `*`, `+`, `1.` | `\item` |
| Heading | `#`..`######` | `\chapter`, `\section`, `\subsection`, `\subsubsection`, `\paragraph` |
| Dropped as structure | the `\|---\|` separator row | `\begin`/`\end`, `\toprule`, `\midrule`, `\bottomrule`, `\hline`, `\cline` |

### 🔖 Narrative citations become an elision

Citation markup is removed before scoring. That is right for `[@key]`
and `\citep{key}`, which stand outside the sentence's grammar, but
`\citet{key}` *is* a noun phrase ("Smith et al. (2024)"), and deleting it
would quote back claims like "The vocabulary of sharpens the claim".

Narrative markers are therefore replaced by `[...]`, not by the
author-year text. The cited paper contains its own authors' names, so
substituting "Smith" would hand every narrative citation a hit unrelated
to the claim. `[...]` contributes no word to the score. Only `\citet` is
treated this way.

## 🧱 Where the code lives

The passage ladder, and the rule that a source with no reading order
reports a page and not a quotation, live in
`chitragupta/core/draft/passages.py`, because retrieval and the other
review aids read the same ladder: a snippet shown to a drafting agent and
a passage shown to a reviewer must not answer "what does this source say
here?" from different text. `core/review/citation_provenance.py` owns
which sentence carries a citation, how it scores, and how the report
reads.
