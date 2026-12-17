# A redo journal for carry and Undo (#1498)

Status: **built** on branch 1498-carry-journal; PR to follow. Written 2026-12-16.

**Written for** whoever builds #1498. **Assumed:** `draft carry` and its
webapp Undo as shipped in v9.22.0 (PR #1497), and
[docs/CARRY-TEXT.md](../docs/CARRY-TEXT.md). **Not covered here:**
moving any other multi-file writer (rollback, restore, apply-renames)
onto the journal; that is possible later and out of this issue.

## Why

A carry writes up to about ten files across four folders (the target's
draft and dossier, a move's source and its dossier, figure files). Today
each file is swapped in by `write_atomically` before the next is
written. A failure part way leaves a mix of old and new files, which
`put_back.py` then tries to undo by writing again; if that also fails
(the double fault), the webapp shows a bare 500 and the CLI a
traceback, and the person recovers by hand from the `carry-before-…`
snapshots. A crash or kill part way is not handled at all.

The owner asked for clean success or failure, taking the technique from
databases and journaling file systems. A file system has no atomic
multi-file write, but it has an atomic rename; a redo journal turns one
rename into the commit point of the whole carry.

## Goals

- A carry, and its Undo, either happens in full or not at all, as seen
  by anyone reading the drafts once it is over, **including after a
  crash or kill** at any instant.
- A failure before the commit point is a refusal that honestly says
  nothing was written, and why.
- A failure after the commit point is finished automatically by the next
  run, never rolled back and never left for the person to repair from
  snapshots.
- `put_back.py` and `PutBackFailed` are deleted.

## Non-goals

- Isolation from editors: a plain file system has no compare-and-swap.
  After the commit, the carry wins: an edit made to a destination file
  the carry has not yet placed is overwritten when the carry is
  finished, whether that is milliseconds later or, after a crash, at the
  next start-up (**the owner's decision, 2026-12-16**). The fingerprint
  checks before staging and at the commit stay; the overwrite is
  documented and named in the message that finishes the carry.
- A general transaction service for the rest of the pipeline (see Not
  covered here), though the module is written so one could use it.
- Changing what a carry writes, its record, its snapshots or Undo's
  rules.

## Anti-goals

- Anything that leaves a draft citing an evidence block that is not
  there, even briefly after a crash: the rename order keeps today's
  order (target dossier before target draft; a move's source draft
  before its dossier).
- A recovery that guesses. Recovery acts only on what the journal
  records and on file hashes; anything that does not match is left
  alone and reported.
- Changing the layout of `content/` that readers see (rules out shadow
  paging).

## Approaches considered

| | Technique | Trade-off | Verdict |
| --- | --- | --- | --- |
| A | **Redo journal** with a commit marker (database WAL / redo log, ext4 and NTFS metadata journals) | Nothing live changes before one rename commits; after it, work is only ever rolled forward, so recovery never has to undo anything and the double fault disappears. About 2 days | **Chosen by the owner, 2026-12-16** |
| B | Undo journal (SQLite's default rollback journal): save originals, write in place, restore after a crash | Today's design made persistent; recovery still has to write, so the double fault stays, only rarer | Rejected |
| C | Shadow paging (LMDB, ZFS, git refs): build a new tree, swap one pointer | Fully atomic, but every reader of `content/drafts` would follow a pointer, and it clashes with the symlink refusal | Rejected |

## The design

### The journal

New module `chitragupta/core/_journal.py`, with no import from
`core/draft/` (carry and Undo call it; it knows only paths and bytes).

A transaction has an id (the carry id for a carry; a fresh one for
Undo) and three lists, in the order they are to be done:

- `writes`: destination path, the staged temp's name, the SHA-256 of
  the new bytes, and the SHA-256 of the bytes it replaces (or
  "absent");
- `deletes`: path and the SHA-256 it must still have;
- `made`: folders created for the writes, deepest last.

Journals live in one folder, `content/.journal/` (beside the existing
`content/.gate-seen/`), so recovery finds every one with a single
listing and never walks the dossiers. Files there:

| File | Meaning |
| --- | --- |
| `.lock` | The project-wide journal lock: held only from step 1's conflict check until step 3's intent is on disk, and by recovery while it lists journals, so two processes cannot both pass the check before either has written its intent. Not `runlock.pipeline_lock`, which would refuse a carry while `sync` runs |
| `<id>.lock` | Held open with an OS lock for the transaction's whole life. A separate file because Windows cannot rename a file someone holds open |
| `<id>.pending.json` | Written and fsynced before anything is staged: the intent, uncommitted |
| `<id>.committed.json` | The same bytes, after the commit rename |

Both locks are new code: `fcntl.flock` on POSIX, `msvcrt.locking` on
Windows (`core/tokens/_log.py` has only the Windows half, for appends).
A lock whose holder died is released by the OS, so "can I take it?"
tells a live transaction from an abandoned one.

Temps are staged **beside their destination**, never in
`content/.journal/`, so each final `os.replace` stays in one folder and
on one file system even when `content/drafts` is a symlink to another
disk. Name: `.<name>.<id>.jtmp` (hidden, and no reader's glob such as
`*.md` or `*.tex` matches it).

### One transaction, step by step

1. **Lock.** Take `.lock`, then create and lock `<id>.lock`. Finish
   any abandoned journal naming a path this one writes or deletes
   (Recovery, below). Refuse (409, `Conflict`) if a live transaction (one
   whose `<id>.lock` is held) names any such path.
2. **Check.** Today's checks, unchanged: the plan's fingerprints
   (`_stale`), every path confined with no symlink on the way, a file
   to be created still absent. Then the snapshots, as today.
3. **Intent.** Write `<id>.pending.json`, fsync it and its folder,
   release `.lock`.
4. **Stage.** Make the folders, write each temp, fsync each. The
   `revisions.md` appends become whole-file writes here (old bytes plus
   the entry), so every change is a staged file.
5. **Commit.** Re-check the fingerprints of every destination against
   the journal's "replaces" hashes (a last optimistic-concurrency
   check), then rename `<id>.pending.json` to `<id>.committed.json`
   and fsync the folder. **This rename is the commit point.**
6. **Apply.** For each write in order: `os.replace(temp, dest)`. Then
   each delete. Interrupts (SIGINT) are held off during this loop, as
   `cli/_run.py`'s `_break_interrupts` does for long writers, and one
   caught from the commit rename on is dropped once placement ends: the
   carry completed and its result is returned.
7. **Finish.** Delete the journal, release and delete the lock.

A failure or interrupt in steps 1 to 5 deletes the temps and folders it
made and the pending journal, and is raised as a `Refusal` whose message
says nothing was written and why (disk full, permission denied, a file
changed). The snapshots stay, as today.

A failure in step 6 retries the remaining steps once; if it still fails,
it returns the files still to place as `unplaced` (below) and leaves the
committed journal for recovery.

### Every step is idempotent

Recovery and the apply loop use the same function. For each write:

| Temp | Destination hash | Do |
| --- | --- | --- |
| present | anything | `os.replace`: the carry wins, even over an edit made since the commit (the owner's decision); a destination whose hash is neither the "replaces" nor the new hash is named in the result as overwritten |
| absent | equals the new hash | already done; skip |
| absent | anything else | it was placed, then edited by someone: a normal later edit, left alone |

For each delete: absent is done; otherwise it is deleted (the carry
wins here too; a hash other than the recorded one is named as
overwritten). A journal is deleted once every step is done; a step that
raises (permissions, a symlink now on the way) keeps the journal for the
next try.

### Recovery

`recover()` lists `content/.journal/`, and for each id whose lock it can
take (so its owner is gone):

- `*.committed.json`: roll forward (the table above), then delete it.
- `*.pending.json`: roll back: delete the temps it names (only names of
  the `.<name>.<id>.jtmp` form), remove the folders it made if empty,
  delete the journal.
- a lock with no journal: delete it.

It runs (**the owner's decision, 2026-12-16**: start-up as well as the
next carry):

- at webapp start-up (in `_executor.lifespan`), for every abandoned
  journal;
- in step 1 of every `draft carry --apply` and every Undo, for the
  abandoned journals naming a path that call writes or deletes.

It never runs on a read: the dry run, the Carries list and
`dossier status` only **report** an unfinished journal, naming the
drafts and saying the next carry or Undo on them, or the next webapp
start, finishes it.

Policy and census: start-up is not a policy row, so
`tests/core/test_write_census.py` gets a new `journal` category holding
every writer in the journal modules (`core/_journal.py`,
`_journal_steps.py`, `_journal_recovery.py`) and the file-lock module
(`core/_file_lock.py`), whether reached from recovery at start-up or
from inside a carry or Undo; the carry and Undo themselves stay reached
from their existing human rows (above tier 1).

If recovery cannot finish a committed journal, it returns an outcome
whose `unplaced` list names each file still to place and why, and keeps
the journal for the next try.

### Errors

| Situation | Class | CLI exit | HTTP |
| --- | --- | --- | --- |
| A check before the commit fails (a file changed, a symlink, a path outside the roots) | today's `Refusal` subclasses (`CarryRefused`, `Conflict`), message saying nothing was written | 1 | 422 / 409 |
| An `OSError` before the commit (disk full, permission denied) | `NotWritten` (`REASON` `not_written`), message saying nothing was written and why | 1 | 500 |
| Another transaction holds a path | `Conflict` | 1 | 409 |
| Committed but not every file placed, even after one retry | **not an error**: the carry's ordinary result, with a new `unplaced` list (each file still to place and why) | **3** | 200 |

The carry exists once committed: its record is one of the staged
writes, and it is undoable once recovery finishes. So the result keeps
its carry id and snapshots, as a success does, and adds `unplaced`.
The CLI prints the result, then one `[warning] …` line on stderr naming
those files and saying the next carry or Undo on these drafts, or the
next webapp start, finishes them, and exits 3 (new in the carry exit
table: "carried, but files are still to be placed"). The webapp's
result banner shows the same warning. Undo's result gets the same
field. `JournalUnfinished` is not a class.

### Symlinked roots (the issue's item 2)

Today `confined()` checks only the parts below each root `carry_roots`
gives (the draft's folder, its dossier folder), so a symlinked root is
written through. New rule: every folder on the way from
`content/drafts/` (or `content/dossiers/`) to a written or deleted path,
**excluding those two folders and including nested topic folders**
(`content/drafts/a/b/x.md` checks `a` and `a/b`), must not be a symlink.
Checked at plan time, at the intent step, and before each rename and
delete in apply and recovery; the last is built into the journal's
placement itself, as the guard every step passes before its rename or
delete. `content/drafts` and `content/dossiers`
themselves may be symlinks, as the webapp's `_paths.unlinked` allows a
project behind one. *(Claude's call, stated to the owner 2026-12-16.)*

### What changes where

| File | Change |
| --- | --- |
| `core/_journal.py` | New: the transaction, its steps, recovery |
| `core/draft/carry/apply.py` | `_write` and `append` replaced by one journal transaction; `put_back` import gone |
| `core/draft/carry/undo.py` | `_undone`/`_logged` build one transaction |
| `core/draft/carry/put_back.py` | Deleted; `inside` moves to `assets.py` beside `confined` |
| `core/draft/carry/assets.py` | `confined` refuses a symlinked topic root |
| `webapp/_executor.py` | Recovery at start-up |
| `webapp/_routes/carry.py`, `frontend/src/carry/` | Report an unfinished journal on the Carries step; show `unplaced` on the result banner (lazy-loaded if it costs initial-JS bytes) |
| `core/draft/dossier` status | Reports an unfinished journal |
| `core/draft/dossier/_archive.py`, `_versions.py`, `_rollback.py` | `dossier export`, every snapshot and a rollback leave `content/.journal/` and every `.jtmp` temp out |
| `tests/core/test_write_census.py` | A new `journal` category holding every writer in the journal and file-lock modules, replacing `put_back`'s rows |
| `docs/CARRY-TEXT.md`, `docs/CLI.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY.md` | The failure section rewritten; exit 3; the new module; the symlinked-root rule |

## Tests

- A failure injected at every step boundary (monkeypatched `os.replace`,
  `os.fsync`, write and rename), for carry and Undo: before the commit
  the drafts are byte-identical to before and no journal or temp is
  left; after it, recovery ends with the drafts byte-identical to a
  clean carry.
- A simulated crash (the transaction abandoned with its lock released)
  at each step, then `recover()`.
- Recovery idempotence: run twice; run on a half-applied journal.
- A destination edited after the commit, before its temp is placed, is
  overwritten and named; one edited after it was placed is left alone.
- Recovery at webapp start-up finishes an abandoned journal; a dry run,
  the Carries list and `dossier status` report it and write nothing.
- Two transactions naming one path: the second is refused.
- Symlinked topic folder refused at plan, intent and rename; symlinked
  `content/drafts` allowed.
- Windows: no folder fsync; lock file rather than journal locking.
- Line and branch coverage stays at 100%.

## Left to the builder

- The JSON field names of the journal.
- Whether a lock taken by a live process is told apart by `flock`
  alone or also by a pid in the lock file (for messages only).
- The exact wording of messages, within the rules above.
- Release: #1498 is one PR with one MINOR bump; a release needs the
  owner's say-so.
