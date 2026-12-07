# 🕸 Explore the graph in the webapp

Status: **how-to.**

What the webapp's Topics views do, under **Corpus › Topics**, for
whoever is deciding where the next draft starts.
[TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md) is the reference for how every
number is computed;
[EXPLORE-CLI.md](EXPLORE-CLI.md) is the terminal twin, and each view
below names the command that answers the same question there.

The screenshots come from the five-paper
[sample project](examples/README.md) this repository commits, so a
five-topic graph stands in for a large one throughout. They were taken
before 9.2.0, when Topics was a screen of its own with a **Table |
Graph** switch in its header. The Corpus menu replaces that switch, and
Path and Disagreements are views of their own now; the table, the
canvas and Details still look as the pictures show.

## 🧾 Getting the views in front of you

```console
chitragupta webapp
```

Open the link it prints, then **Topics** on the landing page, or
**Corpus** and then the **Topics** group in its menu. Nothing in these
views writes to the project: every answer is a read of the topic
artefacts. [WEBAPP.md](WEBAPP.md) describes the Corpus screen around
them.

The Topics group holds four views of one state:

| View | Address | What it shows |
| --- | --- | --- |
| **Table** | `#/corpus/topics/table` | a sortable list of topics, grouped under the Groups cut, and **Seed topic matches** below it |
| **Graph** | `#/corpus/topics/graph` | the same topics on a canvas |
| **Path** | `#/corpus/topics/path` | two pinned topics, the path between them or why they share no edge |
| **Disagreements** | `#/corpus/topics/disagreements` | the disagreement grid, asked for on arriving |

Moving between them in the menu changes the view and nothing else:
pins, filters, the cut, the selected topic and the search text all
carry over, and the table's sort and the canvas's zoom and pan are kept
for when you come back. All of it is in the address too, so a reload or
a shared link opens the same state. The old addresses still work:
`#/topics` opens the Table and `#/topics/graph` the Graph, each with its
query kept. Details for whatever you chose sit in a split beside each
view, which becomes two tabs, the view's and **Details**, where two
halves of 380px do not fit. The Agent keeps its own column, as on every
screen.

![The table view on a phone: the switch above the table, the Nodes,
Edges and Groups controls, and topics grouped under a cut of
two](images/discovery/phone.png)

*Sample project, 390px wide, before 9.2.0.* On a phone the Corpus
screen's tabs are Corpus (the menu), View and Agent. The table scrolls
sideways for its last columns, and Details is a tab beside the view.

## ⚖ What the pipeline computes, and what the webapp computes

Every analytic is computed once, in Python, by the `topic-graph`
enrichment stage and stored in `content/topic_graph.json`. The webapp
asks the server for each answer, and the server runs the same code as
`corpus discover`, so the screen and the terminal agree to the digit:

- `GET /api/corpus/discover/graph` returns the whole graph the screen
  draws: topics with their papers, terms, origin and the stored
  reading of their brokerage, both edge families, the merge hierarchy
  and the uncovered papers;
- `GET /api/corpus/discover` answers every other question, as
  `corpus discover --json` does with the same parameters: the Groups
  cut, a topic, its hop rings, a path, why there is no edge, the
  disagreement grid, a paper's topics and the bridges between opened
  topics.

**Computed in the browser**, because it depends on the live view, not
the corpus:

- the layout (a circle refined by `cose`, or rings around the pins),
  and the bundling of a closed group's edges into one per group pair
  and family;
- click-to-latch focus: a click holds a topic's neighbourhood bright
  while you read Details, a hover previews another's, and Esc lets go
  (it first closes an open type-ahead, then clears the search box, and
  never touches a pin);
- marking which hops of a path leave the Nodes filter, since a path is
  always walked over the whole graph (`--path` refuses `--origins`).

An artefact that lacks a stored field is refused, as the terminal
refuses it, naming `chitragupta enrich --stages topic-graph`; the
screen never computes the missing field itself.

## 🗺 The grouped opening view

![The graph view opened at a cut of two groups: two grey boxes with
their member counts and one bundled edge between
them](images/discovery/grouped.png)

