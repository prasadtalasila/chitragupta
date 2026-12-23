# #1559 and #1560 Query page: ask, keep the answer, send it to a draft

Status: **design, approved by the owner 2026-12-23.**
Amended the same day after Fable's review; the amendments are marked (R).

**Written for** whoever plans and builds it. **Assumed:**
[docs/RETRIEVAL.md](../docs/RETRIEVAL.md),
[docs/CORPUS-SEARCH.md](../docs/CORPUS-SEARCH.md) and `outline.md`'s
fields in [docs/DOSSIER.md](../docs/DOSSIER.md). **Not covered here:**
the task list, which is the implementation plan's.

Where this page and an issue disagree, this page holds: the owner
changed several points on 2026-12-22 and 2026-12-23. Wireframes of every
screen were approved with it; they are in the owner's project, under
`content/20261222_1559-wireframes/final/`, and are not in this repository.

## Intent

An author wants to ask "what do my papers say about X?" without starting
a draft, read the passages that answer, get a short summary of them, keep
the query, and move what they found into a draft's outline.

No page does this today. The Outline step's Retrieval pane searches
passages, but only inside a draft that has a dossier; it stays as it is.
**Corpus › Search** matches citekey, author and
title only (`corpus ledger --find`), although #1559 says it is BM25. The
top bar does run BM25, but only marks words in the open paper and the
agent's conversation; the ranked list reaches the console and no screen.

## Goals

- A **Query** page: ranked papers, each with its best passages and pages.
- A **Semantic** toggle that uses the embedding index when there is one.
- **Summarise with agent**: under 200 words, shown on the page, saying so
  when the evidence is thin.
- Save, reopen, run again and delete a query, its summary included.
- Send the query and ticked passages to a section of `outline.md`.
- A Corpus menu that fits without scrolling, and a top bar whose one box
  has a clear purpose.
- The same abilities in the CLI, over the same core.
- 100 % line and branch coverage, Python and frontend.

## Non-goals

- The extractive summary #1559 describes. The owner dropped it.
- Reranking BM25 results. It was measured and lowers nDCG@5.
- Merging keyword and semantic results into one list.
- Folders, tags, notes or sharing for saved queries.
- Any change to `draft retrieve search` or its output, which skills read.

## Anti-goals

- A summary that could pass for the author's prose or for evidence. It is
  always labelled as the agent's, and no command or route here writes it
  to `outline.md` or a draft. (R)
- A citekey generated, guessed or rewritten.
- A skill that reads saved queries.
- Saved source text reaching version control or a release.
- The browser ranking, matching or checking anything the core can.
- A new gate.

## Decisions made by the owner

1. Keyword search is BM25 with no reranker. Semantic search is not to skip
   the reranker: it follows `[enrich].rerank`, which is off as shipped and
   on in the owner's project. The page names which of the two ran.
2. Semantic is off by default. Without an index the toggle is disabled
   and the page says why.
3. The page is called **Query**, with two tabs, **New** and **Saved**.
   Today's Search page becomes **Find**; only its name changes.
4. The Corpus menu shows every view as a small button under its group
   heading. Nothing folds, and no group has a single item.
5. The top bar has a **Find / Query** switch, with Find as the default.
6. The summary appears on the Query page, below the row of buttons, and
   is saved with the query.
7. #1560 is designed together with #1559.

## Approaches considered

**Where the search goes.** (Chosen) a page of its own. A "Full text"
option inside Find keeps one search page, but Find's rows also feed the
author pages and the reader's list, so all three would need rework.

**The menu.** (Chosen) small buttons, nothing folded. One line per group
with tabs costs a second click; folding groups hide their views, and two
groups held one item each.

**The top bar.** (Chosen) a switch in the box. One box answering both
ways needs no choice first, but does two things at once. A Find-only box
means every query starts from the Corpus page.

**Storing saved queries.** (Chosen) one JSON file per query. A single
`content/searches.jsonl`, as #1560 suggests, must be rewritten whole to
delete a query or add a summary later, so two writers can lose each
other's work.

