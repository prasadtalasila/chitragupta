# 🚀 Quickstart in the webapp

**Terminal twin:** [the README's Quickstart](../../README.md#-quickstart).

Status: **how-to.**

**Written for** someone with a project directory who would rather click
than type after the install. **Assumed:** chitragupta is installed and
`chitragupta init` has made the project, as the terminal twin's first
block does; the webapp needs the `webapp` extra
(`pip install 'chitragupta-cli[webapp]'`) or, in a git checkout, a
build ([PACKAGING.md](../PACKAGING.md#-what-carries-the-webapp)).
**Not covered here:** installing, and exporting the library from
Zotero, which only the terminal twin and
[ZOTERO.md](../ZOTERO.md) cover: the webapp starts once a project exists
and reads `papers/` as it finds it.

## 🔧 0. Start the webapp

```console
chitragupta webapp
```

It serves on `127.0.0.1` only and opens your browser at a link carrying
a one-run token; `--no-browser` prints the link instead, `--port` picks
the port, and `--agent claude|codex|opencode` picks the agent harness,
by default the one the project is set up for. From another machine, use
an SSH tunnel: there is no way to bind another address.

## 📥 1. Put the library in `papers/`

The webapp cannot do this step. Fill `papers/` with
`chitragupta-importer` or Zotero's own BibTeX export, as the terminal
twin's step 1 and [ZOTERO.md](../ZOTERO.md) say.

## 🔄 2. Sync the corpus

Open **Corpus › Maintain › Sync**, or press **Sync** in the status bar,
and press **Start**. Leave both boxes clear on a first run: **Re-parse
every PDF** and **Remove papers no longer in the bibliography** each
ask first. The console shows `chitragupta corpus sync`, and the status
bar shows the progress. [Import your library](IMPORT-LIBRARY.md) has
the rest.

![Corpus › Maintain › Sync while a re-parse runs: the progress bar
reads 2 of 5, a Stop button below it, the console shows chitragupta
corpus sync --reparse, and the status bar repeats the
progress](../images/web/sync-desktop.png)

## 🔍 3. Look at what it found

**Corpus › Papers › Ledger** lists every paper, one row each; choosing a
row shows its details beside the table. It is the same read as
`chitragupta corpus ledger`.

## 🧠 4. Optional: enrich

**Corpus › Maintain › Enrich** runs the enrichment stages, chosen by
what each does. Skip it on a first run, as the terminal twin says.

## ✍ 5. Start a draft

Go Home (the name in the top bar, or `Ctrl+Shift+0`). Under **Start a
draft**, choose a card: Survey, Thesis chapter, Textbook chapter,
Tutorial, Deep research, Digest or Book. A genre card asks what the
draft is about and where its file goes, then fills the Agent pane's
prompt box with the request; nothing is sent until you send it with
`Ctrl+Enter`. [Write a draft](WRITING-A-DRAFT.md) follows it from
there.

![Home: the paper search on top, the Start a draft cards on the left,
the Continue list of drafts on the right, and a draft's Open dialog
offering Agent, Read and Edit](../images/web/home-desktop.png)
