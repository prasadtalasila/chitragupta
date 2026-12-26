# 🕸 Topic discovery: from a phrase to the papers, the graph, and an overview

Status: **reference.**

This page explains how the corpus's topics are related, found and read. How
they come to exist is in
[TOPIC-MODELLING.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOPIC-MODELLING.md).
Read the worked session first; the passages on how each number is computed
are safe to skim.

The systems and papers this feature borrows from are not in your corpus,
so none has a citekey: each is named inline and listed at the end.
[INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md#-topic-discovery)
says what was taken from each and what was not.

## 🎯 What the feature is for

Start from a phrase, find the corpus's topics near it, see each topic's
papers, walk to linked topics, and take away an overview of verbatim
quotations to seed a draft. Every view has `--json`. No generative model
is used: embeddings, BM25, classic statistics and a cross-encoder scorer.
Every citekey shown comes from the ledger through the topic artefacts.

Two relations are kept distinct on purpose:

- **topic -> papers**: the members in `content/topic_set.json`, shown
  with their ledger entries.
- **topic <-> topic**: derived by the `topic-graph` stage, as two typed
  edge families never merged into one score. Their disagreement is itself
  a cue: two topics can share many papers while saying different things,
  or say the same thing while sharing none.

![Topic discovery: the two graphs](diagrams/svg/t2-topic-graphs.svg)

Putting papers and concepts in one graph follows MiniRAG (Fan et al.,
2025), with its LLM-driven entity extraction replaced by this project's
topic model and its storage by one JSON file, because a personal corpus is
hundreds of papers, not millions.

## 🧪 A worked session

This is the five-paper [sample project](examples/README.md), entries
trimmed. It commits a full transcript
([`discover_digital_twin.txt`](examples/sample-project/content/discover_digital_twin.txt)),
the graph it read
([`topic_graph.json`](examples/sample-project/content/topic_graph.json)),
and a gold set with its scores
([`topic_gold.toml`](examples/sample-project/content/topic_gold.toml),
[`topic_gold_results.json`](examples/sample-project/content/topic_gold_results.json)).

First, the map. A `seed` topic is a phrase someone named, and an
`emergent` one the topic model found:

```console
$ chitragupta corpus discover
5 topics over 5 papers

  topic-0                     emergent   3 papers  [twin, synthetic, sample, ...]
  topic-1                     emergent   2 papers  [twin, model, asset, ...]
  digital twin                seed       5 papers
  anomaly detection           seed       2 papers
  interoperability standards  seed       4 papers
```

`--origins` shows only some topics, by which file named the phrase:
`seed` (`content/seed_topics.toml`), `keyword` (`content/keywords.toml`,
from the `extract-keywords` stage), `corroborated` (both) or `emergent`
(neither). A corroborated topic is shown by `seed` and by `keyword` too.

Then one topic. Every paper carries its ledger entry and the other topics
it belongs to, and each linked topic arrives with its evidence:

```console
$ chitragupta corpus discover "digital twin"
digital twin  (seed, 5 papers)

  [0.55] A. Author and B. Builder, "Digital Twins: Definitions, Distinctions, ...
         also in: topic-1, interoperability standards
  ...

linked topics:
  semantically near: anomaly detection  (0.64, bridge: sample_dt_factory_2022 <-> sample_dt_factory_2022)
  semantically near: interoperability standards  (0.88, bridge: sample_dt_factory_2022 <-> sample_dt_factory_2022)
  ...
```

The view ends with the stored brokerage numbers per edge family
([EXPLORE-CLI.md](EXPLORE-CLI.md#-one-topic) shows a richer case).

No overlap edge is listed, although "digital twin" shares four papers with
"interoperability standards". It holds all five papers of the corpus, so
chance predicts that, and the gate described below withheld the edge
(p = 1.00). `corpus discover --why` prints the reason. On a real corpus
that keeps two large topics from being linked merely for being large.

The same command answers the inverse question, and prints JSON:

```console
$ chitragupta corpus discover --paper sample_dt_sync_2023
C. Chen and D. Devi, "State Synchronisation Strategies for Operational Digital Twins," ...

topics:
  [0.39] topic-0
  [0.32] digital twin
  [0.25] interoperability standards

$ chitragupta corpus discover "digital twin" --json | jq .resolved_via
"exact"
```

A phrase the corpus cannot place falls back to paper search, labelled as
such and never presented as a topic; each hit names its topics.

## 📦 The topic graph file, and when to look inside it

You normally never open `content/topic_graph.json`: `corpus discover` and
the webapp read it for you. `chitragupta enrich --stages topic-graph`,
the seventh and last stage, writes it from the topics earlier stages
found. The stage is skipped when they are missing, and fails when they
were built under a different embedding model or method; either way it names
the stage to re-run.

```json
{
  "model": "...",
  "n_docs": 497, "n_topics": 53,
  "p_value": 0.01, "neighbors": 5,
  "corpus_mean": [0.0],
  "topics": [{"label": "digital twin", "provenance": "seed",
               "size": 12, "centroid": [0.0],
               "analysis": {"overlap": {"degree": 4, "ego_density": 0.33,
                                         "effective_size": 2.7,
                                         "constraint": 0.41},
                             "semantic": {"...": "same shape"}}}],
  "edges_overlap": [{"a": "...", "b": "...", "jaccard": 0.21,
                      "overlap_coeff": 0.83, "p_value": 0.0004,
                      "shared": ["citekey1", "citekey2"]}],
  "edges_withheld": [{"a": "...", "b": "...", "p_value": 0.83,
                       "shared": ["citekey3"]}],
  "edges_semantic": [{"a": "...", "b": "...", "similarity": 0.74,
                       "bridge": ["citekeyA", "citekeyB"]}],
  "hierarchy": [{"id": "node-0", "a": "...", "b": "...",
                  "distance": 0.31}],
  "communities": {"overlap": "...", "semantic": "..."},
  "paths": {"overlap": "...", "semantic": "..."}
}
```

Beyond the two edge families and the merge tree, the stage stores:

- `edges_withheld`: each pair sharing a paper that failed the gate, for
  `--why`.
- `analysis` on each topic: degree, ego density, and Burt's effective
  size and constraint, separately for each family.
- `communities`: Markov clustering of each family at every inflation
  from 1.2 to 4.0 in steps of 0.1, for `--clusters`.
- `paths`: next-hop matrices per family, for `--path`.

Keys are topic **labels**, never topic ids, which are unstable across
runs. Everything is derived once and read many times, FlashRAG's
convention (Jin et al., 2024).

## 🔗 Overlap edges: shared members, gated by surprise

An overlap edge links two topics that share more papers than chance
predicts. Three decisions shape it:

- **Both Jaccard and the overlap coefficient travel on every edge.**
  Jaccard (`|A∩B| / |A∪B|`) punishes size imbalance: a seed topic
  capped at `[enrich].seed_topic_max_papers` inside a 40-paper emergent
  cluster scores 0.15 despite full containment. The overlap coefficient
  (`|A∩B| / min(|A|,|B|)`) reads it as a sub-topic, scoring 1.0, but
  alone loses the symmetric reading. Neither is the gate.
- **The gate is a hypergeometric tail test, not a weight floor.** The
  edge survives when the probability of sharing at least this many
  papers by chance (drawing `|B|` papers from `n_docs` with `|A|` of
  them marked) is below `[enrich].topic_graph_p_value`, the test
  gene-set enrichment analysis uses for the same question. A weight
  floor must be re-tuned per corpus; a significance level need not.
- **`shared` names the citekeys**, so real papers explain every overlap
  edge.

## 🧲 Semantic edges: best-match cosine, mutual top-k

Two topics can be about the same thing and share no papers (review
articles and case studies, say). Three decisions shape a semantic edge:

- **Average best-match, not centroid-to-centroid**, because an HDBSCAN
  cluster's centroid can sit outside it. Each member of A is scored by its
  best cosine against B's members and the two directions' averages are
  symmetrised: BERTScore's greedy matching (Zhang et al., 2020) applied to
  papers.
- **Mean-centred space.** On a corpus about one subject every raw vector
  shares a large common component and cosines bunch together; centring
  removes it. The artefact stores `corpus_mean` so the reader can centre a
  query the same way.
- **Mutual top-k selection** (`[enrich].topic_graph_neighbors`): an
  edge survives only when each topic ranks the other within its top k.
  A global floor floods the dense region of topic space or starves the
  sparse one. A pair at or below zero is never an edge: with few topics
  every pair is in the top k, and an anti-correlated pair is not near.
  Each edge carries `bridge`, the closest pair of papers across it,
  which is one paper twice when both topics hold it.
- **The same choices on every run and host.** Ranking neighbours and
  picking a bridge compare cosines rounded to six places; a tie goes to
  the label or citekey that sorts first. Float noise between a GPU and a
  CPU run, or between two runs, never picks another bridge or edge. Two
  runs on one host write the same file byte for byte; a CPU and a GPU run
  still differ in the trailing digits of stored floats, because their
  embeddings do, and stored floats are not rounded.

## 🌳 The hierarchy

An agglomerative merge tree over the topic centroids
(`scipy.cluster.hierarchy.linkage`, average linkage, cosine distance):
which topics are siblings under a broader theme. A topic holding every
paper centres to zero, so its `centroid` is stored empty and it stays out
of the tree: any cosine against it would be rounding noise. So
`corpus discover --groups` and the webapp's Topics screen always show
such a topic as a group of its own, whatever number of groups is asked
for. It does not use
BERTopic's `hierarchical_topics()`, which needs the fitted model that no
stage keeps, and covers emergent topics only.

## 📖 The reader: `corpus discover`

One corpus-layer verb, many views, all with `--json`.
[EXPLORE-CLI.md](EXPLORE-CLI.md) is the worked tour, with [every
command](EXPLORE-CLI.md#-the-command-map), and
[CLI.md](CLI.md#-chitragupta-corpus-discover) the per-flag reference.

The reader computes no topic and no edge. It resolves a phrase, joins the
ledger's entries and displays, so it stays in the corpus layer at tier 1
and upgrades its semantic rung only when the enrich extra is installed.

The drafting layer reads this layer's output, never the other way round,
so `corpus discover` works with no draft in the project.
`python -m chitragupta.draft dossier discover --topic "digital twin"`
lists a topic's papers with the drafts that kept or rejected each, and
`--topics` gives every label's used (kept or cited), rejected and unused
counts
([DOSSIER.md](DOSSIER.md#-questions-across-every-dossier-dossier-discover)).

## 🪜 The resolution ladder

![Topic discovery: the resolution ladder](diagrams/svg/t1-discovery-ladder.svg)

Four rungs, best first. The output names the one that fired
(`resolved_via`), because that separates a topic from a plausible guess:

1. **exact**: case-insensitive equality against topic labels.
2. **fuzzy**: `difflib` near-match at a 0.75 cutoff, for typos only;
   difflib's default 0.6 accepts matches a reader would call wrong.
3. **hybrid**: Reciprocal Rank Fusion of BM25 over each topic's own
   vocabulary (label plus c-TF-IDF terms) and the query embedding's
   cosine against the stored centroids. RRF
   (`score = Σ 1/(60 + rank)`; Cormack, Clarke and Büttcher, 2009) is
   rank-based, so the two scores never need calibrating. The rung
   claims the phrase when the best centroid cosine clears
   `[discover].min_similarity` *or* the query hit a topic's vocabulary;
   the floor gates only the semantic evidence.
4. **search**: paper search, clearly labelled, each hit with its topics.

Fusing a lexical and a dense ranking by rank is LlamaIndex's
`QueryFusionRetriever` pattern, without its LLM query expansion.

Without the enrich extra, or with an embedding model that will not load
(typically no cached checkpoint and no network), the semantic half is
skipped with a one-line note and the rung degrades to BM25 alone, never
silently.

A phrase whose paper search also returns nothing exits 1 and names the
known topics on **stderr**, like an absent artefact or a citekey in no
topic. Flags that do not go together exit 2. Under `--json` stdout carries
a document, a refusal's too.

## 🎯 The precision tier

Two additions sit on top of the hybrid rung:

- **Cross-encoder rescoring.** With `[enrich].rerank` on, the fused
  candidates are rescored by the cross-encoder the embed index uses
  (`[enrich].rerank_model`), over (phrase, topic-vocabulary) pairs.
  Reading both together, it catches term overlap without relevance, which
  two separate vectors cannot. This is OpenScholar's (Asai et al., 2024)
  recall-then-precision cascade sized down to a topic list. It reorders
  only, never adds a candidate, and degrades with a note as the semantic
  half does.
- **A topology-ranked neighbourhood.** When the hybrid rung places a
  phrase near several topics, the view adds a `neighbourhood` ranking:
  personalised PageRank seeded from every candidate, each edge weighing
  the stronger of its overlap and semantic readings. This is MiniRAG's
  topology-based scoring without its LLM step.

## 📝 The overview file (`--out`)

`--out FILE` also writes the topic view as Markdown, raw material for a
new draft: the papers, the linked topics and up to five **representative
snippets**.

Snippets are *selected, never generated*: sentences of 40 to 400
characters from member papers' parsed text, ranked by cosine to the topic
centroid, quoted verbatim with their citekeys (FlashRAG's extractive
refiner). There is no summary, because one that asserts a claim no paper
made is in the same failure class as a fabricated citekey. Without the
enrich extra the section says snippets cannot be ranked; when no member
has parsed text it says that.

## 📏 The gold set

`bench/topic_discovery_eval.py` scores the ladder against a gold file you
write yourself (`content/topic_gold.toml`, template at
`assets/style/topic_gold.toml.example`): phrases you would type, each with
the topics (and optionally the citekeys) it should reach. It reports
hit@1, recall@5, MRR and NDCG@5 for query->topic and member-recall for
topic->paper, **overall and per resolution rung**, because a floor change
moves queries between rungs and an overall mean would hide that.

`[[group]]` records in the same file name **topics that belong
together**, and `bench/topic_cluster_eval.py` scores the stored Markov
clustering against them, per edge family and inflation. The score is
**pairwise over the gold-covered topics only**, because grouping gold is
partial by design and a metric such as adjusted Rand wants a complete
partition.

On the real 131-topic corpus (21 topics in six groupings) the two
families disagree about the best inflation: paper-sharing peaks well
above the shipped 2.0, semantic nearness at 2.0 itself.

Measuring every configuration against a small labelled set is legacy
AutoRAG's method, without its LLM-generated questions: hand-writing ~40
queries for a corpus you know is cheaper and more trustworthy. The shipped
`[discover].min_similarity`, 0.35, is a starting point. Re-run the script
after changing it.

## 🗣 In plain terms: the two families and the inflation dial

**The two kinds of line**, never mixed:

- An **overlap** edge (drawn solid) means two topics *share actual
  papers*: three of your PDFs belong to both, say. Its evidence is a
  list of citekeys.
- A **semantic** edge (drawn dashed) means two topics *talk about
  similar things*, even if no paper belongs to both. Its evidence is the
  closest pair of papers across the gap.

Two topics that sound alike but share no papers mark a connection that no
paper in your corpus makes yet.

**MCL, the grouping method.** Markov CLustering lets a random walker
step along edges, preferring strong ones; it gets trapped in densely
connected regions, and each trap is a cluster. It needs no cluster count
in advance, and the same input always gives the same answer.

**Inflation, MCL's one dial**, sets how hard the flow is sharpened. High
inflation gives many small, tight clusters; low gives fewer, bigger,
looser ones: 131 topics in ten broad areas, or forty fine ones.

**Why there are two clusterings at one dial.** Clustering runs once per
edge family, never on a merged graph, and the two families disagree
about the best inflation (previous section).

## 🖼 Seeing the graph

The webapp's **Corpus › Topics** draws the graph as a table or a canvas,
with views for the path between two topics and for the families'
disagreements ([web/EXPLORE.md](web/EXPLORE.md)). It reads the same
artefacts as the terminal, so the two cannot disagree.

## 🚫 Alternatives considered

| Rejected | Why |
| --- | --- |
| One fused topic-topic score | The two families answer different questions; merging destroys the disagreement signal |
| A weight floor on overlap edges | A per-corpus knob; the significance test needs none |
| Centroid-to-centroid semantic edges | Non-convex clusters; best-match respects shape at trivial cost |
| Soft-membership set similarity | The edge stops being explainable by naming papers |
| Earth-mover's distance between member sets | Cost and opacity with no added explanation, at this scale |
| UMAP-space distances | UMAP distorts global distances by design |
| Edges stored in the ledger | Derived corpus artefacts are JSON under `content/`; the CLI opens the ledger read-only on purpose |
| Score-interpolation fusion in the ladder | Needs calibrating BM25 against cosine; RRF is rank-based and needs nothing |
| LLM query expansion before retrieval | The one part of the borrowed fusion pattern that needs a generative model at query time |
| Citation-count priors on members (OpenScholar uses one) | Needs an external API per query; the `.bib` is a closed universe by design |
| Abstractive topic summaries | The same failure class as a fabricated citekey; discovery output is extractive or it is not emitted |

## 📚 Sources

- Asai, A., He, J., Shao, R., Shi, W., Singh, A., Chang, J. C., Lo, K.,
  Soldaini, L., et al. (2024). *OpenScholar: Synthesizing Scientific
  Literature with Retrieval-Augmented Language Models.*
  <https://arxiv.org/abs/2411.14199>, repo
  <https://github.com/AkariAsai/OpenScholar> (Apache-2.0).
- Cormack, G. V., Clarke, C. L. A., and Büttcher, S. (2009).
  *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank
  Learning Methods.* SIGIR 2009.
  <https://doi.org/10.1145/1571941.1572114>
- Fan, T., Wang, J., Ren, X., and Huang, C. (2025). *MiniRAG: Towards
  Extremely Simple Retrieval-Augmented Generation.*
  <https://arxiv.org/abs/2501.06713>, repo
  <https://github.com/HKUDS/MiniRAG> (MIT).
- Jin, J., Zhu, Y., Yang, X., Zhang, C., and Dou, Z. (2024).
  *FlashRAG: A Modular Toolkit for Efficient Retrieval-Augmented
  Generation Research.* <https://arxiv.org/abs/2405.13576>, repo
  <https://github.com/RUC-NLPIR/FlashRAG> (MIT).
- LlamaIndex (run-llama). *QueryFusionRetriever* and the
  property-graph index.
  <https://github.com/run-llama/llama_index> (MIT).
- Marker Inc. *AutoRAG* (the archived 1.x AutoML-for-RAG tool, not the
  2.x agent). <https://github.com/Marker-Inc-Korea/AutoRAG>
  (Apache-2.0).
- Zhang, T., Kishore, V., Wu, F., Weinberger, K. Q., and Artzi, Y.
  (2020). *BERTScore: Evaluating Text Generation with BERT.* ICLR
  2020. <https://arxiv.org/abs/1904.09675>
