# 🚀 Quickstart in the webapp

**Terminal twin:** [the README's Quickstart](../../README.md#-quickstart).

Status: **how-to.**

**Written for** someone with a project directory who would rather click
than type once chitragupta is installed. **Assumed:** `chitragupta
init` has made the project, as the terminal twin's first block does.
The webapp needs the `webapp` extra (`pip install
'chitragupta-cli[webapp]'`) or, in a git checkout, a build
([PACKAGING.md](../PACKAGING.md#-what-carries-the-webapp)).
**Not covered here:** installing, and exporting the library from
Zotero. The terminal twin and [ZOTERO.md](../ZOTERO.md) cover both; the
webapp reads `papers/` as it finds it.

## 🔧 0. Start the webapp

```console
chitragupta webapp --agent claude
```

It serves on `127.0.0.1` only and opens your browser at a link that
carries a one-run token. Its options:

- `--no-browser` prints the link instead of opening it.
- `--port` picks the port; without it, the system picks a free one.
- `--agent claude|codex|opencode` picks the agent harness. A project
  `chitragupta init` made is set up for all three, so it needs
  `--agent`; one set up for a single harness uses that one without it.
  Codex needs 0.173.0 or later, and OpenCode 1.19.6 or later with
  ripgrep.
- `--json` prints the paths of this project's private runtime folder
  and its files, and exits without serving.

There is no way to bind another address. From another machine, use an
SSH tunnel.

## 📥 1. Put the library in `papers/`

The webapp cannot do this step. Fill `papers/` with
`chitragupta-importer` or Zotero's own BibTeX export, as the terminal
twin's step 1 and [ZOTERO.md](../ZOTERO.md) say.

## 🔄 2. Sync the corpus

1. Open **Corpus › Maintain › Sync**, or press **Sync** in the status
   bar.
2. Leave **Re-parse every PDF** and **Remove papers no longer in the
   bibliography** clear on a first run.
3. Press **Start**.

The console shows `chitragupta corpus sync`, and the status bar shows
the progress. [Import your library](IMPORT-LIBRARY.md) has the rest.

![Corpus › Maintain › Sync while a re-parse runs: the progress bar
reads 2 of 5, a Stop button below it, the console shows chitragupta
corpus sync --reparse, and the status bar repeats the
progress](../images/web/sync-desktop.png)

## 🔍 3. Look at what it found

**Corpus › Papers › Ledger** lists every paper, one row each. Choose a
row to see its details beside the table. It is the same read as
`chitragupta corpus ledger`.

## 🧠 4. Optional: enrich

**Corpus › Maintain › Enrich** runs the enrichment stages, each named
by what it does. Skip it on a first run, as the terminal twin says.

## ✍ 5. Start a draft

1. Go Home: the name in the top bar, or `Ctrl+Shift+0`.
2. Under **Start a draft**, choose a card: Survey, Thesis chapter,
   Textbook chapter, Tutorial, Deep research, Digest or Book.
3. A genre card's dialog asks for a title, what the draft is about
   and where its file goes (**Simple**), or the reader, the argument and
   an outline too (**Advanced**). **Create draft** makes the draft and
   its dossier after a confirmation and opens the draft's page. (Book
   asks for a folder and starts the book after a confirmation.)
4. On the draft's page, press **Hand to agent**. The Agent pane's
   prompt box now holds the request. Read it, and send it with
   `Ctrl+Enter`. Nothing is sent before that.

[Write a draft](WRITING-A-DRAFT.md) follows it from there.

![Home: the paper search on top, the Start a draft cards on the left,
the Continue list of drafts on the right, and a draft's Open dialog
offering Agent, Read and Edit](../images/web/home-desktop.png)
