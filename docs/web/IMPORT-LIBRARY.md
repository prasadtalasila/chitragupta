# 📚 Getting your library in, in the webapp

Status: **how-to.**

This page turns a filled `papers/` directory into a corpus, and assumes
the webapp is running ([Quickstart](QUICKSTART.md)).

## 📥 Filling `papers/`

Not in the webapp. In a terminal, run `chitragupta-importer`
([IMPORT-CORPUS.md](../IMPORT-CORPUS.md)), or export your library from
Zotero as BibTeX with **Export Files** ticked, saved as `bibliography`
in `papers/`.

## 🔄 Syncing what is in `papers/`

**Sync** in the status bar opens **Corpus › Maintain › Sync and enrich**.
Its left half runs `chitragupta corpus sync` as a job:

1. Leave both boxes clear for an ordinary sync, and press **Start sync**.
2. Watch the progress, paper by paper, in the view and the status bar.
   **Stop** ends the job and keeps the papers parsed so far. Closing the
   tab does not stop it.
3. When it ends, the page shows the result above the options, and the
   status bar gives the time of the last sync.

Only one sync or enrich runs at a time, as in a terminal, so every
option is off until it ends.

Two boxes change what your corpus keeps. With either ticked, Start sync first
opens a confirmation:

| Box | The CLI's flag | What the confirmation says |
| --- | --- | --- |
| **Re-parse every PDF** | `--reparse` | every PDF is parsed again, which takes about as long as the first sync |
| **Remove papers no longer in the bibliography** | `--remove-stale` | which papers the last sync in this webapp found stale, or that a plain sync should run first to find them. Their parsed text stays on disk |

![Sync and enrich while a re-parse runs: the progress bar with Stop
below it, the Sync and Enrich options turned off, the console showing
chitragupta corpus sync --reparse, and the status bar repeating the
progress](../images/web/sync-desktop.png)

## 🔍 Checking what the sync found

**Corpus › Papers › All papers** is `chitragupta corpus ledger` as a
sortable table. Each row's status is Parsed, No PDF, Not yet parsed or
Parse failed. A column of No PDF means the paths in `bibliography.bib`
no longer lead to the PDFs, usually because the exported folder was
renamed or moved, or **Export Files** was not ticked.

![Corpus › Papers › All papers: the five sample papers as a table, one row
chosen and its details in a popup over the
table](../images/web/corpus-ledger-desktop.png)

## 🧠 Enriching the corpus

**Start enrich**, on the right of the same page, runs `chitragupta
enrich` as a job. With no box ticked, every stage runs. Each box names
what its stage does:

| Box | The CLI's stage |
| --- | --- |
| Parse layout and passages (Docling) | `docling` |
| Build the semantic index | `embed` |
| Cluster the papers into topics | `bertopic` |
| Gather the papers' own keywords | `extract-keywords` |
| Match your seed topics | `seed-topics` |
| Join seed and emergent topics | `converge` |
| Build the topic graph | `topic-graph` |

- **Only the papers this draft cites** (`--for-draft`) narrows the
  Docling stage to one draft's citekeys. It is refused with any other
  stage ticked.
- **Where it runs** is `--target`, which changes nothing by itself: each
  stage probes its own prerequisites.

[RETRIEVAL.md](../RETRIEVAL.md) says which stage is worth its cost.

## 🏷 Collections and citekeys

Zotero collections, where papers come from and how a citekey is spelt are
settled before the sync, in your reference manager or `papers/`. A
citekey must also work as a filename: a sync skips one that holds `/`,
`\`, `:` or another character a filename cannot, and names it. Rename it
in your reference manager, export again and sync.
