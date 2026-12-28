# 🕸 Explore the graph in the webapp

**Terminal twin:** [Explore the graph, CLI](../EXPLORE-CLI.md).

Status: **how-to.**

Decide where the next draft starts. This page covers two parts of the
Corpus menu: **Topics**, how your papers group by subject, and
[**Citations**](#-citations-what-your-corpus-cites-and-what-cites-it),
which papers they cite and which papers cite them.
To ask about a subject in your own words, use the [Query page](QUERY.md).
[TOPIC-DISCOVERY.md](../TOPIC-DISCOVERY.md) says how each topic number
is computed.

The screenshots come from the five-paper [sample
project](../examples/README.md); the Citations ones add made-up outside
papers.

## 🧾 Getting the views in front of you

Open **Corpus** in the top bar, then **Topics** in the menu. The bar at
the top of the page switches between **Table**, **Graph** and **Path**,
and the menu opens the one you used last. **Disagreements** is a menu
entry of its own, and so is [**Ask about topics**](#-ask-about-topics).
Nothing in these views writes to the project. The
console shows the command behind each answer, and the terminal twin's
[command map](../EXPLORE-CLI.md#-the-command-map) lists them all.

| View | Address | What it shows |
| --- | --- | --- |
| **Table** | `#/corpus/topics/table` | a sortable list of topics, grouped under the Groups cut, and **Seed topic matches** below it |
| **Graph** | `#/corpus/topics/graph` | the same topics on a canvas |
| **Path** | `#/corpus/topics/path` | two pinned topics, the path between them or why they share no edge |
| **Disagreements** | `#/corpus/topics/disagreements` | the disagreement grid |

The four show one state: pins, filters, the cut, the selected topic and
the search text. The address holds all of it, so a reload or a shared
link opens the same state.

### 🪟 The details popup

Click or tap a topic, a group or a paper, and its details open in a popup
over the view. From 1200px the popup is at the right, and in a narrower
window at the bottom. The arrow keys and `Page Down` scroll it. **✕**,
`Esc` or a press on the view behind closes it, and then you can choose
the next.

**Open paper**, or a citekey, opens the paper in the same popup, which
then fills the pane. **‹ Details** or `Esc` goes back to the details,
**✕** closes both, and **Open full page** goes to the reader. The address
holds the open paper too. **PDF**, beside the paper's title, shows [the
PDF itself](OUTLINE-AND-RETRIEVAL.md#-the-papers-pdf).

![Topics on a phone: the Table, Graph and Path bar above the filter, the
Nodes, Edges and Groups controls, topics grouped under a cut of two, and
the Corpus, View and Agent tabs at the
bottom](../images/discovery/phone.png)

## ⚖ What the pipeline computes, and what the webapp computes

Every analytic is computed once, by the `topic-graph` enrichment stage,
and stored in `content/topic_graph.json`. The webapp and `corpus
discover` give the same answers from the same code.

A stored graph that lacks a field is refused, naming `chitragupta enrich
--stages topic-graph`.

## 🗺 The grouped opening view

![Topics · Graph at a cut of two groups: the topic "digital twin" and a
grey box of four topics, with one bundled dashed edge between
them](../images/discovery/grouped.png)

The Table and the Graph open at a cut of the stored merge tree of about
eight groups. In the table each group is a heading that folds; on the
canvas each closed group is a grey box with its member count. Edges
between boxes are bundled, one per group pair and family: solid for
shared papers, dashed for semantic nearness. Click a box to list its
topics, and press **Open group** to draw them in place. The opened box
offers **Close group**.

When the corpus has papers no topic holds, an **Uncovered · N** button
in the toolbar lists them.

On the canvas, a topic's neighbourhood stays bright while its popup is
open. With a mouse, pointing at a topic previews its neighbourhood.

## 🎚 The resolution slider

![Topics · Table under a cut of three groups, each a heading over its
topics, with Groups open: the slider at 3, and under it the merges with
"Cut here: 3 groups" between the second and the
third](../images/discovery/resolution.png)

The **Groups** button opens a slider that walks the merge tree from one
group to one per topic. The button says when the tree cannot give the
number you asked for. Under the slider the stored merges are listed,
closest first, with the cut marked between the merges it applies and
those it leaves.
Slide until the part you care about is its own group, then open it.

## 🞋 Pinning topics: the ego view

![Topics · Graph with "digital twin" pinned at the centre and every
other topic one hop out, and its popup open with its buttons and its
brokerage per family](../images/discovery/ego-rings.png)

To pin a topic, type its name in the search box and press `Enter`, or
tick its **Pin** box in the table. In the table the box also filters the
rows by label and topic terms.

Grouping is suspended while anything is pinned. The canvas lays every
topic out in rings by its hop from the nearest pin, and the table gains
a **Hop** column. **Show** chooses one hop ("what is next to this"), two
("what would a chapter around this have to cover") or everything
reachable.

Click a topic, on the canvas or in the table, for its popup:

| Button | What it does |
| --- | --- |
| **Show papers** | lists the topic's papers; click one to read it |
| **Look around** | lists the topics 1 step or 2 steps away, and at 1 step how each is linked |
| **Open in table**, **Open in graph** | goes to the other view with the topic marked; press it there to open the popup again |
| **Pin**, **Unpin** | pins the topic, or lets it go |
| **Open papers as nodes** | draws its papers on the graph ([below](#-papers-as-nodes)) |

Below the buttons is the topic's stored brokerage per family, with the
reading the terminal prints (theme or bridge?).

## 🤝 Where the two families disagree

![Topics · Disagreements: pairs that talk alike but share no papers or
few, under an Inflation slider at
2.0](../images/discovery/disagreement.png)

**Disagreements** shows where the two families' stored MCL partitions
split. Two topics in one semantic cluster that share no papers are close
in meaning, but no paper of yours joins them: a gap to open a survey with.
The **Inflation** slider reads another stored partition; the
[plain-terms
section](../TOPIC-DISCOVERY.md#-in-plain-terms-the-two-families-and-the-inflation-dial)
explains the dial.

## 🛤 The path between two pinned topics

![Topics · Graph with two pinned topics and their path over semantic
nearness drawn on the canvas, the hop listed in the popup with its
papers](../images/discovery/path.png)

Pin two topics, and **Path** offers **Path · shares papers** and
**Path · semantic**, never fused into one weight. The answer lists every
hop with its evidence (the shared citekeys, or the bridging pair), each
opening its paper, and the Graph draws the path. "No path over
shared papers" is a valid answer, and often the interesting one. A path
is walked over the whole graph whatever the Nodes choice, and a hop that
leaves the filter says so.

## 🚫 Why is there *no* edge here?

![Topics · Path with two pinned topics and Why no edge? chosen: the
answer says the two papers they share are what chance predicts, so the
gate drew no edge](../images/discovery/absence.png)

**Why no edge?**, the Path view's third button, gives the stored reason
and the gate's threshold, corpus-wide whatever the filters. The two
topics above share two papers, but in a five-paper corpus that is what
chance predicts, and the hypergeometric gate refuses edges chance
explains.

## 💬 Ask about topics

**Ask about topics** (`#/corpus/discover`) takes one question at a time
and answers it below the fields. Choose the question, then fill in what
it asks for:

| Question | You give |
| --- | --- |
| Which papers are about a subject? | a topic, or any phrase |
| What topics is a paper in? | a citekey or a title |
| What lies around a topic? | a topic, and how far to look |
| What do two topics share? | two topics |
| How are two topics connected? | two topics, linked by shared papers or by meaning |
| Why are two topics not linked? | two topics |

![Ask about topics: the question "What do two topics share?", digital
twin and anomaly detection chosen, a note that a filter from Topics is
on, and the two papers they share](../images/discovery/ask.png)

The answer comes when you choose from the list or press `Enter`; there is
no button for it. A phrase that is no topic may be read as the nearest
one, and the page says which. When none is near, it lists the papers a
search finds.

A paper opens over the page, and **Show in the graph** takes the topics to
**Topics › Graph**. **Save as Markdown** writes a topic's papers and
linked topics to `content/rendered/` and offers the file.

A Nodes filter you set on Topics holds here too, and a line above the
answer says what it leaves out. **Show all topics** takes it off. A path
is walked over every topic, so a step through one the filter leaves out
says so.

## 💠 Papers as nodes

![Topics · Graph with two topics opened into their member papers, drawn
as diamonds, the papers in both highlighted as bridges, and one of them
chosen, its entry and topics in the popup](../images/discovery/papers.png)

Press **Open papers as nodes** in a topic's popup, and its papers join
the canvas as diamonds labelled by citekey. A paper in more than one
opened topic is drawn once, linked to each, and highlighted as a bridge.
Click a paper for its entry and its topics, and press **Open paper** to
read it. Papers show for three topics at a time.

## 🧾 Where the drafts used a paper

Three places show what your drafts decided about a paper, as `draft
dossier discover` reports it
([DOSSIER.md](../DOSSIER.md#-questions-across-every-dossier-dossier-discover)).

- **Corpus › Papers › Usage** (`#/corpus/usage`) is a form: Paper (a
  citekey or title words), Draft, Topic, Text, Verdict, Group by and
  Limit (20). A blank field means all. **Discover** shows the answer per
  paper, per draft, by topic, or as contested papers with both sides'
  reasons; a text-only question lists the matching dossier entries.
  Without a Group by, the question chooses the layout. The filters show
  as chips, where ✕ drops one and asks again, and **← Discover** returns
  to the form, still filled.
- **The reader's Usage tab**, beside **Outline**, lists the drafts that
  kept, rejected or cited the open paper, with the recorded reason and
  the sections that cite it.
- **Topics › Table** has a **Drafts** column that reads used (kept or
  cited), rejected and unused for each topic's papers, for example `2 ·
  1 · 0`.

Each result in Usage links to the evidence:

| Link | Goes to |
| --- | --- |
| a draft's name, or **Open draft** | the draft |
| **§ section · line** | the citing paragraph, with ▲ and ▼ to step through that paper's citations |
| **Evidence block**, **Rejected row**, **Retrieval log** | that place in the dossier |
| **Checks** | the draft's [Checks page](REVIEW.md#-the-checks-page) |
| **Support review** | the Support check there, narrowed to the paper |

Each target shows **← Usage results**, which returns to the same
question.

## 🏷 Filtering by where a topic came from

![The Nodes picker open over Topics · Table, reading "all but
emergent", with seed, keyword and corroborated
ticked](../images/discovery/origins.png)

The **Nodes** picker has one row per class: **seed** (you wrote the
phrase in `content/seed_topics.toml`), **keyword** (the extractor
proposed it into `content/keywords.toml`), **corroborated** (both files
name it), and **emergent** (the topic model found it alone). Untick
classes to see only the literature you went looking for.

Every view follows, and a pinned or selected topic whose class goes out
is let go. The corpus's own arithmetic does not change: the merge tree
is not recut, and brokerage and the absence verdict stay corpus-wide.
The last class cannot be unticked.

## 🔗 Filtering by which kind of edge

![The Edges picker open over Topics · Graph, reading "semantically near
only", with "digital twin" pinned and every ring drawn in dashed
lines](../images/discovery/families.png)

The **Edges** picker does the same for the two edge families: **shares
papers** (a shared-paper link that survived the hypergeometric gate) and
**semantically near** (cosine nearness between topic centroids).

A family switched off leaves the hop walk as well as the canvas: the
rings, the table's links and its roles count only the other, and its
path button is hidden. The last family cannot be unticked.

## 📑 Citations: what your corpus cites and what cites it

**Citations** in the Corpus menu answers two questions about your library:

- **What am I missing?** Papers outside your corpus that many of your
  papers cite, or that cite many of your papers.
- **What can I lean on?** The papers in your corpus that the literature
  cites most.

It reads one optional file, `papers/citation-network.gexf`, which
`chitragupta-importer` builds from OpenAlex
([ZOTERO.md](../ZOTERO.md#-building-the-citation-network-optional)). The
webapp itself never contacts OpenAlex.

| View | Address | What it shows |
| --- | --- | --- |
| **Table** | `#/corpus/citations/table` | every paper in the network, sortable by any column |
| **Graph** | `#/corpus/citations/graph` | the same papers on a canvas, with an arrow from each paper to every paper it cites |

As in Topics, a bar at the top of the page switches between the views,
both share one state, and the address holds it.
[CLI.md](../CLI.md#-chitragupta-corpus-citations) has the same network
in a terminal, which has no graph.

### 🚪 With no network file

![Citations · Table in a project without the file: No citation network
yet, the file it looks for, the command that builds it and a Check again
button](../images/discovery/citations-no-file.png)

The rest of the webapp works without the file. Run the command in a
terminal, come back and press **Check again**.

### 🧾 The table and the graph

![Citations · Table: eleven papers with their corpus links, the outside
paper Holm 2017 chosen, and its popup with Cites and cited by, Open in
graph, its links and its values](../images/discovery/citations-table.png)

A green circle marks a paper in your corpus and a blue square one
outside it. **Corpus links** counts a paper's links to corpus papers, in
both directions, over the whole network, so no filter changes it.
**Corpus cites** and **Corpus cited by** are its two parts. The other
columns are the attributes the file declares; long texts, such as the
title, are in the paper's popup instead. A retracted paper carries a red mark. A
corpus paper that OpenAlex did not recognise says "no OpenAlex match",
and one that is not parsed says "not a parsed paper in your corpus".
Click a column's name to sort by it, and again to reverse the order.

![Citations · Graph with Krogh 2026 chosen: its four links to corpus
papers drawn dark, the other papers faded, a legend below and its popup
over the canvas](../images/discovery/citations-graph.png)

An arrow points from the citing paper to the cited one, a bigger mark
has more citations, and a dashed border means the number is unknown.
Click or tap a paper to open its popup and to draw its links dark until
you close it. With a mouse, pointing at a paper previews its links. A
filter hides papers and moves none.

### 🎚 Filters, which come from the file

![The Filters panel open over Citations · Table: tick lists for Kind,
Work type, Subfield and more, each with its counts, while a chip reads
Cited by count at least
10](../images/discovery/citations-filters.png)

**Filter papers…** keeps the papers that hold every word you type in
their name, their title or any other text. **Filters** narrows by
attribute. There is one filter for each attribute the file holds, and
the values decide its control:

| The attribute holds | The control |
| --- | --- |
| numbers | from and to, both ends included |
| yes or no | any, yes, no or unknown |
| text with few different values | a tick list with counts |
| any other text | contains, or any, known or unknown |

Ticks in one list mean *or*. Different attributes mean *and*. Each
filter shows as a chip whose ✕ removes it, and **Clear filters** removes
them all.

OpenAlex does not have every value for every paper. A missing value is
unknown, shown as —, and never counts as zero. The
panel gives, under each name, how many papers have a value. A filter
hides the papers whose value is unknown, and the line above the table
counts them, as in "1 hidden: Cited by count unknown". To keep them,
tick **unknown** beside a from and to or in a tick list. In the other
two controls, **unknown** lists those papers alone.

### 🎯 The two presets

Two buttons beside **Show** set the filters and the sort for the two
questions above. Press one again to clear it. Below 900px they are in
the Filters panel.

- **Missing from my corpus** lists outside papers, most corpus links
  first. It leaves out an outside paper that may be one of your own
  under another record.
- **Influential in my corpus** lists corpus papers, most cited first, by
  citations from all the literature.

A preset shows only when the network has the attributes it needs.

### 🔎 A paper's popup, and what an outside paper is

The popup shows every value the network has for the chosen paper. **Open
paper**, for a paper your corpus has, reads it [in the
popup](#-the-details-popup).
**Cites and cited by** opens the papers it cites and the papers that cite
it, with how many of each are in your corpus; click one to choose it.
**Open in graph** or **Open in table** goes to the other view with the
filters kept and the paper marked, its popup closed; press the marked
row or node to open the popup again. If a filter hides the paper there,
the popup opens and says so, in the table or on the graph. The network
keeps only the outside papers with the most links to your corpus.

![Citations · Table with the corpus paper sample_dt_overview_2024
chosen: its popup shows its title, the buttons Open paper, Cites and
cited by and Open in graph, its citekey, its OpenAlex link and its
values](../images/discovery/citations-corpus-paper.png)

Under the title are links to the paper's OpenAlex page and its DOI, each
when it is known; a corpus paper's DOI comes from your bibliography.
Its citekey links to its page in the reader.

An **outside paper** is one OpenAlex knows and your bibliography does
not hold. It has an OpenAlex ID and no citekey, so **a draft cannot cite
it**. To use it, add it to your reference manager, import, then sync.

The popup also says what to do about a corpus paper with no OpenAlex
match, and names the corpus paper an outside one may be.

### 🕰 When your bibliography is newer than the network

New papers join the network only when you build it again. Until then
both views say when the file was built and which command rebuilds it. A
rebuilt file is read the next time you open Citations or reload the
page.

A file that cannot be read, such as one cut short, shows the reason in
place of the views, with **Try again**.

## 📷 How the screenshots were made

`frontend/e2e/docs-*.test.ts` take every picture of the webapp in these
pages from a copy of the sample project. For the Citations views they
add the tests' small network, whose outside papers are made up, and for
the Verbatim cards, sentences that the sample survey copies. From
`frontend/`, after `npm run build`:

```console
E2E_DOCS_SHOTS=1 npx vitest run --config vitest.e2e.config.ts e2e/docs-
```

No screenshot was edited beyond the `pngquant` compression the files
apply when it is on `PATH`.