*Sample project, Groups at 2.* A large graph drawn loose is a hairball,
so the Table and the Graph open at a cut of the stored merge tree of
about eight groups. In the table each group is a heading over its topics, which
folds and unfolds; on the canvas each closed group is a grey box with
its member count. Edges between boxes are bundled, one per group pair
per family, solid for shared papers and dashed for semantic nearness,
never fused. Click a box to list its members in Details;
double-click to open it in place.

When the corpus has papers no topic holds, an **Uncovered · N** button
in the Table's and the Graph's toolbar lists them, each linking to the
reader; it hides itself when there are none. Details also holds the
stored **Merge hierarchy** when nothing is chosen.

**Terminal:** `chitragupta corpus discover`, and `--groups 8` prints
this very cut.

## 🎚 The resolution slider

![The table under a cut of three groups, the Groups slider at 3 in the
toolbar](images/discovery/resolution.png)

*Sample project, Groups at 3.* The Groups slider walks the same merge
tree from one group to one per topic; every position is a cut of the
stored hierarchy, so a position always gives the same groups. The
server is asked for the cut when you let go of the slider, not on every
step, and the readout says when the tree cannot give the number you
asked for. Slide until the part you care about is its own group, then
open it.

**Terminal:** `chitragupta corpus discover --groups N`.

## 🞋 Pinning topics: the ego view

![The graph view with "digital twin" pinned at the centre, every other
topic one hop out, and its papers, brokerage and linked topics in
Details](images/discovery/ego-rings.png)

