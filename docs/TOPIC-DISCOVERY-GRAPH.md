# Improving the Chitragupta topic graph: display, interactivity and network analysis

Status: **reasoning document.**

**Written for** someone changing the webapp's Topics views (Corpus ›
Topics: Table, Graph, Path and Disagreements at `#/corpus/topics/<view>`,
`frontend/src/topics/`), the routes behind them, or the
`topic-graph` stage that feeds them.
[TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md) is the reference for how each
number is computed, and [web/EXPLORE.md](web/EXPLORE.md) is the tour of
what the views show. This page records the rules any change has to
keep, and the ideas that were weighed and not built.

---

## 1. The constraints

Four constraints govern every change to the graph views.

1. **The browser computes nothing from the domain.** Every cut, ring,
   path, partition, verdict and bridge comes from a route that calls the
   same core function as the terminal view (`build_discover()`, and
   `build_topic_graph()` for the whole graph). The screen lays out,
   draws, highlights and remembers what the reader chose.
2. **The surfaces agree.** The terminal and the webapp print from the
   same payload, so they cannot disagree. A shared case file under
   `tests/core/corpus/cases/` pins each stored computation to the same
   answers.
3. **The two edge families are never merged.** Overlap edges (shared
   papers) and semantic edges (cosine nearness) answer different
   questions, and their disagreement is itself a discovery cue. No view
   fuses them into one weight, one ring, one partition or one path length.
4. **Reproducible pictures.** The same artefact and the same settings
   give the same picture: a circle around each topic chosen, by
   `cytoscape-cise` with `randomize: false`, or by plain arithmetic for
   more than 80 topics; or the groups in a ring, by `cose` once one is
   open. Every setting is in the route's query, so a
   link reopens the same view.

---

## 2. What is stored, what is served, what the browser does

**The rule.** A number a reader could screenshot and quote in a paper is
a claim about the corpus, so the `topic-graph` stage computes it once
and stores it in `content/topic_graph.json`. A number that depends on
the reader's settings (the Groups cut, a number of steps, a family, an
origin or a least number of papers) is computed by the core when the
screen asks for it, never by the browser.

**Stored by the stage** (`chitragupta/core/corpus/enrich/topic_graph.py`):

| Field | What it holds | Computed in |
| --- | --- | --- |
| `edges_withheld` | pairs sharing a paper that failed the gate, with citekeys and p | `topic_graph.py` |
| `analysis` (per topic, per family) | degree, ego density, Burt's effective size and constraint | `topic_brokerage.py` (networkx) |
| `communities` (per family) | MCL partitions at every slider inflation, 1.2 to 4.0 | `topic_mcl.py` (numpy) |
| `paths` (per family) | next-hop matrices, one Dijkstra per topic | `topic_paths.py` (networkx) |

**Served on request.** The graph route returns topics, members, both
edge families, the merge tree, `uncovered` and each topic's brokerage.
It leaves out the three larger stored fields: `--why`, `--clusters` and
`--path` read them in the core, and the screen asks those views for
their answers. The Groups cut and the topics around the chosen ones, in
their order, are the core's `--groups` and `--around`.

**In the browser:** rendering, pan and zoom, type-ahead, the layouts, the
table's sort, listing the papers two topics both hold, and marking which
hops of a path leave the current filters (the stored next-hop matrices
span the whole graph, so the core's `--path` takes neither `--origins`
nor `--min-papers`).

**When a new field may be stored.** All three must hold:

1. it is a deterministic function of data already in the artefact
   (edges, members, hierarchy), with no new corpus read and no model;
2. the parameters that produced it are recorded beside it, so the number
   is reproducible from the artefact alone;
3. a case file pins it.

The precompute lives in `chitragupta/core/corpus/enrich/`. The discover
layer recomputes nothing the stage stored:
`chitragupta/core/corpus/discover/_data.py` only reads.

---

## 3. Ideas weighed and not built

Each of these was designed and left out. They are listed so that a
proposal can start from the recorded reasoning.

- **Stored seed coordinates (`xy`, `layout_params`).** Classical MDS over
  the centred topic centroids would give a layout whose distances mean
  centroid similarity. The graph route does not forward `centroid`, and
  the screen keeps the ungrouped layout as presentation, not as a corpus
  claim.
- **A parameter footer.** The gate's `p_value` and the semantic
  `neighbors` are in the artefact but not in the graph route, so the
  screen cannot print them. `discover --why` prints the gate threshold.
- **PageRank and betweenness in `analysis`.** The stored brokerage
  covers degree, ego density, effective size and constraint only.
- **A relax layout (`cytoscape-fcose`).** One more npm package in the
  canvas chunk, beside `cytoscape-cise`.
- **Origin as border style.** Origin is node colour today. Border style
  would free the fill for cluster membership and survives colour-vision
  differences better.
- **Semantic zoom for labels.** Labels that vanish below a zoom level and
  cluster labels that replace them.
- **A faint layer of withheld edges** drawn behind everything,
  toggleable.
- **Scoring the hierarchy cut against gold.**
  `bench/topic_cluster_eval.py` scores the MCL inflation against the
  `[[group]]` records in `content/topic_gold.toml`. The default cut of
  roughly eight groups is not scored.

---

## 4. Could networkx replace cytoscape.js?

For computation, it already has where it matters. The stage uses
networkx for brokerage and paths, numpy for MCL and scipy for the
hypergeometric gate and the merge tree. MCL is not in networkx, which is
why `topic_mcl.py` has its own loop, pinned by `mcl_cases.json`.

For rendering, no. networkx draws static matplotlib figures. The
interactive canvas (compound nodes, collapse, hover, pins) is what
cytoscape.js is for, bundled from npm into the graph view's own chunk.
The screen uses the `cytoscape-cise` layout for the topics around a
choice, with two corrections of its own: the chosen topic goes to the
middle of its circle, and circles with no link between them stand side by
side. For more than 80 topics it computes plain circles instead, since
the layout takes seconds there and the page stands still meanwhile. It
uses `cose` for open groups.
