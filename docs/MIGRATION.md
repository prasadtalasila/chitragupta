# 🧳 Backing up, restoring and moving a project

**Webapp twin:** [Back up a draft in the webapp](web/BACKUP.md).

Status: **how-to.**

Keep a copy of your drafts safe, get last month's draft back, or move a
working project to a new directory, computer or container.

## ⚡ The short answer

- `chitragupta draft dossier export` writes one `.tar.gz` of your
  drafts, their dossiers and review reports;
  `chitragupta draft dossier restore <archive> --force` puts them back.
- To move a project, copy the whole directory keeping file modification
  times (`rsync -a`, `cp -a` or `tar`), then make a new `.venv-full`, run
  `chitragupta init` again and `chitragupta corpus sync`. It re-parses
  nothing.
- On a new computer, also run `chitragupta doctor`, and check absolute
  paths in `config.toml` and absolute PDF paths in `bibliography.bib`.

## 📦 What a project holds

A project is the directory that holds `config.toml`, and everything
chitragupta reads or writes is under it unless `config.toml` points
elsewhere. The webapp also keeps a few files per project, its security
log among them, in `~/.local/state/chitragupta/`
(`%LOCALAPPDATA%\chitragupta\` on Windows); a moved project starts new
ones. `content/` here means whatever `[content].dir` (or the
`CONTENT_DIR` environment variable) names. The ledger stores relative
paths, so a moved project finds every file without re-parsing. The table
sorts the contents by what losing them costs.

| Path | What it is | If you lose it |
| --- | --- | --- |
| `config.toml` | Your settings | Copy `config.toml.example` again and redo your edits |
| `papers/bibliography.bib` and its PDF folder | Your reference manager's export, the source of truth for every citekey | Export it again. chitragupta never writes it |
| `papers/citation-network.gexf`, `papers/openalex.lock` | The optional citation network, and the OpenAlex ID of each citekey | [Build it again](IMPORT-CORPUS.md#-building-the-citation-network-optional); IDs you pinned by hand in the lock are lost |
| `content/drafts/` | Your drafts | Lost, without a bundle or backup |
| `content/dossiers/` | Each draft's scope, kept evidence, rejected candidates, revision log, snapshots and authorship record | Lost. A reviser no longer knows how the draft was made |
| `content/specs/` | A book's outline and sign-off record | Lost; not in a dossier bundle |
| `content/review/` | Review reports and accepted agenda items | Rerun the review aids; accepted items come back open |
| `content/acronyms.toml`, `content/seed_topics.toml`, `content/verbatim_allowlist.toml`, `content/style/style_exceptions.toml`, `content/unicode-extra.tex`, `content/tldr/`, `content/style/citekeys/` | Files you wrote or approved by hand | Lost; not in a dossier bundle |
| `content/queries/` | The queries you saved, with their passages and summaries ([web/QUERY.md](web/QUERY.md)) | Lost; not in a dossier bundle, since a query belongs to no draft |
| `content/style/spelling.txt` | The words the spelling check accepts for this project | Lost: those words are reported again; not in a dossier bundle |
| `content/style/actions.json` | The actions you saved or changed for rewriting selected words ([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-rewriting-words-you-select)) | Lost, and the built-in ones get their first wording back; not in a dossier bundle |
| `content/style/preferences.json` | The style preferences you accepted, and the proposals you put off ([CLI.md](CLI.md#-chitragupta-draft-preferences)) | Lost: their findings are reported again. The choices behind them are in the dossiers, so they are proposed again; not in a dossier bundle |
| `content/tokens.jsonl` | Each session's token total per draft ([TOKENS.md](TOKENS.md)) | A dossier bundle carries the lines that name its drafts, and `dossier restore` appends those the project's log lacks. Lines naming no draft are lost |
| `content/rendered/` | PDFs and `.tex` built from your drafts | Run `chitragupta draft render` again |
| `content/ledger.sqlite` | What `sync` knows about each paper | Run `chitragupta corpus sync` |
| `content/parsed/` | The text extracted from each PDF | `corpus sync` re-parses; Docling's new text may differ slightly |
| `content/docling/`, `content/docling_cache.json`, `content/chroma/`, topic files | The `enrich` layer's outputs | Run `chitragupta enrich` again (slow) |
| `content/retrieval_index.json`, `content/retrieval_passage_index.json`, `content/overlap/` | Search and overlap caches | Nothing; they rebuild when needed |
| `content/pipeline.lock.db` and its `.holder` file | The lock that stops two writers at once | Nothing; the lock lives in the process, so a copy is useless but harmless |
| `.claude/`, `.codex/`, `.agents/`, `.opencode/`, `assets/`, `docs/` | What `chitragupta init` wrote | Run `chitragupta init` again; edits of your own are lost |
| `logs/`, `.venv-full/` | This machine's logs and Python environment | Do not copy; make a new venv |

### The style files that moved to `content/style/`

A project made by an earlier release keeps these files one level up. Each
is still read there, with a note, until the new place has one. With both,
only the new one is read.

| Old place | New place | What to do |
| --- | --- | --- |
| `content/style_exceptions.toml` | `content/style/style_exceptions.toml` | Move the file. If both exist, merge their `terms` into the new one and delete the old one |
| `content/actions.json` | `content/style/actions.json` | Nothing, or move the file: the next `draft actions save` or `delete` writes the whole list to the new place and deletes the old file |
| `content/style-notes/<citekey>.md` | `content/style/citekeys/<citekey>.md` | Move the files. `draft style-notes write` puts a paper's note in the new folder and deletes its old one. If a paper has a note in both folders, only the new one is read: delete the old one |

### Going back to an earlier release

A release before 9.44 drops an agent's rows from a dossier's
`style-dismissed.md` when it next writes that file. It reads yours, and
keeps them.

## 💾 Backing up drafts: dossier export and restore

A bundle is how to back drafts up: `content/` is not in version control,
because dossiers quote copyrighted papers.

```bash
# Everything: every draft, its dossier and its review reports
chitragupta draft dossier export

# One draft or one topic, plus its rendered PDFs
chitragupta draft dossier export digital-twins-for-software-engineers --with-rendered

# One version of one draft, by its number or label
chitragupta draft dossier export digital-twins/survey --at "sent to supervisor"

# Choose the archive's name and place
chitragupta draft dossier export --out ~/backups/drafts.tar.gz

# See the backup files in the project folder, and what each holds
chitragupta draft dossier backups

# Restore: the first command only reports, the second writes
chitragupta draft dossier restore drafts-all-2026-10-05.tar.gz
chitragupta draft dossier restore drafts-all-2026-10-05.tar.gz --force
```

### What goes in the bundle

`drafts/`, `dossiers/` and the `.md` and `.json` files of `review/`
(each draft's `<stem>.accepted.json` included). `--with-rendered` adds
`rendered/` and the reports' `.tex` and `.pdf`, which are large. Paths are
relative to `content/`, so a bundle restores into a project whose
`[content].dir` has another name. The default name is
`drafts-<names>-<date>.tar.gz`, or `drafts-all-<date>.tar.gz`, in the
current directory. While a file has that name, the new one gets `-2`, `-3`
and so on, so no backup replaces another. A name you give with `--out` is
written as you say, even over an existing file. The file appears only once
it is whole: an export that stops leaves none, and an earlier one as it was.

Naming a topic, or nothing, bundles every file under it. Naming one
draft bundles that draft's file, the figures its markers name, its
dossier and its review reports. A symlinked file is refused, since
`restore` refuses an archive with a link in it. A dossier's record of who
wrote what goes along, less the files in it that belong to one machine.
How this differs from a snapshot is in [Snapshot, mark-revision and export
compared](DRAFT-ITERATION.md#-snapshot-mark-revision-and-export-compared).

### One version alone

`--at REF` bundles one draft as one of its snapshots holds it. `REF` is
what `dossier rollback` takes: a number, a label or a folder name. The
bundle holds that version's draft, its figures and its dossier's top-level
files, under the paths the live ones have, so any release can restore it.
It leaves out the other versions, the review reports, the renders, the
token log and everything written after that version.

It also holds the authorship record up to that version. **Do not take a
one-version bundle as safe to send because the version is.** That record
holds words that were written and then deleted before the version was
taken, and `evidence.md` quotes copyrighted papers. To share only the text,
send a render. When the record cannot be read, or does not hold that
version's text, the bundle leaves it out and says so. It also says so when
it leaves out a declared author because the declaration was made later.

### What stays out of the bundle

- `content/ledger.sqlite`, `content/parsed/` and the `enrich` outputs,
  which can be made again from your PDFs.
- `papers/bibliography.bib` and the PDFs, which belong with your
  reference manager's backup.
- `content/specs/`, `content/acronyms.toml`, `content/seed_topics.toml`,
  `content/verbatim_allowlist.toml`, `content/style/style_exceptions.toml`,
  `content/unicode-extra.tex`, `content/tldr/`, `content/style/citekeys/`,
  `content/queries/`, `content/style/actions.json`,
  `content/style/preferences.json`, `content/style/spelling.txt`,
  `content/profiles/` (your reader cards),
  the lines of `content/tokens.jsonl` that name no bundled draft, and
  `config.toml`. Keep these with a [full backup](#-a-full-backup).

### How restore protects you

- Without `--force` it only lists the new files and the files it would
  overwrite. Read the list first: a restore can overwrite a newer draft.
- With `--force` it first saves every file it would overwrite with other
  bytes, in one new file in the project folder,
  `drafts-before-restore-<date>.tar.gz`, and names it. Restore that file to
  go back; a file that only the first restore brought stays. If it cannot
  be made, nothing is restored. Files under `content/rendered/` are not
  saved, since you can render again.
- A restore that stops part-way, on a full disk for example, says that some
  files may already be the backup's, and where what was here is.
- A file that is the same here is left alone. A text that changed gets the
  time of the restore, so the reports and renders made since count as older
  than it. The backup's own reports stay as current, or as old, as they were.
- It reads the whole archive first. If the file is cut off or damaged, or
  any entry is a link or device file, has an absolute path, climbs out with
  `..`, or lies outside `drafts/`, `dossiers/`, `rendered/` and `review/`,
  it refuses the whole archive and writes nothing.
- It refuses, before its first write, an archive with a file where this
  project has a folder, or a folder where it has a file.
- It refuses, as early, a name with a control character, such as a line
  break, on every system. On Windows it also refuses a name Windows cannot
  have, such as `NUL.md`, or one with a backslash or a `:`; on Linux and
  macOS these are ordinary names, which come back as they were. Unpack a
  refused archive elsewhere, rename the file, then pack it again. `export`
  never refuses for a name: it writes the backup, and says which files must
  be renamed before it can be restored, or restored on Windows.
- Where the disk ignores letter case, it refuses two files that differ only
  in case.
- A restored word keeps the author that the record gives it, in the bundle
  or in this project. When neither record knows the text, the new words
  count as yours. If this project had no record of the draft, you can still
  [declare their author](CLI.md#-declaring-an-author). If it had one, the
  restore has recorded those words as yours, and that cannot be declared.
- It limits how many files an archive may hold, and not how large they are,
  so restore only archives you made or trust
  ([SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#archive-restore-denial-of-service-limits)).

## 🗄 A full backup

A full backup keeps the whole project, so a restored copy needs no
re-parse. Keep file modification times:

```bash
# from the directory that contains the project
tar --exclude='project/.venv-full' \
    --exclude='project/logs' \
    --exclude='project/content/pipeline.lock.db*' \
    --exclude='project/content/.pipeline.lock.db*' \
    -czf project-backup-2026-10-05.tar.gz project
```

Replace `project` with your directory's name; leave out `papers/` if
your reference manager backs it up. Back up while no `sync`, `enrich`
or `render` is running, so the ledger is not caught mid-write.

## 📁 Moving to another directory

On the same computer:

1. Let any running `sync`, `enrich` or `render` finish.
2. Move or copy the directory keeping modification times:
   `mv thesis ~/work/thesis` or `rsync -a thesis/ ~/work/thesis/`.
3. If `.venv-full` is inside the project, delete it and make a new one,
   as in [CLI.md](CLI.md#-installing): a venv records its own path and
   breaks when moved.
4. Run `chitragupta init` in the new directory, and answer `y` where it
   asks to add the hooks and terminal policy. It leaves every other file
   as it is.
   The policy in each agent's config records the project's path and
   Python, and an agent whose recorded Python is gone has its tool calls
   refused.
5. In the new `config.toml`, check `[bib].path`, `[content].dir`,
   `[render].csl`, `[style].vale_config`, `[style].acronyms` and
   `[enrich].keywords_path`. A relative value (the default) moves with
   the project; an absolute one into the old directory must be edited.
6. Update `CHITRAGUPTA_PROJECT`, `BIB_FILE` or `CONTENT_DIR` if you set
   them in a shell profile or launcher; they win over `config.toml`.
7. Run `chitragupta corpus sync`. Expect `0 parsed` and every document
   `unchanged`. Then `chitragupta doctor` says whether anything still
   names the old place.

If the copy lost modification times, `sync` hashes every PDF (SHA-256)
before deciding nothing changed: slower, but no re-parse. The `enrich`
Docling cache compares modification times, so it re-parses every PDF.

To rename `content/`, rename the directory, set `[content].dir`, and
run `sync`.

## 💻 Moving to another computer

### 1. Install chitragupta on the new computer

Follow [CLI.md](CLI.md#-installing): make a fresh `.venv-full` and
`pip install chitragupta-cli` (with the `[enrich]` extra if you use it),
at the old computer's version or newer. On Windows, read
[WINDOWS.md](WINDOWS.md) first.

### 2. Copy the project

Bring the whole directory across, keeping modification times:

```bash
rsync -a --exclude .venv-full --exclude logs \
      --exclude 'content/pipeline.lock.db*' --exclude 'content/.pipeline.lock.db*' \
      old-machine:thesis/ ~/thesis/
```

Or unpack a [full backup](#-a-full-backup) with `tar -xzf`, which keeps
the stored times.

Then run `chitragupta init` in it, for the reason in
[Moving to another directory](#-moving-to-another-directory).

To bring only your writing and rebuild the corpus, run `chitragupta
init` in an empty directory, copy `config.toml`, `papers/` and
`content/specs/` across, restore a dossier bundle with `--force`, and
run `sync`. Parsing and `enrich` then start from scratch.

### 3. Check the paths the copy cannot fix

Check the six path settings from
[Moving to another directory](#-moving-to-another-directory): an
absolute path such as `/home/ana/Zotero/export.bib` does not exist on
the new machine.

Then check each `file` field in `bibliography.bib`. chitragupta reads a
PDF only inside the bib file's directory or below it. A relative path
such as `files/12/smith2024.pdf` moves with `papers/`. An absolute one
such as `/home/ana/Zotero/storage/ABCD1234/smith2024.pdf` is refused
unopened, `sync` reports the entry as having no PDF, and the run exits
with code 3.

The clean fix is to import or export again on the new computer
([IMPORT-CORPUS.md](IMPORT-CORPUS.md)), with the PDFs beside the bib file. Or point
`[bib].path` at the PDFs' real directory, or remove the `file` field
([CLI.md](CLI.md#-why-an-attachment-has-to-live-beside-the-bib-file)).

### 4. Check the machine

```bash
cd ~/thesis
chitragupta doctor
```

`doctor` reports missing programs and fonts, a missing `enrich` extra, a
PyTorch build that does not match the GPU, and agent hooks that cannot
start. `sync` with the default parser needs pdftotext, `render` needs
pandoc and, for a PDF, LuaLaTeX.

### 5. Sync and look at the result

```bash
chitragupta corpus sync
```

Expect `0 parsed`. Then run `chitragupta draft dossier status --all` to
see whether any draft's evidence moved. With the `docling` backend a
re-parsed PDF's text can differ slightly, so the review aids may place a
kept quote elsewhere; copying `content/parsed/` across avoids this.

## 🐳 Sharing a project between a container and the host

[DOCKER.md](../DOCKER.md) mounts your project at `/workspace` in the
container. The ledger stores nothing that depends on the mount point, so
a `sync` on the host and a `search` in the container (or the reverse)
find the same text and parse nothing again. The agents' terminal policy
does depend on it, since it records a path and a Python: run
`chitragupta init` again on the side where you next run an agent. The
compose file mounts `papers/` read-only at `/workspace/papers`, so
`[bib].path` must stay inside the project, as it does by default.

## 🩺 When something looks wrong after a move

| What you see | Why | What to do |
| --- | --- | --- |
| Every document is re-parsed after a move | A machine sharing the ledger runs an older chitragupta | Install the same release everywhere, then `sync` |
| Entries reported as having no PDF, `pdf_outside_papers`, exit code 3 | The bib file's `file` fields hold absolute paths from the old machine | Export the bib file again with relative paths (see [step 3](#3-check-the-paths-the-copy-cannot-fix)) |
| `sync` is slow but parses nothing | The copy lost modification times | Nothing; the next `sync` is fast |
| `enrich` runs Docling on every PDF again | The copy lost the PDFs' modification times | Let it run, or copy again with `rsync -a` |
| `No chitragupta project here` (in a checkout, `No config file`) | The command ran outside the project | `cd` into the project, or set `CHITRAGUPTA_PROJECT` |
| The agent's tool calls are all refused, or `doctor` says the policy names another project's root | The policy still names the old directory or Python | Run `chitragupta init` again and answer `y` |
| After an upgrade, `sync` skips a citekey with a LaTeX escape or a decomposed accent, or two that differ only in letter case, and exits 3 | The key is now read exactly as written, and the project has to work on Windows and macOS too; a row stored under the old spelling is kept | Rename the key in your reference manager, re-export, run `sync`, then `chitragupta draft dossier apply-renames <draft>` ([CLI.md](CLI.md#-citekeys-have-to-work-as-filenames)) |
| The citation gate cannot confirm citekeys after a restore | `sync` has not built the ledger on this machine yet | Run `chitragupta corpus sync` |