*Sample project, "digital twin" pinned and selected.* In the Table or
the Graph, type in the search box: in the table it filters the rows by
label and topic terms; on the canvas it offers matching topics, and
Enter pins one as a chip. In the table, tick a topic's **Pin** box. Pins
compose, and grouping is suspended while anything is pinned: the canvas
lays every topic out in rings by its hop from the nearest pin, and the
table gains a **Hop** column. **Show** chooses one hop ("what is next to
this"), two ("what would a chapter around this have to cover") or
everything reachable. Click a topic, in either view, for Details: its
papers with their ledger entries, each linking to the reader, its stored
brokerage per family with the reading the terminal prints (theme or
bridge?), and its linked topics.

**Terminal:** `chitragupta corpus discover "digital twin"`; `--hops 2`
for the rings.

## 🤝 Where the two families disagree

![Details showing where the families disagree: pairs that talk alike
but share no papers or few, under an inflation slider at
2.0](images/discovery/disagreement.png)

*Sample project, inflation 2.0.* **Corpus › Topics › Disagreements**
asks for the disagreement grid as it opens, and shows where the two
families' stored MCL partitions split. Two topics in one semantic
cluster that share no papers are a literature that has not met itself,
which a survey wants to open with. The grid's own **Inflation** slider
reads another stored partition when you let go of it; the
[plain-terms section](TOPIC-DISCOVERY.md#-in-plain-terms-the-two-families-and-the-inflation-dial)
explains the dial.

**Terminal:** `chitragupta corpus discover --clusters [--inflation X]`.

## 🛤 The path between two pinned topics

![Two pinned topics with their path over semantic nearness drawn on the
canvas and listed hop by hop in Details, each hop with its
papers](images/discovery/path.png)

*Sample project, "digital twin" and "interoperability standards"
pinned.* **Corpus › Topics › Path** has its own search box for pinning,
and the pins made in the Table or the Graph carry over. With exactly two
pins, its pair row offers **Path · shares papers** and **Path ·
semantic**, never fused into one weight. The answer lists every hop
with its evidence (the shared citekeys, or the bridging pair), each
linking to the reader, and the Graph draws the path on its canvas. "No
path over shared papers" is a real answer, and often the interesting
one. A path is walked over the whole graph whatever the Nodes choice,
and a hop that leaves the filter says so.

**Terminal:** `chitragupta corpus discover --path "A" "B" --family
overlap|semantic`.

## 🚫 Why is there *no* edge here?

![Two pinned topics with no overlap edge: Details says the two papers
they share are what chance predicts, so the gate drew no
edge](images/discovery/absence.png)

*Sample project, "digital twin" and "anomaly detection" pinned.* These
topics share two papers and have no overlap edge: two shared papers
between topics of size 5 and 2 in a five-paper corpus is what chance
predicts, and the hypergeometric gate refuses edges chance explains.
**Why no edge?**, the Path view's third button, shows the sentence the
terminal prints for the stored
refusal (`edges_withheld`), with the gate's threshold, corpus-wide
whatever the filters.

**Terminal:** `chitragupta corpus discover --why "A" "B"`.

## 💠 Papers as nodes

![Two topics opened into their member papers, drawn as diamonds; a paper
in both is highlighted as a bridge and its entry is in
Details](images/discovery/papers.png)

*Sample project, two seed topics opened.* Double-click a topic on the
canvas, or use **Open papers as nodes** in its Details, and its papers
join the canvas as diamonds labelled by citekey, with the ledger title
on hover. A paper in more than one opened topic is drawn once, linked to
each, and highlighted as a bridge: the server names the bridges, as
`--compare` does. Click a paper for its entry, its topics and a link to
the reader; double-click it to open it there. Papers show for three
topics at a time; a fourth is refused, and the toolbar says why.

**Terminal:** `chitragupta corpus discover --paper CITEKEY` for one
paper's topics; `--compare "A" "B"` for the bridges between named
topics.

## 🏷 Filtering by where a topic came from

![The Nodes picker open over the table, reading "all but emergent",
with seed, keyword and corroborated ticked](images/discovery/origins.png)

*Sample project, emergent unticked.* The **Nodes** picker says its state
when closed ("all 4 origins", or "all but emergent") and opens to one
row per class: **seed** (you wrote the phrase in
`content/seed_topics.toml`), **keyword** (the extractor proposed it into
`content/keywords.toml`), **corroborated** (both files name it), and
**emergent** (the topic model found it alone). Untick classes to see
only the literature you went looking for, or only what the corpus
proposed back.

The whole view follows, in both views: the server returns only the
chosen topics and every answer is asked with the same choice, the
search stops offering what is not drawn, a pinned or selected topic
whose class goes out is let go, and a merge row naming a hidden topic
leaves the hierarchy. The corpus's own arithmetic does not change: the
merge tree is not recut, and brokerage, the absence verdict and
withheld-edge counts stay corpus-wide. Unticking the last class is
refused: an empty canvas reads as an empty corpus.

**Terminal:** `chitragupta corpus discover --origins seed,corroborated`
takes the same four class names. `seed` and `keyword` each include the
corroborated topics, so a topic you named is not hidden because the
extractor agreed; `corroborated` alone asks for the intersection.

## 🔗 Filtering by which kind of edge

![The Edges picker open over the graph, reading "semantically near
only", with one topic pinned and every ring drawn in dashed
lines](images/discovery/families.png)

*Sample project, one topic pinned at every hop, shared papers off.* The
**Edges** picker does the same for the two edge families: **shares
papers** (a shared-paper link that survived the hypergeometric gate)
and **semantically near** (cosine nearness between topic centroids),
each row carrying the legend's solid or dashed key.

Switching a family off takes its edges out of the hop walk as well as
off the canvas: the rings are asked again over the one family left, and
the table's links and roles count only it. A switched-off family's path
button is hidden and its path withdrawn. Unticking the last family is
refused.

**Terminal:** `chitragupta corpus discover TOPIC --hops N --family
overlap|semantic` prints the same walk's rings over one family.
`--path A B --family F` walks a chain over one family, and `--clusters`
reports the two partitions separately.

## 📷 How the screenshots were made

Each view was opened in `chitragupta webapp` on a copy of the
[sample project](examples/README.md) with its five papers synced, in
headless Chrome at 1200x760 (the phone at 390x800) and 1.5 times the
pixel density, by loading the address that carries the state shown
(`#/topics/graph?pin=...&ask=path-semantic`, for instance, which now
redirects to `#/corpus/topics/graph` with the same query) and, for the
two pickers, clicking the picker open. They predate 9.2.0's Corpus
screen and have not been retaken. No screenshot was edited beyond
`pngquant` compression; every one is reproducible from the committed
sample project after a `corpus sync` there.
