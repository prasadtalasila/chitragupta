# 💾 Back up a draft in the webapp

**Terminal twins:** [Reviewer copy: snapshot a draft, then diff
it](../REVIEWER-COPY.md) and
[Backing up, restoring and moving a project](../MIGRATION.md).

Status: **how-to.**

Keep earlier versions of a draft, see what changed between them, and
bundle drafts up. This page assumes a draft with a dossier ([Write a
draft](WRITING-A-DRAFT.md)). **Declare author**, **Mark revision** and
**Export** are under Advanced; the other steps of the **Backup** group are guided.

## 🎯 Why keep snapshots at all

A snapshot is the baseline a reviewer copy is drawn against, and a point
you can roll back to. Each holds the draft, its figures and its
dossier's top-level files.

The webapp also takes snapshots of its own, before something is
overwritten: when you hand a draft to the agent, before a rollback,
before a Save over a file someone else changed, before a confirmed write
to the draft or its dossier, and before a carry or its Undo. Agent runs
also leave **agent-run checkpoints**, at the start and end of each turn
and of each skill.

A snapshot lives inside the project; an export is a backup you keep
elsewhere. The terminal twin's table ([Snapshot, mark-revision and
export
compared](../DRAFT-ITERATION.md#-snapshot-mark-revision-and-export-compared))
says exactly what each one keeps.

## 📸 Take a snapshot

**Backup › Snapshot** asks for a **Label**: the milestone's name,
required, and not all digits. After a confirmation it runs `draft
dossier snapshot --label`, and the console shows the snapshot's number
and name.

![Backup › Snapshot: the Label box holding "before the review" and the
Snapshot button, and the console showing the draft dossier snapshot
command with the new snapshot, 001-before-the-review, and its
number](../images/web/snapshot-desktop.png)

**Backup › Mark revision** runs `draft dossier mark-revision`: a
revision boundary in `retrieval.md` and a numbered snapshot, skipped
when neither the draft nor its dossier changed.

## ⏪ Roll back to a version

**Backup › Roll back** asks for a **Version**, and suggests this draft's
snapshots. Its confirmation lists every file it would overwrite. After
you confirm, it takes a `before-rollback-*` snapshot of the present
state, writes the draft, its figures and its dossier files back as the
version holds them, and gates the draft. Nothing is deleted, and the
before-rollback snapshot is itself a version you can roll back to. A
snapshot with no dossier copy is refused.

## 🔍 Compare two versions

**Backup › Versions** runs `draft dossier versions` and lists every
snapshot, newest first: its number, when it was taken, who took it and
its label. *Taken by* reads `manual` or `mark-revision` for yours, and
names the webapp's own, such as `webapp-bind`, `webapp-edit` or
`before-rollback`. **Show agent-run checkpoints** adds those, greyed;
the number beside it says how many there are. Each row's **Diff** opens
Reviewer copy, and **Roll back…** opens Roll back, with that version
filled in.

![Versions: two snapshots, newest first, each with who took it, its
label, Diff, Roll back and Declare author, and two agent-run checkpoints hidden behind a
box](../images/web/versions-desktop.png)

**Declare author…** runs `draft dossier declare-author`: it says who
wrote text that nothing recorded
([CLI.md](../CLI.md#-declaring-an-author)). The button at the top covers
the whole draft; the one on a row, the text up to that version.
**Author** starts as `agents`; type over it to name a person. The
confirmation says how many units change author.

**Draft › Redline**, under Advanced, runs `draft diff` and writes the
change report: sections added, removed, moved or changed, citekeys added
and dropped, and figures changed, against the latest snapshot or the one
you name. Its *Against* field, and Reviewer copy's, suggests the
snapshots the Versions table shows.

## 🖍 Read the redline

**Backup › Reviewer copy** runs `draft diff --format pdf`. It writes the
change report and a redline PDF built from both versions, listed below
the button with **Open** and **Download**.

## 💾 Backing up drafts: export and restore

**Backup › Export** runs `draft dossier export`: one `.tar.gz` of
drafts, their dossiers and their review reports, with **Download** below
the button.

**Backup › Restore** runs `draft dossier restore --force` on an archive
you name. Its confirmation shows what the restore would write, and
nothing is written until you confirm.

## 🧳 Moving a project

Not in the webapp. A full backup, a move to another directory or
computer, and sharing a project with a container are the second terminal
twin's, from its "A full backup" section on. Once the project has moved,
start `chitragupta webapp` there and run **Corpus › Maintain › Sync**.
