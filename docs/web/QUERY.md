# ❓ Query your papers in the webapp

**Terminal twin:** [`chitragupta draft query`](../CLI.md#-chitragupta-draft-query).

Status: **how-to.**

Ask what your papers say about a subject before there is a draft: read
the passages that answer, have the agent summarise them, keep the query,
and send what you found to a draft's outline. You need a synced corpus
([Import your library](IMPORT-LIBRARY.md)).

The screenshots come from the [sample project](../examples/README.md).

## 🔎 Step 1: ask

1. Open **Corpus › Papers › Query**, or choose **Query** in the top
   bar's box.
2. Type a few keywords and press `Enter`. Nothing runs while you type.

Keywords work better than a question. A paper's title opens it in the
reader with your words marked; `F3` and `Shift+F3` step through them and
`Esc` clears them.

![Corpus › Query: a query with its collection menu and Semantic switch,
the Save, Copy, Send to section and Summarise with agent buttons, the
Summary length slider, the agent's summary, and one paper with its passage and
page](../images/web/query-desktop.png)

Each paper shows up to three passages, with their pages. **Semantic**
ranks by meaning instead of by words. It needs the embedding index that
`chitragupta enrich --stages embed` builds; without one the switch is
off and the page says why. The first semantic search loads its models
and takes about ten seconds, and the ones after it about one. A semantic
search waits while a sync or enrich runs.

**All collections** holds the query to one collection of your `.bib`, and
to the ones beneath it, with Semantic on or off. The menu is missing when
your `.bib` has no collections ([IMPORT-CORPUS.md](../IMPORT-CORPUS.md)).

A passage you can tick is one a draft can pick. Text with no page has no
number in its paper, so it cannot be ticked.

## 🧾 Step 2: summarise

Tick the passages you want, or none to use them all, set **Summary
length**, and press **Summarise with agent**. This sends the request at
once; you do not press Send. The length runs from 50 to 600 words, and
the page remembers your last choice. The summary appears below the
buttons, and it begins with "Thin evidence" when the passages do not
answer the query.

Check it against the passages. The page points out a citekey the agent
was not given and a summary longer than the length you asked for, and
still shows both. The
summary is the agent's text, so nothing here writes it into a draft or
an outline.

The button is off while the agent is busy, and while a draft is
[handed to it](WRITING-A-DRAFT.md#-step-4-hand-it-to-the-agent). While
the agent summarises, an earlier *For this conversation* answer does not
count: it asks you again before any write.

## 💾 Step 3: keep it

**Save** keeps the query, every passage shown and the summary in
`content/queries/`. A summary made after saving is added without another
click. Saving the query again keeps its summary only while the passages
it was written from are still among those saved. The **Saved** tab lists
what you kept:

![The Saved tab: a filter box and one saved query with its date, mode,
counts and "Summary", and Open, Run again and
Delete](../images/web/query-saved-desktop.png)

- **Open** shows the results and summary as they were saved, even after
  a paper was parsed again.
- **Run again** searches now and lists the papers that are new and gone.
  The saved copy changes only if you press Save. When the query's
  collection has left your `.bib`, it says so and searches nothing.
- **Corpus changed since** means that a paper was added, removed or
  parsed again after you saved, whether or not it matches the query. For
  a query held to a collection, it also means that a paper joined or left
  that collection.

**Copy** puts the ticked passages, or all of them, on the clipboard as
plain text, each quoted and cited.

## 📌 Step 4: send it to a draft

1. Tick passages and press **Send to section…**.
2. Choose a draft that has a dossier, and a section.
3. Read the lines it will add to `outline.md`, and press **Send**.

![Send to section: a draft and a section chosen, and the exact lines to
be added under queries and picks](../images/web/query-send-desktop.png)

The query goes under `queries:`, without its collection, and the
passages under `picks:`
([OUTLINE-AND-RETRIEVAL.md](OUTLINE-AND-RETRIEVAL.md)). It only adds
lines, sending the same thing twice adds nothing, and `claim:` is never
written. When nothing in the result can be ticked, the query goes alone. A
draft with no outline gets one first, built from its headings.