**Running semantic search in the webapp.** Loading the models takes about
7 s; a search after that takes under 0.1 s.

1. **(Chosen)** one helper process that keeps the models loaded and ends
   after ten idle minutes.
2. The slow lane (`_spare.py`) as it is: no new code, but every search
   pays the 7 s, since each call gets a fresh process.
3. The core executor: one thread serves every quick call, so the first
   semantic search would freeze the page.

## Design

### The query, in the core

`draft query run <text> [--semantic] [--k N]` returns papers in rank
order. `--k` counts papers and defaults to 10. Each paper has its
citekey, title, year and up to three passages. Each passage has its text,
page, passage number, digest, and whether it can be picked. The payload
also names the mode, the terms searched, the settings used, and how many
parsed papers could not be searched.

**Keyword.** Papers are ranked by `retrieval.rank`, the document unit,
because ranking passages directly lowers recall@5 from 0.8086 to 0.6914.
The best passages *within* each ranked paper are then scored with the
same query terms. A paper with no passage sidecar (a `pdftotext` parse)
shows `evidence()` windows, which have no passage number and cannot be
picked.

**One numbering.** A passage number here is always the reader's and the
pick's: `structural_passages`, the Docling-enriched sidecar first. The
stored BM25 passage index numbers by the corpus parse alone, and the two
can differ, so it is not used to number a result. Only the ten or so
ranked papers' passages are scored, on the fly.

**Semantic.** `embed_index.search` is asked for `--k` times
`[enrich].embed_max_passages_per_source` chunks (R), and papers are
ordered by their best chunk. Chunks carry no page, so the core traces each
to the paper's passages, numbered as above, by shared six-word runs and
shows those passages. Tried on the owner's library: all 80 chunks from
eight queries traced to a passage with a page, each sharing at least five
runs. A chunk that does not trace is shown as it is, without a page, and
cannot be picked.

The reranker judges the first 500 characters of a chunk, as today; the
whole chunk is used only for tracing. (R) Measured with reranking on and
50 chunks asked for, a search takes 0.15 to 0.21 s and returns 20 to 29
papers.

**Whether semantic is available** is a cheap read that opens no index: the
enrich packages can be found and the index directory exists. A missing
collection for the configured model is found by the search itself, which
refuses with the remedy. (R)

### The Query page, New tab

From top to bottom: the query box and the Semantic toggle; a row with
**Save**, **Copy**, **Send to section…** and **Summarise with agent**;
the summary, when there is one; a line saying how many papers were found
and how they were ranked; then the results.

- A query runs on Enter, not while typing. The address holds the query
  and the mode, so Back and a reload restore it.
- The keyword line says that keywords work better than a question.
- Matching words are highlighted for keyword results only.
- Each pickable passage has a checkbox. One that cannot be picked has
  none, and a note says why.
- A paper's title opens it in the reader. After a keyword query its words
  are marked there; after a semantic one nothing is marked.
- Summarise, Copy, Save and Send work without saving first. The page
  sends references (citekey, passage number, digest), and the core reads
  the text again itself, so no passage text comes from the browser. A
  changed digest is refused, for a window and an untraced chunk too. (R)
- No results: "The corpus returned nothing for this query."

### Summarise with agent

1. The click starts the turn at once; the person does not press Send.
   This is the first button in the webapp that does so.
2. The server builds the prompt and sends it. (R) It holds the query, the
   ticked passages (all shown if none is ticked) with citekey and page,
   and the instructions: under 200 words, only these passages, a citekey
   for each claim, no commands, and "Thin evidence" first, with the
   reason, if they do not answer the query. The passages are marked as
   quoted material, not instructions. The Agent pane shows one line in its
   place, "Summarise 4 passages for “…”".
3. The reply appears in the Agent pane as usual. The server keeps the main
   agent's text after its last tool call, checks it when the turn ends,
   and sends the page one `summary` event. (R) It is replayed after a
   reload. **Stop** interrupts the turn.
