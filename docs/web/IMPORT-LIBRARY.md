# 📚 Getting your library in, in the webapp

**Terminal twin:** [Getting your library in from Zotero](../ZOTERO.md).

Status: **how-to.**

This page turns a filled `papers/` directory into a corpus, and assumes
the webapp is running ([Quickstart](QUICKSTART.md)).

## 📥 Filling `papers/`

Not in the webapp. In a terminal, run `chitragupta-importer`, or export
from Zotero, as the terminal twin shows.

## 🔄 Syncing what is in `papers/`

**Corpus › Maintain › Sync**, or **Sync** in the status bar, runs
`chitragupta corpus sync` as a job:

1. Leave both boxes clear for an ordinary sync, and press **Start**.
2. Watch the progress, paper by paper, in the view and the status bar.
   **Stop** ends the job and keeps the papers parsed so far. Closing the
   tab does not stop it.
3. When it ends, the view shows the result and the status bar's last
   sync moves on.

Only one sync or enrich runs at a time, as in a terminal.

Two boxes change what the ledger keeps. With either ticked, Start first
opens a confirmation:

| Box | The CLI's flag | What the confirmation says |
| --- | --- | --- |
| **Re-parse every PDF** | `--reparse` | every PDF is parsed again, which takes about as long as the first sync |
| **Remove papers no longer in the bibliography** | `--remove-stale` | which papers the last sync in this webapp found stale, or that a plain sync should run first to find them. Their parsed text stays on disk |

![Corpus › Maintain › Sync while a re-parse runs: the progress bar
reads 2 of 5 with Stop below it, the console shows chitragupta corpus
sync --reparse, and the status bar repeats the
progress](../images/web/sync-desktop.png)

## 🔍 Checking what the sync found

**Corpus › Papers › Ledger** is `chitragupta corpus ledger` as a
sortable table. Each row's status is Parsed, No PDF, Not yet parsed or
Parse failed. A column of No PDF is the terminal twin's attachment-path
trap.

![Corpus › Papers › Ledger: the five sample papers as a table, one row
chosen and its details beside the
table](../images/web/corpus-ledger-desktop.png)

## 🧠 Enriching the corpus

**Corpus › Maintain › Enrich** runs `chitragupta enrich` as a job. With
no box ticked, every stage runs. Each box names what its stage does:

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
- **Where it runs** is `--target`, which
  [CLI.md](../CLI.md#-chitragupta-enrich) calls informational: each
  stage probes its own prerequisites.

[RETRIEVAL.md](../RETRIEVAL.md) says which stage is worth its cost.

## 🏷 Collections, upgrades and citekeys

Zotero collections, upgrading from 6.x, where papers come from, and the
rule that a citekey must work as a filename are settled before the sync,
in Zotero or `papers/`. The terminal twin covers them.
