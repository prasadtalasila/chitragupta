# ⌨ Explore the graph from the CLI

**Webapp twin:** [Explore the graph in the webapp](web/EXPLORE.md).

Status: **how-to.**

These commands show what your corpus is about and where the next draft could
start. You need a synced corpus and the graph that `chitragupta enrich`
builds. [TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md) says how every number here
is computed and [CLI.md](CLI.md#-chitragupta-corpus-discover) documents
every flag. Every view takes `--json`, and none writes anything unless you
give `--out`. To ask about a subject in your own words, use
[`draft query`](CLI.md#-chitragupta-draft-query).

The outputs below come from a real corpus, trimmed.

## 🗺 The topic map

```console
$ chitragupta corpus discover
131 topics over 497 papers

  topic-0                       emergent  28 papers
  industry 4.0                  seed      60 papers
  devops                        seed      36 papers
  ...
```

This lists every topic with its provenance (`seed` or `emergent`) and size,
the top terms where it has them, and an `uncovered by any topic:` line
naming the papers no topic holds. `--origins` keeps only topics from [the
files you name](TOPIC-DISCOVERY.md#-a-worked-session); it works with every
view but `--path`.

## 🔍 One topic

```console
chitragupta corpus discover "digital twin"
```

This prints the topic's papers with full ledger entries and each paper's
*other* topics, both linked-topic families with their evidence, and the
stored brokerage numbers per family. Any free phrase resolves through [the
ladder](TOPIC-DISCOVERY.md#-the-resolution-ladder). `--out overview.md` also
writes it as [Markdown with verbatim
snippets](TOPIC-DISCOVERY.md#-the-overview-file---out).

The view closes with the stored brokerage numbers, which say whether a
topic's neighbours know each other:

```console
brokerage (from the artefact):
  over shared papers: 13 neighbours, density 0.42, effective size 9.97,
    constraint 0.17 — reads as a bridge: its neighbours mostly do not connect
  over semantic nearness: 5 neighbours, density 0.20, effective size 4.19,
    constraint 0.34 — reads as a bridge: its neighbours mostly do not connect
```

`--hops N` shows the neighbourhood as rings by hop distance instead
(`all` for everything reachable), each direct neighbour typed by the
family that reached it, and counts what the topic cannot reach:

```console
$ chitragupta corpus discover "digital twin" --hops 1
digital twin — neighbourhood by hop distance

hop 1:
  asset  (via shared papers)
  digital shadow  (via both families)
  ...

unreached from here: 65 topics
```

The walk is over both families together, so "two hops" means over
whichever family got there first. `--family overlap` or `--family
semantic` walks one, as the webapp's **Links** filter does.

`--around` does the same for several topics at once, and is what the
webapp's graph draws:

```bash
chitragupta corpus discover --around "digital twin" "devops" --steps 2 --limit 30
```

Each line gives how many steps away a topic is and how many papers it
shares with the topics one step nearer.

## 🧩 The broad areas

```console
$ chitragupta corpus discover --groups 8
8 groups, cut at merge distance 0.813166

topic-23 +23
  topic-0
  topic-6
  ...
```

This cuts the stored merge tree into as close to eight groups as it allows,
like the webapp's **Groups** slider and with the same labels (the biggest
member leads, the rest are counted).

## 🤝 Where the families disagree

```console
$ chitragupta corpus discover --clusters --inflation 2.0
clusters at inflation 2, read from the artefact

over shared papers: 16 clusters
over semantic nearness: 39 clusters

talk alike, do not share papers (one semantic cluster, different paper-sharing clusters):
  structural health monitoring — design  (no shared papers at all)
  topic-8 — design  (1 shared paper)
  ...
```

This prints both families' stored clusterings, and the pairs they disagree
about, sharpest first: topics that talk alike but share few papers, then
topics that share papers but talk differently. Each list stops at 200 pairs
and says how many it left out. `--inflation` takes 1.2 to 4.0 in steps of
0.1 ([what it
means](TOPIC-DISCOVERY.md#-in-plain-terms-the-two-families-and-the-inflation-dial)).

## 🛤 The path between two topics

```console
$ chitragupta corpus discover --path "model-driven engineering" "physical twin" --family overlap
path over shared papers: model-driven engineering -> topic-60 -> physical twin

  model-driven engineering -> topic-60  (strength 0.80, via: beaumont_towards_2024, ...)
  topic-60 -> physical twin  (strength 0.31, via: combemale_model-based_2023, ...)
```

This is the strongest chain over one family, each hop with its evidence.
`--family` is required, because the two families are never fused into one
weight. "No path over this family" is a real answer, and exits 0.

## 🚫 Why is there no edge here?

```console
$ chitragupta corpus discover --why "model-driven engineering" "physical twin"
model-driven engineering — physical twin
These share combemale_model-based_2023, ..., steinmetz_digital_2022, but
sharing 12 papers between topics of size 58 and 56 in a 497-paper corpus
is what chance predicts (p = 0.02, against a threshold of 0.01), so no
edge was drawn.
```

## ⚖ Several topics side by side

```console
$ chitragupta corpus discover --compare "digital twin" "model-driven engineering"
digital twin — model-driven engineering

union: 121 papers
held by all 2: heithoff_model-based_2024, pfeiffer_towards_2025, pfeiffer_towards_2025-1

pairwise shared papers:
  digital twin & model-driven engineering: 3: heithoff_model-based_2024, ...
...
```

It also lists the bridge papers, held by two or more of the topics, and
the edges among them. It takes two to six topics, and refuses more.

## 💠 One paper

```console
chitragupta corpus discover --paper kritzinger_digital_2018
```

This prints every topic the paper belongs to, with scores.

## 🗒 The command map

| You want | Command |
| --- | --- |
| the topic map | `chitragupta corpus discover` |
| one topic's papers, neighbours and brokerage | `chitragupta corpus discover "PHRASE"` |
| one paper's topics | `chitragupta corpus discover --paper CITEKEY` |
| the broad areas, as N groups | `chitragupta corpus discover --groups N` |
| where the families disagree | `chitragupta corpus discover --clusters [--inflation X]` |
| the path between two topics | `chitragupta corpus discover --path "A" "B" --family F` |
| why two topics have no overlap edge | `chitragupta corpus discover --why "A" "B"` |
| several topics side by side | `chitragupta corpus discover --compare "A" "B" ["C" ...]` |
| a topic's neighbourhood as rings | `chitragupta corpus discover "PHRASE" --hops 2 [--family F]` |
| what surrounds several topics | `chitragupta corpus discover --around "A" "B" [--steps 2] [--limit 30]` |
| only topics with enough papers | `chitragupta corpus discover --min-papers 5` |
| a Markdown overview to seed a draft | `chitragupta corpus discover "PHRASE" --out overview.md` |
| only the topics you named | `chitragupta corpus discover --origins seed` |
| only the topics the model found | `chitragupta corpus discover --origins emergent` |
| which papers each seed phrase matched | `chitragupta corpus topics [--topic "PHRASE"]` ([CLI.md](CLI.md#-chitragupta-corpus-topics)) |
| what your drafts did with a topic's papers | `chitragupta draft dossier discover --topics` ([DOSSIER.md](DOSSIER.md#-questions-across-every-dossier-dossier-discover)) |
| the topics around the ones you choose, drawn | the webapp's Corpus › Topics, then **Graph** ([web/EXPLORE.md](web/EXPLORE.md)) |
| what your corpus cites and what cites it | `chitragupta corpus citations` ([CLI.md](CLI.md#-chitragupta-corpus-citations)) |
| what one paper cites and what cites it | `chitragupta corpus citations --around CITEKEY` |
| any of the above, machine-readable | add `--json` |

Except the drawn graph, every one of the webapp's Topics views has a
command here, and asks the same code.
