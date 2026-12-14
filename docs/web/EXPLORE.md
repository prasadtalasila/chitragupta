# 🕸 Explore the graph in the webapp

**Terminal twin:** [Explore the graph, CLI](../EXPLORE-CLI.md).

Status: **how-to.**

**Written for** whoever is deciding where the next draft starts. This
page covers the webapp's Topics views, under **Corpus › Topics**. Each
view below names the command that answers the same question in a
terminal. **Not covered here:** how each number is computed, which is
[TOPIC-DISCOVERY.md](../TOPIC-DISCOVERY.md)'s.

The screenshots come from the five-paper
[sample project](../examples/README.md) this repository commits, so a
five-topic graph stands in for a large one throughout. Each shows the
Corpus screen with its menu on the left, the view, Details beside it,
and the Agent pane folded to its strip on the right.

## 🧾 Getting the views in front of you

```console
chitragupta webapp --agent claude
```

Open the link it prints, then **Corpus** in the top bar's place
switcher, or the **Corpus** button at the end of the top bar's search
box, and then the **Topics** group in the Corpus menu. Nothing in these
views writes to the project: every answer is a read of the topic
artefacts. [The overview](README.md) describes the Corpus screen around
them.

The Topics group holds four views of one state:

| View | Address | What it shows |
| --- | --- | --- |
| **Table** | `#/corpus/topics/table` | a sortable list of topics, grouped under the Groups cut, and **Seed topic matches** below it |
| **Graph** | `#/corpus/topics/graph` | the same topics on a canvas |
| **Path** | `#/corpus/topics/path` | two pinned topics, the path between them or why they share no edge |
| **Disagreements** | `#/corpus/topics/disagreements` | the disagreement grid, asked for on arriving |

Moving between the views in the menu changes the view and nothing
else:

- Pins, filters, the cut, the selected topic and the search text carry
  over.
- The table's sort and the canvas's zoom and pan wait for you to come
  back.
- The address holds all of it, so a reload or a shared link opens the
  same state.
- The old addresses still work: `#/topics` opens the Table and
  `#/topics/graph` the Graph, each with its query kept.

**Details**, for whatever you chose, sits in a split beside each view.
Where two halves of 380px do not fit, the split becomes two tabs, the
view's and **Details**. The Agent keeps its own column, as on every
screen.

![Topics · Table on a phone: the Table and Details tabs above the
filter, the Nodes, Edges and Groups controls, topics grouped under a
cut of two, and the Corpus, View and Agent tabs at the
bottom](../images/discovery/phone.png)

*Sample project, 390px wide.* On a phone the Corpus screen's tabs are
Corpus (the menu), View and Agent. The table scrolls sideways for its
last columns, and Details is a tab beside the view.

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

![Topics · Graph at a cut of two groups: two grey boxes with their
member counts and one bundled dashed edge between them, and Details
beside the canvas](../images/discovery/grouped.png)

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

![Topics · Table under a cut of three groups, each a heading over its
topics, with the Groups slider at 3 in the
toolbar](../images/discovery/resolution.png)

*Sample project, Groups at 3.* The Groups slider walks the same merge
tree from one group to one per topic; every position is a cut of the
stored hierarchy, so a position always gives the same groups. The
server is asked for the cut when you let go of the slider, not on every
step, and the readout says when the tree cannot give the number you
asked for. Slide until the part you care about is its own group, then
open it.

**Terminal:** `chitragupta corpus discover --groups N`.

## 🞋 Pinning topics: the ego view

![Topics · Graph with "digital twin" pinned at the centre and every
other topic one hop out, and its brokerage per family and its papers in
Details](../images/discovery/ego-rings.png)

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

![Topics · Disagreements: pairs that talk alike but share no papers or
few, under an Inflation slider at
2.0](../images/discovery/disagreement.png)

