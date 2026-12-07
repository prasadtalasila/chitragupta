# 📚 Getting your library in, in the webapp

**Terminal twin:** [Getting your library in from Zotero](../ZOTERO.md).

Status: **how-to.**

**Written for** anyone turning a filled `papers/` directory into a
corpus from the browser. **Assumed:** the webapp is running
([Quickstart](QUICKSTART.md)). **Not covered here:** how the
bibliography and its PDFs get into `papers/`, which the webapp cannot
do; the terminal twin has both routes.

## 📥 With chitragupta-importer

Not in the webapp: run `chitragupta-importer` in a terminal, as the
terminal twin shows, then come back for the sync below.

## 📤 With a plain Zotero BibTeX export

Not in the webapp either: export from Zotero into `papers/`, as the
terminal twin's numbered steps say, then sync.

## 🔄 Syncing what is in `papers/`

**Corpus › Maintain › Sync**, or **Sync** in the status bar, runs
`chitragupta corpus sync` as a job:

1. Leave both boxes clear for an ordinary sync, and press **Start**.
2. The view and the status bar show the progress paper by paper; **Stop**
   cancels the job. The console holds one entry, `chitragupta corpus
   sync`, which grows as the job runs.
3. When it ends, the view shows the result and the status bar's last
   sync moves on.

Two boxes change what the ledger keeps, and each asks first in a dialog
whose focus starts on Cancel:

| Box | The CLI's flag | What the dialog says |
| --- | --- | --- |
| **Re-parse every PDF** | `--reparse` | every PDF is parsed again, which takes about as long as the first sync |
| **Remove papers no longer in the bibliography** | `--remove-stale` | which papers the last sync in this webapp found stale, or that a plain sync should run first to find them |

![Corpus › Maintain › Sync while a re-parse runs: the progress bar
reads 2 of 5 with Stop below it, the console shows chitragupta corpus
sync --reparse, and the status bar repeats the
progress](../images/web/sync-desktop.png)

Only one sync or enrich runs at a time, as in a terminal.

## 🔍 Checking what the sync found

**Corpus › Papers › Ledger** is `chitragupta corpus ledger` as a
sortable table, with the chosen row's details beside it, and **Search**
is the same table for a search by field. Each row's status reads
Parsed, No PDF, Not yet parsed or Parse failed; a column of No PDF is
the terminal twin's attachment-path trap.

![Corpus › Papers › Ledger: the five sample papers as a table, one row
chosen and its details beside the
table](../images/web/corpus-ledger-desktop.png)

## 🧠 Enriching the corpus

**Corpus › Maintain › Enrich** runs `chitragupta enrich` as a job, with
each stage named by what it does:

| Box | The CLI's stage |
| --- | --- |
| Parse layout and passages (Docling) | `docling` |
| Build the semantic index | `embed` |
| Cluster the papers into topics | `bertopic` |
| Gather the papers' own keywords | `extract-keywords` |
| Match your seed topics | `seed-topics` |
| Join seed and emergent topics | `converge` |
| Build the topic graph | `topic-graph` |

No box ticked runs every stage. **Only the papers this draft cites**
(`--for-draft`) narrows the Docling stage to one draft's citekeys, and
is refused with any other stage ticked, as in a terminal. **Where it
runs** is `--target`, which [CLI.md](../CLI.md#-chitragupta-enrich)
calls informational: each stage probes its own prerequisites. Which
stage is worth its cost is [RETRIEVAL.md](../RETRIEVAL.md)'s question.

## 🏷 Collections, upgrades and citekeys

Keeping Zotero collections, upgrading from 6.x, where papers come from
and the rule that a citekey must work as a filename are all decided
before the sync, in Zotero or `papers/`, so the webapp has no part in
them: read those sections of the terminal twin.
