# 🔀 Reviewer copy: snapshot a draft, then diff it

**Webapp twin:** [Back up a draft in the webapp](web/BACKUP.md).

Status: **reference.**

Keep earlier versions of a draft and see what changed between them, for
example before you send it to a supervisor and again when it comes back.
This page assumes a draft with a dossier
([WRITING-PROCESS.md](WRITING-PROCESS.md#-phase-2-write-a-first-draft)).
Every flag and exit code is in [CLI.md](CLI.md#-chitragupta-draft-diff).

## 🎯 Why keep snapshots at all

`content/` is outside git on purpose, so once you or a skill edits a
draft, the old wording is gone unless a snapshot holds it.

## 📸 Take a snapshot

```bash
chitragupta draft dossier snapshot content/drafts/dt-overview/survey.md --label "sent to supervisor"
```

This prints
`Snapshot 001-sent-to-supervisor of content/drafts/dt-overview/survey.md`
and writes the draft, both forms of each figure it uses
(`figures/<name>.tex` and `figures/<name>.txt`) and the dossier's
top-level files to
`content/dossiers/dt-overview/survey/versions/001-sent-to-supervisor/`.
`draft dossier rollback` can put all of it back
([Rolling back to any version](DRAFT-ITERATION.md#-rolling-back-to-any-version)).

- **Snapshots are numbered** `001`, `002`, and so on. None is taken when
  the latest is one you named yourself and holds the same draft, figures and
  dossier: the command says so and names that version. Your new label is then
  not kept, so use the one it has. After a version a skill, `mark-revision` or
  the webapp left, and while an agent's run is open on the draft, yours is
  always taken.
- **A version keeps no pictures**, such as a `.png` the draft shows, and
  nothing beside the draft but those `.tex` and `.txt` files. A changed
  picture is no new version, and a rollback does not bring the old one back.
- **The label is required.** It must hold a Latin letter, accented or not,
  or two groups of digits, such as `2026-12`. A number alone is refused (so
  `--against 3` always means version 3), and so is a label used before.
- **Others are taken for you**: an unlabelled one by every
  `dossier mark-revision` when the draft, its figures or its dossier
  changed, and others by the webapp, carries, rollbacks, `draft style fix` and
  finished skills
  ([which, and when](DRAFT-ITERATION.md#-snapshot-mark-revision-and-export-compared)).

List what you have, newest first:

```bash
chitragupta draft dossier versions content/drafts/dt-overview/survey.md
```

```text
002  2026-11-20 16:42  mark-revision  "shortened the background"
001  2026-11-14 10:05  manual         sent to supervisor
```

Snapshots live in the dossier, inside the project. To keep a copy outside
it, use `chitragupta draft dossier export`, with `--at` for one version
alone ([MIGRATION.md](MIGRATION.md)).

## 🔍 Compare two versions

```bash
chitragupta draft diff content/drafts/dt-overview/survey.md
chitragupta draft diff content/drafts/dt-overview/survey.md --against "sent to supervisor" --format pdf
```

`diff` compares the draft as it is now with a baseline:

| `--against` | Baseline |
| --- | --- |
| omitted | the latest snapshot |
| a number (`1`, `001`) | that snapshot |
| a label (`"sent to supervisor"`) | the snapshot with that label |
| a directory name (`002-sent-to-supervisor`) | that snapshot |
| a path to a file (`old/survey.md`) | that file; a file wins over a label with the same text |

Everything is written to `content/review/<topic>/`:

- `<stem>.diff.md` and `<stem>.diff.json`: the change report. It is
  also printed, as Markdown or, with `--json`, as JSON.
- `<stem>.diff.pdf`: the redline, with `--format pdf` only. It needs
  pandoc, latexdiff, LuaLaTeX and bibtexu; `chitragupta doctor` checks
  them. Without them the report is still written and the command exits 1.

When nothing changed, the report says `No changes.` and no PDF is made.

## 🖍 Read the redline

The redline is the draft rendered once, with deleted text struck through
in red and added text underlined in blue. Section moves and redrawn
figures are noted in the right margin.

The example below is a real redline. A short note was snapshotted, then
edited five ways: a figure deleted, a phrase replaced, a section
renamed, a sentence deleted, and a section deleted.

![A redline PDF page. Struck-through red text marks a deleted figure caption, the old phrase "at a fixed rate", the old heading "Staleness", a deleted sentence and the whole "Historical background" section. Underlined blue text marks the new phrase "every few seconds" and the new heading "When a twin goes stale". Numbered labels 1 to 5 in the margin name each change.](images/reviewer-copy/redline-example.png)

| # | Change | In the redline | In the report |
| --- | --- | --- | --- |
| 1 | Deleted figure | The caption is struck through. The drawing is not shown, and a sentence that pointed at it reads `Figure ??` | `Figures: figures/twin-loop: removed` |
| 2 | Replaced phrase | Old words struck, new words underlined, side by side | The section is listed as `changed` with a word count |
| 3 | Renamed section | Old heading struck, new heading underlined | Listed as one section `removed` and one `added`: the report does not detect a rename |
| 4 | Deleted sentence | The sentence is struck through in place | Part of that section's `changed` or `removed` entry |
| 5 | Deleted section | Heading and body struck through | `removed: Historical background` |

The report for the same edits:

```text
# Changes since 001 · sent to supervisor · 2026-11-28 — review copy

133 words changed in 2 of 5 sections, 2 removed ·
citekeys +0 −0 ·
figures 0 redrawn, 1 removed

## Revision log

No entries since the baseline.

## Sections

- changed: The twin loop (29 words)
- added: When a twin goes stale (31 words)
- removed: Staleness (39 words)
- removed: Historical background (34 words)

3 unchanged

## Citekeys

No citekeys added or dropped.

## Figures

- `figures/twin-loop`: removed

## Needs a log entry

- changed: The twin loop
- added: When a twin goes stale
```

Read the report alongside the redline for two things the PDF cannot
show:

- **Citations.** The report lists citekeys added and dropped. In the
  redline, a baseline citation that is no longer citable prints as
  `(citation withdrawn)`.
- **Unexplained changes.** `## Needs a log entry` names every changed
  section that no `revisions.md` entry since the baseline explains
  ([the entry format](DRAFT-ITERATION.md#-reviewing-a-revision)).

## 🚫 What a reviewer copy is not

The report and the redline are for reading: never gated, never submitted,
and never a source for another draft. The deliverable is the rendered
draft, not the redline.
