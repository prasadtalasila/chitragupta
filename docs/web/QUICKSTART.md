# 🚀 Quickstart in the webapp

**Terminal twin:** [the README's Quickstart](../../README.md#-quickstart).

Status: **how-to.**

This page assumes a project directory that `chitragupta init` made, as
the terminal twin's first block does. The webapp comes with `pip install
chitragupta-cli`; a git checkout needs a build
([PACKAGING.md](../PACKAGING.md#-what-carries-the-webapp)). To try the
webapp on sample papers first, follow the [beginner's
tutorial](TUTORIAL.md).

## 🔧 0. Start the webapp

```console
chitragupta webapp --agent claude
```

It serves on `127.0.0.1` only and opens your browser at a link that
carries a one-run token. `--agent` takes `claude`, `codex` or
`opencode`; a project set up for a single harness does not need it.
`--no-browser` prints the link instead, and `--port` picks the port.
[CLI.md](../CLI.md#-chitragupta-webapp) has the versions each harness
needs, and how to reach the webapp from another machine.

## 📥 1. Put the library in `papers/`

The webapp cannot do this step. Fill `papers/` with
`chitragupta-importer` or Zotero's own BibTeX export
([ZOTERO.md](../ZOTERO.md)).

## 🔄 2. Sync the corpus

1. Press **Sync** in the status bar. It opens **Corpus › Maintain › Sync
   and enrich**.
2. Leave **Re-parse every PDF** and **Remove papers no longer in the
   bibliography** clear on a first run.
3. Press **Start sync**.

The console shows `chitragupta corpus sync`, and the status bar shows
the progress, then the time of the last sync. [Import your
library](IMPORT-LIBRARY.md) has the rest.

## 🔍 3. Look at what it found

**Corpus › Papers › All papers** lists every paper, one row each. Choose a
row to see its details beside the table.

## 🧠 4. Optional: enrich

**Start enrich**, on the same page, runs the enrichment stages, each
named by what it does. Skip it on a first run.

## ✍ 5. Start a draft

1. Go Home: the name in the top bar, or `Ctrl+Shift+0`.
2. Under **Start a draft**, choose a card: Survey, Thesis chapter,
   Textbook chapter, Tutorial, Deep research, Digest or Book. In
   a window under about 1340px the cards are behind **+ New draft** once
   you have a draft.
3. Give the title, what the draft is about and its file, and press
   **Create draft**. After a confirmation the draft and its dossier
   exist, and the draft's page opens. (Book asks for a folder and starts
   the book.)
4. Press **Hand to agent**. The Agent pane's prompt box now holds the
   request. Read it, and send it with `Ctrl+Enter`. Nothing is sent
   before that.

[Write a draft](WRITING-A-DRAFT.md) follows it from there.

![Home: the paper search on top, the Start a draft cards on the left,
and the Continue tree on the right, each draft with its drift
and stale marks and a ⋯ menu](../images/web/home-desktop.png)
