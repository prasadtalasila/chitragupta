# 💾 Back up a draft in the webapp

Status: **how-to.**

Keep earlier versions of a draft, see what changed since one, go back to
one, and keep copies outside the project. All of it is on one page,
**Backup › Versions**. This page assumes a draft with a dossier ([Write a
draft](WRITING-A-DRAFT.md)).

## 🗂 The Versions page

The page has two lists. **Versions in this project** holds the draft's
snapshots, newest first. **Backup files** holds the copies you can keep
somewhere else.

![Versions: two snapshots, newest first, each with who took it, its
label, Diff, Roll back and Back up, and below them the Backup files list
with one file, its Download and Restore](../images/web/versions-desktop.png)

| Button | What it does | Command |
| --- | --- | --- |
| **Take a snapshot…** | keeps the draft as it is now, under a label | `draft dossier snapshot` |
| **Diff**, on a version | shows what changed since it | `draft diff --against` |
| **Roll back…**, on a version | puts the draft back as it was then | `draft dossier rollback --force` |
| **Back up…**, on a version | writes that version alone to a file | `draft dossier export --at` |
| **Back up everything…** | writes the draft and all its versions to a file | `draft dossier export` |
| **Download**, on a file | saves the backup file from your browser | none |
| **Restore…**, on a file | puts back what the file holds | `draft dossier restore --force` |
| **Restore from a file…** | takes a backup file from your computer, then restores it | `draft dossier restore --force` |

One of these runs at a time. While it does, the others are off and a line
says to wait. The new row in a list is shaded until you leave the page. If
something fails, the page says why.

In a terminal, `draft dossier versions` and `draft dossier backups` print
the two lists.

## 🎯 Why keep snapshots at all

A snapshot is the version a comparison is drawn against, and a point you
can roll back to. Each holds the draft, its figures and its dossier's
top-level files. A figure here is its drawing (`.tex`) and its text twin
(`.txt`): a version keeps no pictures, such as a `.png`, and nothing else
that lies beside the draft. A changed picture is therefore no new version,
and a rollback does not bring the old one back.

The webapp also takes snapshots of its own, before something is
overwritten: when you hand a draft to the agent, before a rollback,
before a Save over a file someone else changed, before a confirmed write
to the draft or its dossier, and before a carry or its Undo. A skill
leaves one when it finishes. An agent turn leaves none.

A snapshot lives inside the project, so it is lost with the project. A
backup file is a copy you can keep elsewhere. A snapshot keeps the
draft, the figures it names and the dossier's top-level files. A backup
file also keeps the earlier versions, the record of who wrote what, and
the review reports.

## 📸 Take a snapshot

1. Press **Take a snapshot…**.
2. Type a **Label**, the milestone's name. It must hold a Latin letter,
   accented or not, or two groups of digits, such as `2026-12`. A number
   alone is refused, and so is a label used before.
3. Tick **Also start a new revision pass** if you are about to revise. The
   retrieval log then counts the searches of the next pass apart from the
   earlier ones.
4. Confirm.

When the latest version is one you named and nothing it keeps has changed,
there is nothing to take, unless an agent's run is open on the draft. The
dialog says so as it opens, names that
version, and keeps its button off. With the box ticked, the button reads
**Start a revision pass**, and starts one under your label without a new
version.

![Backup › Versions: the dialog that asks for a snapshot's label, holding
"before the review", with the tick box that also starts a new revision
pass](../images/web/snapshot-desktop.png)

*Taken by* reads `manual` or `mark-revision` for yours, and names the
webapp's own, such as `webapp-bind`, `webapp-edit` or `before-rollback`,
or the skill that finished, such as `skill-draft-reviser`.

## 🔍 Compare two versions

Press **Diff** on a version. A report opens above the list, headed
"Changes since 001" and the version's label. It lists the sections added,
removed, moved or changed, the citekeys added and dropped, and the figures
changed, from that version to the saved draft. Text you have typed and not
saved is not compared, and the report says so.

![Versions with the report "Changes since 001" open above the two lists:
16 words changed in 1 of 8 sections, then the revision log, the section
that changed, the citekeys and the figures, with Make the PDF and Close at
the top](../images/web/versions-diff-desktop.png)

**Close** puts the report away. A snapshot, a rollback, a restore or a
change the agent makes closes it too, since it would be out of date.

In the Book screen, **Changes since the last snapshot** in a chapter's ⋯
menu opens this page with the newest version's report.

## 🖍 Read the redline

**Make the PDF**, in the report, builds a redline from both versions.
When it is ready, **Open the PDF** and **Download** take its place. It
needs pandoc, LaTeX and latexdiff. Without them the page says so, and
you still have the report. Deleted text is struck through in red and
added text underlined in blue; moved sections and redrawn figures are
noted in the right margin.