*Sample project, inflation 2.0.* **Corpus › Topics › Disagreements**
asks for the disagreement grid as it opens, and shows where the two
families' stored MCL partitions split. Two topics in one semantic
cluster that share no papers are a literature that has not met itself,
which a survey wants to open with. The grid's own **Inflation** slider
reads another stored partition when you let go of it; the
[plain-terms section](../TOPIC-DISCOVERY.md#-in-plain-terms-the-two-families-and-the-inflation-dial)
explains the dial.

**Terminal:** `chitragupta corpus discover --clusters [--inflation X]`.

## 🛤 The path between two pinned topics

![Topics · Graph with two pinned topics and their path over semantic
nearness drawn on the canvas, the hop listed in Details with its
papers](../images/discovery/path.png)

*Sample project, "digital twin" and "interoperability standards"
pinned, the semantic path asked for and the Graph open.*
**Corpus › Topics › Path** has its own search box for pinning,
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

![Topics · Path with two pinned topics and Why no edge? chosen: the
answer says the two papers they share are what chance predicts, so the
gate drew no edge](../images/discovery/absence.png)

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

![Topics · Graph with two topics opened into their member papers, drawn
as diamonds, the papers in both highlighted as bridges, and one of them
chosen, its entry and topics in Details](../images/discovery/papers.png)

*Sample project, "digital twin" and "anomaly detection" opened,
sample_dt_factory_2022 chosen.* Double-click a topic on the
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

## 🧾 Where the drafts used a paper

Three places show what your drafts decided about a paper, from
`GET /api/draft/dossier/discover`, which runs the same code as `draft
dossier discover --json`. None of them writes to the project.

- **Corpus › Papers › Usage** (`#/corpus/usage`) is a form with the verb's
  filters: Paper (a citekey or title words), Draft, Topic, Text, a
  Verdict (Any, Kept, Rejected, Cited, Contested), Group by (Paper, Draft,
  Topic) and Limit. Paper, Draft and Topic suggest values, and a blank field means
  all. **Discover** shows the answer in the panel as one of four layouts:
  per paper (a card per draft that used it), per draft (a table of its
  papers), contested papers (both sides' reasons), or by topic (each
  topic's used, rejected and unused counts, expanding to its papers, with
  **Open in Topics**); a text-only question lists the matching dossier
  entries. The answer opens on removable filter chips, where ✕ drops one
  and asks again, and **← Discover** returns to the form, still filled.
  Group by stays unpressed until you press it, so a Draft-only question
  gives the draft table. An empty answer shows the server's note, and a
  paper no dossier or draft mentions is reported as not found.

  Each result links to the evidence. **Open draft** goes to the citing
  paragraph, with ▲ and ▼ to step through that paper's citations. The
  dossier links go to the evidence block or the rejected row, and
  **Support review** to the report filtered to the paper (a chip reads
  "Paper: CITEKEY ✕", and a report that does not name papers entry by
  entry says so). Each target shows **← Usage results**, which returns to
  the same question.
- **The reader's Usage tab** sits beside **Outline** in the second
  column. It lists the drafts that kept, rejected or cited the open paper,
  each linked to the draft, with the recorded reason and the sections that
  cite it. A paper no draft uses says so, and a list cut at its limit
  links to Usage for the rest.
- **Topics › Table** gains a **Drafts** column once the summary loads,
  reading used (kept or cited), rejected and unused for each topic's
  papers (for example `2 · 1 · 0`). It sorts on the used count. If the summary is
  refused, the column does not appear and the table is as before.

**Terminal:** `chitragupta draft dossier discover --paper CITEKEY`,
`--topic "digital twin"` and `--topics`.

## 🏷 Filtering by where a topic came from

![The Nodes picker open over Topics · Table, reading "all but
emergent", with seed, keyword and corroborated
ticked](../images/discovery/origins.png)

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

![The Edges picker open over Topics · Graph, reading "semantically near
only", with "digital twin" pinned and every ring drawn in dashed
lines](../images/discovery/families.png)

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

`frontend/e2e/docs-topics-screenshots.test.ts` takes them, and
`frontend/e2e/docs-screenshots.test.ts` the webapp's other screenshots
under `docs/images/web/`. It starts
`chitragupta webapp` on a copy of the
[sample project](../examples/README.md) with its five papers seeded, as
the end-to-end tests do, opens each view in headless Chrome at 1200x760
(the phone at 390x800) and 1.5 times the pixel density, with the Agent
pane and the console folded, by loading the address that carries the
state shown (`#/corpus/topics/graph?pin=...&ask=path-semantic`, for
instance) and, for the two pickers, clicking the picker open. From
`frontend/`, after `npm run build`:

```console
E2E_DOCS_SHOTS=1 npx vitest run --config vitest.e2e.config.ts e2e/docs-topics-screenshots.test.ts
```

The normal end-to-end run skips both files. No screenshot was edited
beyond `pngquant` compression, which the script applies when `pngquant`
is on `PATH`.
