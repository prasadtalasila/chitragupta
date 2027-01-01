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
| **Graph** | `#/corpus/topics/graph` | the topics around the ones you choose |
| **Path** | `#/corpus/topics/path` | two pinned topics, the path between them or why they share no edge |
| **Disagreements** | `#/corpus/topics/disagreements` | the disagreement grid |

The four show one state: the topics you chose, the filters, the cut, the
selected topic and the search text. The address holds all of it, so a
reload or a shared link opens the same state.

### 🪟 The details popup

Click or tap a topic, a link, a group or a paper, and its details open in a popup
over the view. From 1200px the popup is at the right, and in a narrower
window at the bottom. The arrow keys and `Page Down` scroll it. **✕**,
`Esc` or a press on the view behind closes it, and then you can choose
the next.

**Open paper**, or a citekey, opens the paper in the same popup, which
then fills the pane. **‹ Details** or `Esc` goes back to the details,
**✕** closes both, and **Open full page** goes to the reader. The address
holds the open paper too. **PDF**, beside the paper's title, shows [the
PDF itself](OUTLINE-AND-RETRIEVAL.md#-the-papers-pdf).

![Topics on a phone: the Table, Graph and Path bar above the Around box,
the filter text, the Filters and Groups buttons, topics grouped under a
cut of two, and the Corpus, View and Agent tabs at the
bottom](../images/discovery/phone.png)

## ⚖ What the pipeline computes, and what the webapp computes

Every analytic is computed once, by the `topic-graph` enrichment stage,
and stored in `content/topic_graph.json`. The webapp and `corpus
discover` give the same answers from the same code.

A stored graph that lacks a field is refused, naming `chitragupta enrich
--stages topic-graph`.

## 🞋 The graph around the topics you choose

![Topics · Graph around "digital twin": it stands in the middle of the
four topics linked to it, dashed lines between them, under the Around
box, Filters, Names and a line that says 5 of 5
topics](../images/discovery/topic-circles.png)

The graph starts empty, since a whole library's topics are too many to
read at once. Type a topic into **Around**, choose it from the list, and
the graph draws it in the middle of the topics linked to it. A topic you
choose is one the other pages call *pinned*.

Add a second topic to compare the two. Each stands in its own circle,
and the topics linked to both stand between them. Press a chip's ✕ to
take a topic out.

- **How many topics.** The slider goes from 10 to all of them, the
  nearest first and then those that share most papers. It starts at 30,
  and is not there for 10 or fewer. The line beside it says how many
  topics are drawn, out of how many.
- **Names** takes the names away and brings them back. A name that would
  cover another is left out; point at its topic to see it.
- **+**, **−** and **Fit** zoom, and dragging moves the drawing.
- A solid line means two topics share papers, a dashed one that they are
  close in meaning. A larger circle has more papers.

The **Table** then lists the same topics, all of them, with a **Steps**
column. To choose a topic there, tick its **Pin** box.

### 📄 A topic's papers

![The popup of "digital twin": Remove from graph and Open in table, then
its papers by citekey and title](../images/discovery/topic-papers.png)

Click or tap a topic, on the graph or in the table. Its popup lists all
its papers by citekey and title; click either to read the paper, and
press `Esc` to come back to the list. Below the papers are:

- its **linked topics**, each with how many papers the two share. Click
  the topic to go on to it, or the number for the papers in both
- its brokerage per kind of link, with the reading the terminal prints
  (theme or bridge?)

**Add to graph** draws what surrounds this topic too, and **Remove from
graph** takes it out. **Open in table** and **Open in graph** go to the
other view with the topic marked; press it there to open the popup again.
A topic the model found by itself has no name of its own, so its popup
gives its keywords.

### 🔗 The papers two topics share

![The popup of the link between "digital twin" and "anomaly detection":
both topics, how they are linked, and the two papers in
both](../images/discovery/link-papers.png)

Click or tap the line between two topics to see the papers in both. When
two topics are close in meaning but share no paper, the popup shows the
two papers that come closest instead.

## 🗺 The groups your topics fall into

![Topics · Graph with the groups shown at a cut of two: the topic
"digital twin" and a grey box of four topics, with one bundled dashed
edge between them](../images/discovery/grouped.png)

If you have no topic in mind, press **Show groups** on the empty graph.
It draws a cut of the stored merge tree into about eight groups, the
same groups the Table uses as headings. Each closed group is a grey box
with its number of topics. Edges between boxes are bundled, one per
group pair and kind of link: solid for shared papers, dashed for semantic
nearness.

Click a box to list its topics, and press **Open group** to draw them in
place. **Open all** and **Close all** do it for every group; **Open all**
works up to 60 topics. Choosing a topic in **Around** leaves the groups.

When the corpus has papers no topic holds, an **Uncovered · N** button
in the toolbar lists them.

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

![Topics · Graph around two topics, their path over semantic nearness
drawn thick, the hop listed in the popup with its
papers](../images/discovery/path.png)

Choose two topics, on any of the pages, and **Path** offers **Path ·
shares papers** and **Path · semantic**, never fused into one weight.
The answer lists every hop with its evidence (the shared citekeys, or
the bridging pair), each opening its paper, and the Graph draws the
path, with any topic it passes through. "No path over shared papers" is
a valid answer, and often the interesting one. A path is walked over the
whole graph whatever the filters, and a hop that leaves them says so.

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

The **Topics** and **Papers** filters you set on Topics hold here too,
and a line above the answer says what they leave out. **Show all topics**
takes them off. A path
is walked over every topic, so a step through one the filter leaves out
says so.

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

## 🏷 Filtering the topics

![Filters open over Topics · Table: under Topics, seed, keyword and
corroborated are ticked and emergent is not, then Links and Papers at
least 1](../images/discovery/topic-filters.png)

**Filters** holds four filters. Each one you set shows as a chip whose ✕
takes it back, and **Clear filters** takes back all of them. The page
follows at once.

| Filter | What it keeps |
| --- | --- |
| **Steps** | topics 1 step (at first), 2 steps, or any number of links away from the ones you chose |
| **Topics** | **seed** (you wrote the phrase in `content/seed_topics.toml`), **keyword** (the extractor proposed it into `content/keywords.toml`), **corroborated** (both files name it), **emergent** (the topic model found it alone) |
| **Links** | **shares papers** (a shared-paper link that survived the hypergeometric gate), **semantically near** (cosine nearness between topic centroids) |
| **Papers** | topics with at least this many papers |

A topic you chose always stays. The last kind of topic and the last kind
of link cannot be unticked. A kind of link switched off leaves the
steps, the table's links and its roles as well as the graph, and its
path button is hidden.

The corpus's own arithmetic does not change: the merge tree is not
recut, and brokerage and the absence verdict stay corpus-wide.

## 📑 Citations: what your corpus cites and what cites it

**Citations** in the Corpus menu answers two questions about your library:

- **What am I missing?** Papers outside your corpus that many of your
  papers cite, or that cite many of your papers.
- **What can I lean on?** The papers in your corpus that the literature
  cites most.

It reads one optional file, `papers/citation-network.gexf`, which
`chitragupta-importer` builds from OpenAlex
([IMPORT-CORPUS.md](../IMPORT-CORPUS.md#network---build-a-citation-network)). The
webapp itself never contacts OpenAlex.

| View | Address | What it shows |
| --- | --- | --- |
| **Table** | `#/corpus/citations/table` | every paper in the network, sortable by any column |
| **Graph** | `#/corpus/citations/graph` | the papers around the ones you choose, by year and by citations |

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

### 🧾 The table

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

### 🕸 The graph around the papers you choose

![Citations · Graph around sample_dt_overview_2024: the years along the
bottom, the citations up the left, arrows from each paper it cites and
to each paper that cites it, and a legend
below](../images/discovery/citations-graph.png)

The graph starts empty. Type a citekey, an author or a title into
**Around**, or press one of the most linked papers. The graph draws the
paper, the papers it cites and the papers that cite it. Add a second
paper to compare two; each has its own colour, for its links too.

- **Across is the year, up is the number of citations.** Both axes stay
  in view while you scroll. The steps go 0, 1, 2, 5, 10 and so on, and a
  crowded step is taller. A year without papers is left out.
- **An arrow goes from the cited paper to the paper citing it**, so it
  points the way time runs.
- **How many papers.** The slider goes from 10 to all of them, the most
  linked first. It starts at 30.
- **Names** shows the names, which are off at first. Pointing at a paper
  with a mouse shows its name, title, year and citations.
- **+** and **−** stretch and shrink the citation axis, and **Fit** shows
  every paper at once.
- **Cited by** and **Cites** turn each direction off and on, and take a
  least number of links. Below 900px they are in the Filters panel.

A paper whose year is unknown is placed midway between the newest paper
it cites and the first paper that cites it, in yellow with a dashed
border. Its popup says so. A paper with no year and no dated paper
beside it is left out, and the line beside the slider counts it.

The **Table** then lists the same papers, all of them. Remove the last
chip to list the whole network again.

### 🎚 Filters, which come from the file

![The Filters panel open over Citations · Table: tick lists for Kind,
Work type, Subfield and more, each with its counts, while a chip reads
Cited by count at least
10](../images/discovery/citations-filters.png)

**Filter papers…**, on the Table, keeps the papers that hold every word
you type in their name, their title or any other text. **Filters**
narrows by attribute, on both views, and the page follows at once. The
papers you chose in **Around** always stay. There is one filter for each
attribute the file holds, and the values decide its control:

| The attribute holds | The control |
| --- | --- |
| numbers | from and to, both ends included |
| yes or no | any, yes, no or unknown |
| text with few different values | a tick list with counts |
| any other text | contains, or any, known or unknown |

Year, citations and the tick lists that most papers have a value for
come first. The rest are under **More filters**.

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

On the Table, two buttons beside **Show** set the filters and the sort for the two
questions above. Press one again to clear it. Below 900px they are in
the Filters panel.

- **Missing from my corpus** lists outside papers, most corpus links
  first. It leaves out an outside paper that may be one of your own
  under another record.
- **Influential in my corpus** lists corpus papers, most cited first, by
  citations from all the literature.

A preset shows only when the network has the attributes it needs.

### 🔎 A paper's popup, and what an outside paper is

For a paper your corpus has, the popup is the one **All papers** opens,
with **Open paper**, which reads it [in the
popup](#-the-details-popup), its figures, the drafts that cite it and its
summary. Below that, and for every other paper, are the values the
network has. On the graph, **Add to graph** draws what surrounds the
paper too, and **Remove from graph** takes it out.
**Cites and cited by** opens the papers it cites and the papers that cite
it, with how many of each are in your corpus; click one to choose it.
**Open in graph** or **Open in table** goes to the other view with the
filters kept and the paper marked, its popup closed; press the marked
row or node to open the popup again. If the paper is not in the table,
for a filter or because it is not around your choice, the popup opens and
says so. The network
keeps only the outside papers with the most links to your corpus.

![Citations · Table with the corpus paper sample_dt_overview_2024
chosen: its popup shows its title, the buttons Open paper, Ask agent and
Copy citekey, its figures and the drafts that cite it, then Cites and
cited by and Open in graph](../images/discovery/citations-corpus-paper.png)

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