To compare the draft with any other file, use `draft diff --against
<file>` in a terminal.

## ⏪ Roll back to a version

1. Press **Roll back…** on the version.
2. Read the list. It names every file that will be written, and each file
   made since, which stays.
3. Confirm. A `before-rollback` snapshot of the present state is taken
   first, so you can undo the rollback by rolling back to it. The
   citations are checked after, and the page says if one is missing.

A version marked "(no dossier)", which an old release took, has no **Roll
back…** and no **Back up…**.

## 💾 Backing up drafts: export and restore

### Make a backup file

- **Back up…**, on a version, writes that version alone. It asks nothing,
  since it only adds a file.
- **Back up everything…** writes the draft, its figures, its dossier with
  all its versions, and its review reports. Tick **Include the rendered
  PDFs (large)** to add those.

Each file goes to the project folder under a name with the date, such as
`drafts-dt-overview-survey-v001-2026-12-27.tar.gz`. A second one on the
same day gets `-2` in its name, so no backup replaces another. Press
**Download**, and keep the copy on another disk or computer.

The list shows the `drafts-*.tar.gz` files in the project folder that hold
this draft. *Holds* says what is inside: "the draft and all its versions",
"version 001 only", or "this draft and 3 others". A file that cannot be
read is listed with the reason, and has no buttons.

### Before you send a backup to someone

**A backup of one version is not safe to send just because the version
is.** It leaves out the other versions, the review reports, the token log
and everything written after that version. It does hold:

- the dossier's notes as they were then, with the exact words you kept
  from copyrighted papers;
- the record of who wrote what, up to that version. That record keeps
  words that were written and then deleted before the version was taken.

To share only the text, send the rendered file from **Draft › Render**.
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md#-sharing-a-draft-between-co-authors)
says what the record holds.

### Restore from a backup file

From a file in the list, press **Restore…**. From a file on your computer:

1. Press **Restore from a file…**.
2. Drop the file on the dialog, or press **Choose a file…**, then
   **Continue**.
3. The webapp checks the file and keeps it in the project folder. Nothing
   is restored yet.

A confirmation then says how many files are new, and names each file that
would be overwritten. Nothing is written until you confirm. The webapp
first takes a snapshot of each draft it overwrites that has a dossier.
Rolling back to it brings back the draft, the figures its text names and
the dossier's top-level files. Every other file that the restore would
change, such as a review report, another figure or an earlier version, is
saved first in a backup file of its own,
`drafts-before-restore-<date>.tar.gz`. So is a draft or a dossier with no
snapshot, since one needs both. The confirmation says what is saved there,
the result names the file, and **Restore…** on it brings each file back. If
it cannot be written, nothing is restored. Rendered files are not saved:
render again. Every word keeps the author the record gives it.

What was filed or rendered since the text that comes back is then marked
as older than the draft.

If you cancel at the confirmation, the file stays in the list. The webapp
takes a file of up to 200 MB. It refuses one that is damaged, unsafe or no
backup, one that does not hold this draft, naming the drafts it does hold,
and one that takes over 60 seconds to check. `draft dossier restore`, in a
terminal, takes larger ones.

A backup is refused as well when a file in it has a control character in its
name, and on Windows when the name is one Windows cannot have. **Back up…**
says so when it writes such a file. Unpack the backup elsewhere, rename that
file, then pack it again.

A restore is also refused, and changes nothing, while the agent works on a
draft it would overwrite, while a carry, Undo or rollback is unfinished on
one of its files, and when a file stands where the backup has a folder, or
the other way round. A snapshot or a rollback waits while the agent works
on the draft.

**When the draft itself is gone**, use **Restore from a file…** above the
Continue list on Home. It takes a backup that holds any drafts, and a new
project can start from one.

The file saved before a restore is in the draft's **Backup files** too.
*Holds* says *no drafts* when no draft is in it, then how many dossiers it
has files of, and how many other files.

## 🧳 Moving a project

Not in the webapp. Stop the webapp and copy the whole project directory,
including its hidden folders and the files' times, but without
`.venv-full`, which does not work after a move. Install chitragupta on
the new computer. In the copy, run `chitragupta init` and answer `y`
where it asks to add the hooks and the terminal policy. They hold the old
folder's path, and until then an agent started in a terminal has its tool
calls refused. Then start `chitragupta webapp` there, press **Sync** in
the status bar, and press **Start sync**. It parses nothing again. An
absolute path in `config.toml` or `bibliography.bib` has to be corrected
by hand.
