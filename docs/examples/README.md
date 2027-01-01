# 📂 Examples

Status: **reference.**

Every file under `sample-project/` is a real output of the real pipeline,
run against the five synthetic sample papers in
`sample-project/papers/`. The documentation quotes these files
throughout; this page is the map.

- **The sources are synthetic.** The five "papers" were written purely
  as sample sources (each carries a notice; all are CC0), so their claims
  are illustrative, not scholarship. The *machinery* is real: every
  artefact came out of a real `corpus sync`, a real `draft gate` pass,
  real review aids and real renders.
- **The drafts were written the way the pipeline writes drafts**: from
  logged retrieval over this corpus, citing only citekeys the ledger
  holds, each under 1,000 words.

Three more directories sit beside it:

- [`dossiers/`](dossiers/README.md) is **not** pipeline output. It holds
  hand-written `scope.md` and `outline.md` files, one pair for each genre
  but the verbatim digest, plus a book's `spec.md`: the files *you* fill
  in, shown filled in, for the start-to-finish tutorials under Writing.
  They contain no citekeys.
- [`codex/`](codex/README.md) and [`opencode/`](opencode/README.md) each
  hold one survey drafted end to end by that harness driving a local
  model, over the same five papers: the inputs, the prompt, the script
  that ran, and everything the run wrote, unedited. They include where
  the model left the skill's path. [LOCAL-MODELS.md](../LOCAL-MODELS.md)
  compares them.

## 🗺 The sample project, artefact by artefact

| Path (under `sample-project/`) | What it is | The document that explains it |
| --- | --- | --- |
| [`papers/bibliography.bib`](sample-project/papers/bibliography.bib) + `papers/files/*.pdf` | the whole input universe: five entries, five PDFs | [IMPORT-CORPUS.md](../IMPORT-CORPUS.md) |
| [`content/drafts/dt-overview/survey.md`](sample-project/content/drafts/dt-overview/survey.md) | a literature survey (gate-passed, referenced) | [GENRE.md](../GENRE.md) |
| [`content/drafts/dt-overview/staleness-tutorial.md`](sample-project/content/drafts/dt-overview/staleness-tutorial.md) | a hands-on tutorial; every step was executed for real before presenting | [GENRE.md](../GENRE.md) |
| [`content/drafts/dt-overview/staleness-chapter.md`](sample-project/content/drafts/dt-overview/staleness-chapter.md) | an undergraduate textbook chapter | [GENRE.md](../GENRE.md) |
| [`content/drafts/dt-overview/trust-chapter.tex`](sample-project/content/drafts/dt-overview/trust-chapter.tex) | a thesis chapter fragment (`\citep`, no preamble) | [GENRE.md](../GENRE.md), [RENDERING-FLOW.md](../RENDERING-FLOW.md) |
| `content/dossiers/dt-overview/<stem>/` | each draft's dossier: scope, kept evidence with `claim:`/`quote:`, rejected candidates, logged retrieval, sections, steering, revisions | [DOSSIER.md](../DOSSIER.md), [DRAFT-ITERATION.md](../DRAFT-ITERATION.md) |
| `content/review/dt-overview/<stem>.*.md` (+ `.json`; the `.tex` and `.pdf` renders `--write` also makes are gitignored) | the review layer's reports for each draft: provenance, verbatim, coverage, synthesis, uncited, quotation, support, and the merged agenda | [REVIEW.md](../REVIEW.md), [CITATION-PROVENANCE.md](../CITATION-PROVENANCE.md), [PLAGIARISM.md](../PLAGIARISM.md) |
| [`content/profiles/readers/cards/my-engineers.md`](sample-project/content/profiles/readers/cards/my-engineers.md), [`content/review/dt-overview/staleness-chapter.reader.md`](sample-project/content/review/dt-overview/staleness-chapter.reader.md) (+ `.json`) | a copy of the sample card `ece-me`, and what an agent reading the textbook chapter as that reader found | [PROFILES.md](../PROFILES.md) |
| `content/rendered/dt-overview/` | rendered outputs: the survey as PDF and Markdown, the thesis fragment as `\input`-ready `.tex` | [RENDERING-FLOW.md](../RENDERING-FLOW.md) |
| `content/specs/twin-basics/` | a signed book outline, its sign-off record, and one accepted unit (`units/ch-staleness.json`); the second unit is truthfully marked `unwritten` | [WRITE-A-BOOK.md](../WRITE-A-BOOK.md) |
| [`content/seed_topics.toml`](sample-project/content/seed_topics.toml), [`content/topics.json`](sample-project/content/topics.json), [`content/topic_seeds.json`](sample-project/content/topic_seeds.json), [`content/topic_set.json`](sample-project/content/topic_set.json), [`content/topic_graph.json`](sample-project/content/topic_graph.json) | the topic artefacts, from hand-written phrases through clustering to the derived graph | [TOPIC-MODELLING.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOPIC-MODELLING.md), [TOPIC-DISCOVERY.md](../TOPIC-DISCOVERY.md) |
| [`content/topic_gold.toml`](sample-project/content/topic_gold.toml), [`content/topic_gold_results.json`](sample-project/content/topic_gold_results.json), [`content/discover_digital_twin.txt`](sample-project/content/discover_digital_twin.txt) | a gold query set, its measured scores per resolution rung, and one `corpus discover` transcript | [TOPIC-DISCOVERY.md](../TOPIC-DISCOVERY.md) |

## 🔄 Regenerating the machine state

The ledger, parsed text, embeddings and caches are deliberately not
committed, because the pipeline *rebuilds* them. From
`sample-project/`:

```bash
bash regenerate.sh
```

It needs the `enrich` extra for the topic stages. After that, the
commands the documentation demonstrates run here, for example
`chitragupta corpus discover "digital twin"` and `chitragupta review
agenda content/drafts/dt-overview/survey.md`. This directory is also a
safe playground: nothing in it is anyone's real research.

## ⚠ One caveat worth reading before you copy numbers

Five papers is deliberately tiny, and two differences from a real corpus
show. The topic graph has **no shared-member edges**, because sharing a
paper between topics of size 2 and 5 in a five-paper corpus is what
chance predicts ([TOPIC-DISCOVERY.md](../TOPIC-DISCOVERY.md)). And the
gold-set scores in `topic_gold_results.json` are visibly imperfect.
