# 🔭 Per-citekey TL;DR: the written summary, and the abstract behind it

**Webapp twin:**
[TL;DR summaries and figures in the webapp](web/FIGURES-AND-TLDR.md).

Status: **reference.**

`chitragupta draft tldr` keeps a one-paragraph summary per citekey,
written by a person or a skill and cached beside a fingerprint of the
paper's parsed text. Where nobody has written one it falls back to the
authors' own abstract. This page says how, and why it never sends a paper
to a model. The commands are in [CLI.md](CLI.md#-chitragupta-draft-tldr).

## 📦 What's built

`chitragupta/core/draft/tldr.py` is a `write`/`show` pair over a JSON
file at `content/tldr/<citekey>.json`:

```bash
echo "This paper proposes ..." | chitragupta draft tldr write smith2024
chitragupta draft tldr show smith2024
chitragupta draft tldr show smith2024 --json
```

`write` reads a summary on stdin and stores it. **No LLM call happens
inside this module, ever.** The fingerprint is a `sha256` of the current
parsed text (`content/parsed/<citekey>.txt`), not of the PDF, because a
backend switch or `--reparse` can change the text without the PDF moving.
`show` recomputes it on every read and marks a summary `[STALE]` once the
paper is re-parsed. It answers with one of four `source` values:

| `source` | Meaning |
| --- | --- |
| `human` | somebody wrote a TL;DR; `stale` reports it against the current parse |
| `abstract` | nobody did, so the authors' own abstract stands in; never stale |
| `none` | nobody did, and no abstract passed [the guards](#-the-three-guards-and-what-each-one-cost): "abstract not available" |
| `unknown` | nobody did, and there is no passage sidecar, so nothing can tell |

`none` is about the paper; `unknown` is about how it was parsed. The
`pdftotext` backend resolves no reading order and writes no passage
sidecar. A re-parse with `[parser].backend = "docling"`, or `chitragupta
enrich --stages docling`, writes one. A citekey the ledger does not hold
reads as `unknown` too.

## 🏗 Why it lives where it lives

`content/tldr/`, not `content/dossiers/` or `content/ledger.sqlite`:

- **Not the corpus layer.** A written summary may be LLM output, and
  [SOUL.md](../SOUL.md) says the corpus layer "has no LLM and no
  judgment calls." For the same reason `corpus ledger` never shows one.
- **Not a dossier.** A summary belongs to a citekey, not to one draft.

## 🔍 The abstract fallback

`chitragupta/core/corpus/passages/_abstract.py` finds the authors' own abstract
in the citekey's passage sidecar and returns it verbatim. Nothing is
summarised or rewritten, so nothing can be hallucinated. It resolves an
abstract for **318 of this project's 498 parsed documents (63.9%)**; the
other 180 report `none` or `unknown`.

### 📐 Why the passage sidecar and not the flattened text

A regex over the flattened text has the same recall (337 of 498 against
342), but "stop at the next `section_header`" is a structural fact where
"stop after N words" is a guess. The sidecar is read for that precision,
which is also why the shipped 318 is *lower* than the regex's 337: the
gap is what the guards withhold. The enrichment sidecar is read first,
then the one a sync wrote.

### 🏷 Docling has no abstract label

Docling labels every item, but no label means "abstract", so the openers
are matched on *text*: `Abstract` alone as a `section_header`, or opening
a paragraph that runs into the abstract (`Abstract At the heart of a
digital twin is...`). The second form is 210 of the 342 found, which is
why a heading-only scan finds just 133.

### ⚖ The three guards, and what each one cost

The guards withhold rather than trim, because the errors are unequal: a
false negative costs a reader one `less content/parsed/<citekey>.txt`;
a false positive publishes something as though the authors wrote it.
Each is set by measurement on the 498, against an observed failure:

| Guard | Set at | The failure it answers |
| --- | --- | --- |
| `MAX_LEAD_ITEMS` | 40 | Two papers matched an inline `Abstract` at items #155 and #93, both capturing class-diagram text. Genuine openers sit at median item #5 (inline) or #7 (heading), p90 #21 |
| `MAX_BODY_ITEMS` | 3 | Five documents opened with a correct abstract and ran on, because no `section_header` and no `Keywords` line arrived to stop them; one swallowed 1442 words |
| `MIN_BODY_WORDS` / `MAX_BODY_WORDS` | 40 / 400 | A length sanity check on the result. The longest genuine abstract here is 321 words and the p90 is 243, so anything past the ceiling means the stop rule failed |

- **The body cap counts items, not words**, so a correct abstract before
  a runaway is kept.
- **The floor is 40, not 60**, because one real abstract is 58 words.
- **One real detection is knowingly lost**: a chapter abstract at item
  #407 of a whole-book PDF, outside the lead window. Chapter-in-book PDFs
  are the known cost.

The precision claim rests on 19 detected bodies read by hand: every one
between roughly 60 and 300 words was a genuine, correctly bounded
abstract, and all four false positives and five runaways fell outside
that band.

### ♻ Why it is derived on every read and never stored

Caching an extracted abstract would *create* the staleness the
fingerprint exists to detect. So the stored file holds only `citekey`,
`summary` and `fingerprint`, and only `write` creates it. A written
summary wins, because a person's words cannot be recovered once lost and
an abstract can always be read again.

### 🧷 Why a verbatim abstract is not the extractive summary this rejects

An extractive summary stitches sentences from different sections, which
leaves dangling references ("this approach", "as shown in Fig. 3") that
no tuning fixes. The abstract is one **contiguous** span its authors
wrote to stand alone: up to three consecutive paragraphs, ending at the
next heading.

## 🚫 What is declined: whole-paper summarisation

Sending a paper with no detectable abstract whole to an LLM for 100-120
words is **declined**, not deferred
([FEATURE-ROADMAP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/FEATURE-ROADMAP.md#-what-is-deliberately-not-proposed)
carries the row). The reasons follow, so whoever reopens it need not
re-derive them.

### 📈 Measured: the papers without abstracts are the long ones

| | no-abstract set | whole corpus |
| --- | ---: | ---: |
| median | 10,696 w | 8,299 w |
| p90 | 27,961 w | -- |
| max | 135,149 w (~176k tokens) | 38,841 w |

Standards deliverables, project reports and theses both skip an
abstract *and* run long. Their whole text is **4.92M input tokens**,
roughly $10 on Sonnet 5 or $26 on Opus 5, recurring whenever a
citekey's parsed text moves (11.7M for all 498 documents).

### ⚙ Why no reduction step would have rescued it

The cheaper design feeds the model the ~600 words of chunks nearest the
document's embedding centroid. It was rejected, heaviest reason first:

1. **It breaches the dependency boundary.** It needs
   `sentence_transformers`, which stays behind the `enrich` extra, and
   `tldr` must run under bare `python3`
   ([ARCHITECTURE.md](ARCHITECTURE.md#-which-interpreter-and-why)).
2. **A centroid is weakest on long documents.** It picks the *typical*
   chunk: a contribution stated once loses to filler stated forty times.
3. **The long-document literature argues for seeing everything.** Koh
   et al.'s *An Empirical Survey on Long Document Summarization* (ACM
   Computing Surveys 55:8, 2022) reports that the layout bias that makes
   prefixes work is *absent* in long documents (uniformity 0.89-0.93 long
   against 0.78-0.86 short). It is cited as prose because it is not in
   this corpus.

### 🧩 The three things it would have needed first

- **A home for acceptance.** [SOUL.md](../SOUL.md) requires a human to
  accept anything abstractive. There is no `tldr accept` and no answer to
  who reads 160 machine summaries.
- **Provenance on the stored file**: `source: human|llm` and
  `accepted: bool`.
- **One subagent per paper.** One session cannot carry 4.92M tokens
  without compaction silently degrading later summaries.