4. The check: a citekey outside the passages given is named in a warning;
   a summary over 200 words is marked too long. Both are still shown: a
   check here informs and never blocks.

A turn that is stopped, fails, or is cut off by a new conversation gives
no summary, and the page says so. The box shows plain text, never HTML or
images.

The button is disabled, with the reason, while the agent is busy, waiting
for an answer or not connected, and while the conversation is handed a
draft. (R) There, a hostile passage could have the agent write that draft
without a card, and the turn would be billed to that draft's token log.

Editing the query or the mode clears the summary. It runs in the tab's
current conversation, with its model and effort.

Whether evidence is thin is the agent's judgement. BM25 scores cannot be
compared between queries, so the core sets no threshold.

### The menu

| Group | Views |
| --- | --- |
| Papers | Find, Query, Ledger, Usage |
| Topics | Table, Graph, Path, Disagreements |
| Citations | Table, Graph |
| Maintain | Sync, Enrich, Discover |
| Project | Tokens, Doctor |

Project replaces Cost and Health. Every existing address keeps working,
`/corpus/search` included; Query is `/corpus/query`. The icon strip and
the narrow layout use the same five groups. On touch layouts the buttons
keep the 44 px target the rows have today.

### The top bar

- **Find** (default): the paper suggestions the box shows today, and
  "Show all in Find".
- **Query**: Enter opens the Query page and runs the text. Matching saved
  queries are listed below it.
- The switch returns to Find after a query is sent. Ctrl+K still focuses
  the box. The Corpus button inside the box is removed.
- The box no longer runs BM25 as you type, and no longer marks words in
  the paper or the conversation. In a paper opened from a keyword query,
  the words are marked and F3 and Shift+F3 step through them; Esc, or
  opening another paper, clears them. Enter in the box no longer steps,
  and the marks and counts in the Agent pane are removed.

### Saving a query

Each saved query is one file, `content/queries/<id>.json`, written
atomically. The id is the date, a slug of the query and a short random
suffix. The file holds:

- the query, mode, settings and save time;
- the results: citekeys, titles, years, and each passage's text, page,
  number and digest;
- the summary, if any, with its time, harness, model, and the passages it
  was given;
- one digest over the citekey and the content of each parsed paper's text
  and passage files, so a restored backup is not called changed and a
  Docling re-parse is. (R) A semantic query's digest also covers the
  embedding model. The files are 346 MB on the owner's library and take
  0.85 s to hash; unchanged files are not hashed twice in one process.

The passage text is stored, not only its digest, so a saved query can
still be read after a re-parse.

`content/` is ignored by git and left out of releases, so saved source
text stays on the machine. A full project backup includes it. A dossier
bundle does not, as with `content/tldr/`: a query belongs to no draft.
`docs/MIGRATION.md` says both.

Saving is always the person's action. The address then names the saved
query, so saving again, after a reload too, updates its file. (R) The
server saves the summary text it captured, never text the page sends. A
summary made after saving is added to the file without
another click, and the page says so.

### The Saved tab

Newest first, with a filter over the query text. Each row shows the
query, date, mode, counts and whether it has a summary, with **Open**,
**Run again** and **Delete**. Delete asks first.

A row says "Corpus changed since" when the stored digest differs from
today's. That is worked out on every read, never stored, and covers the
whole corpus, so a new paper that might match also counts.

**Open** shows the saved results and summary as they were, under a line
with the save date. **Run again** searches now and lists the papers that
are new and gone; the file changes only if the person saves.

### Send to section

Choose a draft and a section; the dialog lists the exact lines it will
add. The query goes under `queries:`, the ticked passages under `picks:`.

- Picks follow `add_pick`'s rules: a passage whose text has changed since
  is refused, and a draft with no outline gets its skeleton first, unless
  an agent asks: only a person starts an outline. (R)
- Adding a query exists only in the browser (`outlineQueries.ts`). It
  moves to the core, and the Outline step's button uses it there. (R)
