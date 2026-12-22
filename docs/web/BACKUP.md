# 💾 Back up a draft in the webapp

**Terminal twins:** [Reviewer copy: snapshot a draft, then diff
it](../REVIEWER-COPY.md) and
[Backing up, restoring and moving a project](../MIGRATION.md).

Status: **how-to.**

**Written for** an author who wants to keep earlier versions of a
draft, see what changed between them, or bundle drafts up, from the
browser. **Assumed:** a draft with a dossier
([Write a draft](WRITING-A-DRAFT.md)). **Not covered here:** moving a
project to another directory, computer or container, which the webapp
cannot do: follow the second terminal twin.

The **Backup** group's guided steps are Snapshot, Versions, Roll back,
Restore and Reviewer copy; Declare author, Mark revision and Export are
under Advanced.

## 🎯 Why keep snapshots at all

For the same reason as in a terminal: a snapshot is the baseline a
reviewer copy is drawn against. The webapp also takes snapshots of its
own, which **Versions** lists beside yours: one when you hand a draft to
the agent, one before a rollback, and one before a Save over a file
someone else changed. Each holds the draft, its figures and its
dossier's top-level files. Agent runs also leave **agent-run
checkpoints**, at each turn's start and end and at each skill's, and
Versions hides them until you ask.

Snapshots, Mark revision and Export are three different things: the
first two are points inside the project that Redline compares against,
and Export is a backup you keep elsewhere. The terminal twin's table
([Snapshot, mark-revision and export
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

**Backup › Mark revision**, under Advanced, runs `draft dossier
mark-revision`: a revision boundary in `retrieval.md` and a numbered
snapshot, skipped when neither the draft nor its dossier changed.

## ⏪ Roll back to a version

**Backup › Roll back** asks for a **Version**, and lists this draft's
snapshots by directory name. Its confirmation runs `draft dossier
rollback` as a dry run and lists every file it would overwrite. After
you confirm, it runs it with `--force`: a `before-rollback-*` snapshot
of the present state is taken first, then the draft, its figures and
its dossier files are written back as the version holds them, and the
draft is gated. Nothing is deleted, and the before-rollback snapshot is
itself a version you can roll back to. A snapshot with no dossier copy
is refused.

## 🔍 Compare two versions

**Backup › Versions** lists every snapshot as a table, newest first:
its number, when it was taken (`14 Dec 2026 11:02`), who took it
(`mark-revision`, `manual`, `webapp-bind`, `webapp-edit`,
`before-rollback` or `agent-run`) and its label. **Show agent-run
checkpoints** lists those too, greyed; its count says how many are
hidden. Each row's **Diff** opens Reviewer copy, and **Roll back…** opens
Roll back, with that version filled in. It is `draft dossier versions`
in a terminal, and `--all` there is the box here.

**Declare author…** says who wrote text that nothing recorded. The one
at the top covers the whole draft; the one on a row fills in that
version and covers the text up to it. Both open a form with **Author**,
**Up to snapshot** and **Unrecorded**. Author starts as `agents`; type
over it to name a person. A confirmation says how many units change
author, and nothing is written before you confirm. It is `draft dossier
declare-author` in a terminal
([CLI.md](../CLI.md#-declaring-an-author)).

![Versions: newest first, agent-run checkpoints hidden behind a box](../images/web/versions-desktop.png)

**Draft › Redline**, under Advanced, runs `draft diff` and writes the
change report: sections added, removed, moved or changed, citekeys
added and dropped, and figures changed, against the latest snapshot or
the one you name. Its *Against* field, and Reviewer copy's, suggests
this draft's snapshots newest first, each with its line from the
Versions table, and follows that table's agent-run box.

## 🖍 Read the redline

**Backup › Reviewer copy** runs `draft diff --format pdf`. It writes
the change report and a redline PDF built from both versions, listed
below the button with **Open** and **Download**. The first terminal
twin's last section says what a reviewer copy is not.

## 💾 Backing up drafts: export and restore

**Backup › Export**, under Advanced, runs `draft dossier export`: one
`.tar.gz` of drafts, their dossiers and their review reports, with
**Download** below the button.

**Backup › Restore** runs `draft dossier restore --force` on an archive
you name. Its confirmation shows what the restore would write, as the
command's dry run does, and nothing is written until you confirm.

## 🧳 Moving a project

Not in the webapp. A full backup, a move to another directory or
computer, and sharing a project with a container are the second terminal
twin's, from its "A full backup" section on. Once the project has
moved, start `chitragupta webapp` there and run **Corpus › Maintain ›
Sync**, as its last step says.