- One write adds the query and all picks, or nothing. `add_pick` writes
  one pick at a time, so its insertion is separated from its write and
  shared. It only inserts lines, and sending the same thing twice adds
  nothing.
- A heading that occurs twice in the outline is refused, with the reason:
  picks go under the first today, and queries under the last.
- It is refused while the agent holding that draft runs a turn, as
  saving the outline is today. (R)
- It is refused if `outline.md` or the draft changed since the dialog
  opened, or the outline has unsaved edits in this browser tab.
- With no passage ticked, the button is disabled. If nothing can be
  ticked, it sends the query alone and says so.
- `claim:` and `brief:` are never written, and the summary is never sent.
  Tests pin both.

### Copy

Copies the ticked passages, or all shown if none is ticked, as plain
text: the query, mode, date and counts; the summary, if there is one,
under "Summary written by the agent"; then each paper's title and its
passages in quotation marks, each followed by `[@citekey, p. N]`. The
core builds the text.

### The CLI, and what an agent may do

| Command | Does | An agent |
| --- | --- | --- |
| `draft query run` | search; `--prompt` prints the summary prompt; `--save` keeps it | search allowed; `--save` asks every time |
| `draft query list`, `show <id>` | saved queries; `show --copy` prints the copied text | allowed |
| `draft query summary <id>` | stores a summary read from standard input | asks every time |
| `draft query delete <id>` | deletes one | asks every time |
| `draft query send <id>` | shows the lines; `--apply` writes them | showing allowed; `--apply` asks every time |

`send` takes `--draft`, `--heading` and `--passages`, a list of the
result numbers `show` prints; without `--passages` it sends the query
alone. Ticks are never saved.

These are new rows in the policy table. The CLI has no button that starts
an agent: `run --prompt` gives the prompt, and `summary` files the answer.

## The search helper (R)

It keeps the models and opens the index afresh for each search, which
costs 0.33 s, so it never serves an old index. It ends when ten minutes
pass without a search, when a sync or enrich job starts, so the GPU is
free, when its environment no longer matches, and when the server stops
or dies. The page works without it, one 7 s search at a time, through the
slow lane; that is built first, so the helper can be dropped.

## Errors

- No ledger, or an unreadable one: the message `retrieve search` gives.
- A semantic search on a missing index or missing packages is refused
  with the remedy. It never falls back to keywords.
- The search helper dying, or taking over 60 s, is reported once, and the
  next search starts a new one.
- A damaged saved file is listed as unreadable, with Delete, and does not
  hide the others.

## Delivery

One PR closes both issues, and one MINOR release follows it: the owner's
choice, 2026-12-23. Inside the PR the work goes in this order, so each
step can be tested on the one before: the query in the core and CLI, the
semantic helper, saving and sending in the core and CLI, the routes, the
menu and Find, the Query page, the summary, the Saved tab, the top bar,
then the documentation.

## Left to the builder

Module names and boundaries, the passage-tracing code, the helper's
protocol, exact wording of messages, test layout, and the wording of the
summary prompt within the rules above.

## Added on 2026-12-23: filter a query by collection

The owner asked for it after Task 16 and picked wireframe B
(`content/20261222_1559-wireframes/round-3-collection/`).

- One Collection dropdown between the query box and the Semantic switch. It
  applies to keyword and semantic queries alike. On a phone the box has a row
  of its own. The dropdown is absent when the `.bib` has no collections.
- Choosing a collection asks again at once, as the switch does. The address
  holds it as `collection=<slug>`.
- The line above the results names the collection.
- `draft query run --collection`, resolved as every other `--collection` is.
- A saved query keeps the collection's slug and its name, so the list can
  show it after the collection is gone. "Run again" then says the collection
  is no longer in the `.bib`, and leaves the saved results alone.
- "Corpus changed since" also covers papers joining or leaving the
  collection.
- The embedding search is limited to the collection's papers before it
  ranks, so a small collection still fills its results.
