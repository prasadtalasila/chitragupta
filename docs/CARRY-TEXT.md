# 📦 Carrying a section to another draft

Status: **reference.**

**Written for** an author who wants a section, or a few paragraphs,
figures and equations, from one draft in another, without redoing the
ten minutes of hand work and the places it goes wrong. **Assumed:** two
Markdown drafts under `content/drafts/`, each with a dossier
([DOSSIER.md](DOSSIER.md)), and what a hand edit leaves behind
([USER-EDITS.md](USER-EDITS.md)). **Not covered here:** merging two
sections into one, rewriting carried prose to fit its new neighbours,
and a book chapter written as `.tex`, which a carry cannot read.

`draft carry` and its dialog in the webapp copy or move a whole section
(with its subsections) or a run of whole blocks from one draft into
another. Everything the text depends on travels with it: each
citekey's evidence, the figure and image files, the equations' `math.md`
rows, the glossary terms and the outline entry. Nothing is written until
you have seen what will happen, the result is gated before the first
write, each draft written is snapshotted first, and the webapp can undo
it.

## 🧭 Table of contents

- [What a selection is](#-what-a-selection-is)
- [What travels with the text](#-what-travels-with-the-text)
- [Every dossier file, one by one](#-every-dossier-file-one-by-one)
- [A paper the target rejected](#-a-paper-the-target-rejected)
- [What a move also does to the source](#-what-a-move-also-does-to-the-source)
- [The choices, and their defaults](#-the-choices-and-their-defaults)
- [Warnings and Left for you](#-warnings-and-left-for-you)
- [The backup, and Undo](#-the-backup-and-undo)
- [In the webapp](#-in-the-webapp)
- [In the terminal](#-in-the-terminal)
- [When a carry is refused](#-when-a-carry-is-refused)

## ✂ What a selection is

- **A section** is its heading and everything down to the next heading
  of the same or a higher level, so its subsections come with it. A
  heading inside a code fence is not a heading. Headings are copied as
  written: a hand-numbered `## 2.` keeps its number in the target.
- **Blocks** are blank-line-separated runs of text. A line range is
  widened outwards to whole blocks, so a carry never cuts a paragraph
  in half. A figure marker and its caption are one block, as are an
  equation marker and its displayed form, and a table and its caption.
  There is no sentence-level carry.

The carried text goes after a section of the target, before one of its
headings, or at its end (the default).

## 🧳 What travels with the text

| Thing | What happens |
| --- | --- |
| Text | Copied verbatim |
| A figure whose marker is in the selection | Drafts in one topic folder share `figures/`, so nothing is copied: the marker and caption travel and already name the same files. From another folder, the `.tex` and `.txt` pair is copied beside the target; a file with identical bytes is reused, and a different file of the same name is a [choice](#-the-choices-and-their-defaults) |
| A figure the target already shows | A choice: by default the carried marker and caption are dropped and the carried reference uses the target's figure |
| A Markdown image in the selection | The figure-file rule: shared when the folder is the same, otherwise copied beside the target |
| A figure, table or equation the selected blocks cite from outside them | **Brought along**: the block is added after the first selected block that cites it. A block reached only through another brought block goes after that one, each block is brought once, and a cycle ends. More than 20 brought blocks refuses the carry |
| A label (`{#id}` or `\label{id}`) the carried text defines that the target, or any other chapter of the target's book, or the book's outline already defines | Renamed `-2`, `-3`, ... in the carried text, with every reference to it inside the carried text following (`[text](#id)`, `\ref`, `\cref`); the source keeps its own label, and a warning names each rename |
| A table or equation id the target already uses | Made unique in the carried text, with every reference to it rewritten to match; a warning names each rename |
| A citekey | `[@key]` is copied as is. Its `evidence.md` block is copied byte for byte when the target has none. When the target has one, the target's stays, and a different `claim:` is a warning. A key the ledger does not hold fails the gate and refuses the carry |
| A citekey the target rejected | Carried, and the paper is reopened in the target ([below](#-a-paper-the-target-rejected)). No choice is asked |
| Inline mathematics `$…$` and `$$…$$` | Carried as text; it needs no `math.md` |
| Mapped mathematics (a backtick span or a `<!-- math -->` fence that `math.md` maps) | The source's mapping row is appended to the target's `math.md`, created if the target has none, with the `## Symbols` rows and the "Not mathematics" spans the carried text uses. A span the target maps differently is a choice |
| A glossary term | Each source term the carried text uses (its name or its bracketed abbreviation, as a whole word, case-insensitively), or that a carried `## Symbols` row links, is appended to the target's glossary byte for byte. A term the target has stays as the target wrote it; a different definition is a warning |
| The outline entry | Copied only when the source's `outline.md` has one for a carried heading and the target has an `outline.md`; one is never created. Its `queries:` read as not run in the target's status |
| A footnote `[^n]` or a reference-style link `[text][ref]` | Not carried with its definition, which sits in another block of the source; the checklist names each one |
| Dialect | Two different `language:` values are a warning, never a conversion |

## 🗂 Every dossier file, one by one

"Target" is the draft that receives. On a copy the source is not
written at all.

| File | In the target | In the source, on a move | Not carried, and why |
| --- | --- | --- | --- |
| `README.md` | nothing | nothing | A label that nothing parses |
| `scope.md` | the glossary terms the carried text uses | nothing; terms the source no longer uses go on the checklist | `genre`, `language` (compared), `corpus`, the draft digest (so `dossier status` reads "changed since last stamp", which is true), and the argument and reader fields, which describe the whole draft |
| `evidence.md` | one block per carried citekey the target has no block for, byte for byte | the blocks of citekeys the source no longer cites anywhere are pruned | a block the target already has |
| `rejected.md` | each carried paper's citekey is taken out of the rows naming it | untouched | every other row, and the source's rows, which judge papers for another draft |
| `sections.md` | regenerated | regenerated | a hand edit to it is overwritten, with a warning |
| `steering.md` | nothing | nothing | what you asked for the other document |
| `revisions.md` | one entry: what came, from where, its citekeys, figures and terms, and any paper reopened with its earlier reason | one entry, on a move | history is only appended to |
| `provenance.json` | nothing | nothing | out of date after a carry; the checklist says to regenerate it |
| `retrieval.md` | nothing | nothing | searches run for another draft. The `revisions.md` entry says so: re-grounding the carried text works from its evidence blocks only |
| `math.md` | the mapping, `## Symbols` and "Not mathematics" rows the carried text uses, appended; the file is created if missing | rows whose span the source no longer uses are removed | rows for spans the carried text does not use |
| `outline.md` | the carried section's entry, if both conditions above hold | the entry is removed | an outline the target does not have |
| `paper.md` | nothing | nothing | inputs for the whole research paper |
| `style.md` | nothing | nothing | the target's learnt style governs; style findings on the carried text show in `draft style` |
| `authorship/` | one entry: the carried words, equations, code blocks and figures keep the authors they had in the source | one entry: the words went to the target, and nobody cut them. A copy writes nothing | taken from the source's own record, or worked out from its snapshots when it has none ([AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md)) |
| `figure-conventions.md` | nothing | nothing | blocks `figure-drawer` wrote for the target's own sections |
| `style-dismissed.md` | nothing | nothing | a dismissal names a finding in that draft's own sentence, so a finding dismissed in the source shows again in the target |
| `feedback.json` | nothing | nothing | an agent's comments on the way to `review feedback`, which deletes it |
| `versions/` | a `carry-before-…` snapshot | the same, on a move | |
| `carries/<id>.json` | the carry record: the snapshot, each file written or created with its digest after the carry, the `rejected.md` rows taken out, and the choices taken | nothing | |

Beyond the dossiers a carry writes the drafts themselves and the figure
and image files named above, and nothing else. Project files such as
`acronyms.toml` are not touched.

The carry record is written only by `draft carry --apply` and its
webapp route. The agent's file tools may not write it, so a record
always describes a carry that happened. It holds no text from either
draft.

## ♻ A paper the target rejected

When the carried text cites a paper the target's `rejected.md` turned
down, the carry reopens it, the move [DOSSIER.md](DOSSIER.md) already
allows by hand:

1. The `[@key]` text is carried unchanged.
2. The source's `evidence.md` block for the key is copied into the
   target's.
3. The key is taken out of each row of the target's `rejected.md` that
   names it, written `` `key` `` or `@key`. A row naming several papers
   loses only that key, and is dropped only when no other key is left in
   it: neither a backticked one, whatever its spelling, nor an `@key`.
   Every other byte stays. If the row would not keep every
   other key it names, for example because it names the carried key
   twice, the carry is refused. The original rows are kept in the carry
   record.
4. The target's `revisions.md` entry names the key, the earlier reason
   for the rejection, and any other key still named in an edited row.

The review step shows the row and its reason before anything is
written. If the source keeps no evidence block for the key, there is
nothing to reopen the paper with, and the carry is refused. If the
target has both a block and a rejected row for it, the target's block
stays and only the row goes. The source's `rejected.md` is never
touched.

## ➖ What a move also does to the source

1. Removes the carried lines. A block brought along from outside the
   selection is copied and stays in the source. So does a figure the
   carry leaves out, because the target already shows it
   (`--on-duplicate-figure drop`) or a clash was answered `omit`; a
   dropped figure adds a **Left for you** line.
2. Regenerates `sections.md` and removes the carried `outline.md` entry.
3. Prunes the `evidence.md` blocks of exactly the citekeys the source no
   longer cites, and removes the `math.md` rows whose span is gone.
4. Appends its own `revisions.md` entry.
5. **Never deletes a figure or image file.** Another draft in the same
   folder may use it, so a pair the source no longer uses goes on the
   checklist.

A selected block that text staying in the source still cites stays in
the source by default (`--on-left-ref`, below).

## 🔀 The choices, and their defaults

Every choice has a default that neither overwrites nor deletes, so no
choice stops a run. The dry run lists each choice it met, the answer it
took and the flag that changes it; the webapp shows the same choices as
a step of its dialog, only when one arises, with the default selected.

| Flag | When it arises | Default | The others |
| --- | --- | --- | --- |
| `--on-clash` | a figure or image file the target already holds with different bytes | `rename`: copy it under the first free `<name>-N`, and update the marker and its references | `reuse` the target's file (its caption may describe a different picture); `omit` it, so its reference prints unresolved |
| `--on-ref` | a figure, table or equation the selection cites from outside it | `bring` it along | `leave` it behind, so its reference prints unresolved and `draft style` reports it, or, when the target declares the same id, prints the target's block, which a warning names; `cut` the references to it |
| `--on-left-ref` | on a move, a selected block that text staying in the source still cites | `keep` it in the source | `cut` the references to it in the source; `refuse` the move |
| `--on-duplicate-figure` | the target already shows a selected figure | `drop` the carried marker and caption, so the reference uses the target's figure | `keep` both |
| `--on-math-conflict` | the target's `math.md` maps a carried span to different LaTeX, or lists it as code | `target`: keep the target's row, so the carried text is set the way the target sets that span | `skip` the block that uses it |

In the webapp the review step lists each brought block with a tick, on
by default. Unticking one leaves it behind, as `leave` does, because a
reference marker stands for the words "Figure N" and cutting it would
leave a broken sentence. The glossary terms are listed but cannot be
unticked one by one. In the terminal, `--ref "table strategies=leave"`
gives one block its own answer, named as the report's choices name it;
it is repeatable, and the command the webapp's console prints carries
one `--ref` per tick. A `--ref` naming a block the selection does not
cite from outside it, or answering one block two ways, is refused
rather than ignored.

## ⚠ Warnings and Left for you

A warning never stops a carry. Among them:

- the target keeps its own evidence block, or glossary definition, and
  the source's differs;
- the two drafts declare different languages;
- the selection began or ended inside a block, so whole blocks are
  carried;
- the target writes inline mathematics and the carried text mapped
  mathematics, or the reverse, or a new `math.md` row turns spans the
  target already has into `[math]` gaps;
- an acronym the carried text uses that the target, with the carry in
  place, never expands, or expands only after that use. It checks an
  acronym either draft expands or defines in its glossary, and not one
  that neither draft defines, which `draft style` reports.

**Left for you** is the checklist of what a carry deliberately does not
do: a footnote carried without its definition, a figure pair the source
no longer uses, a brought block the source no longer cites, glossary
terms the source no longer uses, a stale `provenance.json`, an acronym
to expand, a reference left unresolved. Work it by hand or ask
`draft-reviser`.

## 📚 Carrying into and out of a book chapter

A chapter of a book is a draft like any other, with a dossier, and can
be either end of a carry. The carry shows what it does to the book
before anything is written, and never blocks on it. For each book it
touches, the report's **Book** part (a panel in the webapp's review
step) holds:

- **The chapter's state**: an accepted chapter becomes
  `stale: draft changed since accepted`; any other state stays.
- **New `registry check` findings** the carried text adds, computed
  against the plan's files and set against what the book already had,
  so a finding the chapter had before is not listed. A move gets the
  same check on the source.
- **New `spec align` findings** for the touched chapters: a carried
  section the outline does not declare, or, on a move, a declared
  section now missing.
- **Add it to the spec** (`--add-to-spec`, a tick-box in the webapp),
  offered when the chapter's outline describes it at section level and
  the carry brings a section the outline lacks: it appends a `####`
  section for each, after the chapter's last one. The outline's
  approval of that chapter then no longer holds. The carry never signs;
  re-approving is `spec sign`. Undo puts the outline's earlier text back
  while the outline still has the digest the carry left.
- **Left for you**: accept the chapter again, build the registries again
  (when they were written), assemble the book again, and approve the
  outline again when it was edited. In the webapp each is a button to
  that stage of the Book screen.

A file in a book's folder that the outline does not name as a unit is
carried like a plain draft, with no Book part.

## 💾 The backup, and Undo

**Before the first write**, a carry takes a `carry-before-…` snapshot
of the target, and on a move of the source too. It is not optional.
Each holds the draft, both forms of every figure it names, and the
dossier's top-level files, in the dossier's `versions/`
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-backup-and-restore) compares
it with the other kinds of backup). A snapshot is a local undo point;
before a move between drafts you care about, `dossier export` is the
backup that survives losing the project.

A carry writes the target's dossier files before the target, and a
move's source before the source's dossier, so a draft never cites an
evidence block that is not there yet or no longer.

A carry is all or nothing, even across a crash or a kill. It writes
every new file first as a hidden `.<name>.<id>.jtmp` beside the file it
replaces, with a journal of what it is about to do in
`content/.journal/`, and then commits with one rename of that journal.
Before the commit, nothing in the drafts has changed: if a write, the
record or a `revisions.md` entry fails, or the carry is interrupted, it
deletes its temps and each folder it made that is left empty, and
reports why (`not_written` for a disk or permission failure, a conflict
for a file changed since the plan). There is no record, no entry and
nothing to undo, so carrying again is safe. The snapshots stay. A file
the carry would create that someone else created after the plan is
refused, not overwritten.

After the commit, the carry stands: it has its id and its record, and
it is never rolled back. A Ctrl+C from the commit on is ignored: the
carry finishes and its result is printed. Each temp is then renamed
over its file. If
one cannot be placed, the carry still reports its id and snapshots,
names each file still to be placed and why, and exits 3; the webapp's
banner says the same. The next carry or Undo on these drafts, or the
next webapp start, places them, and until then the dry run, the
**Carries** step and `dossier status` name it ("Unfinished carry or
Undo <id>", since an Undo leaves the same journal) without writing
anything. The carry wins over an edit made to a file it has not
yet placed: that edit is overwritten, and the file is named, in the
result's `overwritten` list, in a `[warning]` line the command prints
and on the webapp's banner ("These files were changed after the carry
began and were overwritten by it: …"; an Undo's says the same of the
Undo) or, when the webapp's start finishes the carry, in its log. An
edit made after a file was placed is left alone,
and so is a file re-created after the carry deleted it: each delete is
recorded in the journal as done. When recovery finishes the carry, it
names each such file as changed after it was placed. While a carry or
Undo is unfinished, `dossier rollback --force` and `dossier restore
--force` refuse to write any file it names, so a rollback cannot be
half undone by recovery placing the rest. The refusal says whether that
carry is still writing (try again in a moment), stopped with files left
to place, or stopped before its commit and left only temporary files.

When it is a carry or Undo that finishes an earlier one, what recovery
found is part of its own result: a `[warning]` line and the `notes` list
from the command, and a line on the webapp's banner. If the carry or Undo
is then refused, the refusal says it. A file put back to the text it had
before the carry counts as changed after it was placed.

On Windows, a file held open by another program, such as an editor or a
sync client, can make a carry refuse with `not_written` and nothing
written, or leave that file to be placed later. Two carries or Undos
started at the same moment can get a 409 that nothing caused but the
timing; it is safe to try again. Windows cannot sync a folder to disk,
so there the commit survives a crash of the program but not
necessarily a power cut. The journal's lock is the operating system's
file lock, which is unreliable on NFS and some WSL mounts: keep
`content/` on a local disk.

Every path is checked before the journal is written and again before
each rename or delete: it must lie in the draft's folder or its dossier,
with no symlink on the way from `content/drafts/` or `content/dossiers/`.
A symlinked topic folder is refused; `content/drafts` and
`content/dossiers` themselves may be symlinks. A draft named through a
symlink to the project folder is carried as if named from the project
folder itself. `dossier export` and the
snapshots leave the journal and its temps out.

**Undo** is in the webapp only, on the result banner and on the
target's **Carries** step. No command rolls a carry back: the command
prints the carry's id and says to use Undo. Undo reads the carry record,
not the whole snapshot:

- It checks only the files the carry wrote or created. If any of them
  changed since, it refuses, names that file and touches nothing. A
  later edit to anything else is neither a reason to refuse nor
  something Undo reverts.
- Otherwise it copies each changed file back from the `carry-before-…`
  snapshot, in the reverse of the carry's order (a move's source side
  first), and then deletes each file the carry created (a copied figure
  or image, a new `math.md`, the record itself).
- It trusts the record no further than a carry could have written it:
  a record missing a field, or naming a file a carry never writes (in
  a dossier, only `evidence.md`, `rejected.md`, `scope.md`, `math.md`,
  `outline.md` and `sections.md`; `revisions.md` is only appended to),
  is refused whole. The Carries step lists such a record as one Undo
  cannot read, with the reason.
- When a figure or image file it deletes is named by another draft in
  the same folder, it still deletes it, and warns, naming both.
- It writes the source only for a move.
- It snapshots each draft it writes first, as `undo-carry-before-…`,
  so an Undo can itself be undone by hand.
- `revisions.md` keeps the carry's entry and gains one for the Undo.
- Undo is all or nothing the way a carry is. It first finishes an
  unfinished carry or Undo on these files. A failure before its commit
  changes nothing, so the carried state is whole and can still be
  undone. After the commit the Undo stands, and a file not yet placed
  is named on the banner; the next carry or Undo on these drafts, or the
  next webapp start, places it.

Undo survives a server restart: the Carries step lists the records and
whether each can still be undone.

## 🌐 In the webapp

In the target picker, a book's chapters are grouped under the book and
marked with their state (accepted, drafted, stale); the drafts that
cannot be a target fold into one closed group with their reasons. The
review step adds a **Book** panel per book
([above](#-carrying-into-and-out-of-a-book-chapter)), and the done step
repeats **Left for you** with a button to the Chapters, Assemble or
Outline stage of the Book screen.

A carry starts from the draft you are carrying **from**, in one of three
ways:

1. **The ⋯ button beside a heading** in Read: hover, tap or focus a
   heading and choose **Copy section to another draft…** or **Move
   section to another draft…**. On a narrow screen the button is always
   shown.
2. **A selection.** Select text in Read or Edit and a bar offers **Copy
   to…** and **Move to…**. Your selection is never changed; it is
   widened to the whole blocks it touches only when you press the
   button.
3. **Carry…** on the toolbar: the selection if there is one, otherwise
   the section holding the cursor in Edit, or the focused block in Read.

A section whose heading the draft writes more than once is carried by
its lines, since its title names no one section. All three are
disabled with "Save first" while the editor has unsaved changes,
because a carry reads the drafts from disk; so is Undo, on the banner
and on the Carries step. Move is disabled
while the agent is bound to the draft, since a move writes it; Copy,
which only reads the source, stays enabled. A target the agent is
writing in a running turn is offered disabled, with that reason.

The dialog has three steps:

1. **Choose where.** Copy or Move; the Markdown drafts with a dossier,
   each with its genre and dialect, and every other draft disabled with
   its reason; then a gap between the target's headings, except before
   a heading the target repeats, which names no one place. When the target
   has an `outline.md`, its sections not yet written are offered too.
2. **Choices**, only when one arises.
3. **Review what travels.** The text as it will read, each figure's
   `.txt` twin, the brought blocks with their ticks, the citekeys with
   any paper reopened and its reason, each dossier write, the glossary
   terms, the gate's result, and that the drafts are snapshotted first.
   Nothing is written until you confirm here. If a file changed since
   the review was built, or the carry would now do anything other than
   what the review shows, it is refused and offers **Look at it
   again**. While a choice or a tick is being planned again, the
   choices wait; if that plan is refused, the answer goes back to the
   one the review shows, and the carry applied is always the one shown.

The target then opens on the carried text, marked with a **carried**
chip until its next save, under a banner with **Undo**, **View
changes** (the Carries step) and the **Left for you** checklist. The
console prints the equivalent command. **Draft › Carries**, under
Advanced, lists every carry into the draft, newest first, with the
files each wrote and whether each is still as the carry left it, the
rows taken out of `rejected.md`, the choices taken and the snapshots.

## ⌨ In the terminal

```bash
chitragupta draft carry content/drafts/dt-overview/survey.md \
    content/drafts/dt-overview/staleness-chapter.md \
    --section "2. Keeping the twin true" --after "3.2 Definitions"
```

On the sample project, with its ledger synced, this prints:

```text
Carry (copy, dry run): content/drafts/dt-overview/survey.md -> content/drafts/dt-overview/staleness-chapter.md
Selection: section '2. Keeping the twin true', lines 20-43
Goes: after '3.2 Definitions' (line 32)
Citekeys:
  sample_dt_sync_2023 (target's evidence)
  sample_dt_factory_2022 (target's evidence)
Writes:
  write content/dossiers/dt-overview/staleness-chapter/sections.md
  write content/drafts/dt-overview/staleness-chapter.md
  append content/dossiers/dt-overview/staleness-chapter/revisions.md
Warnings:
  The target keeps its own evidence for sample_dt_sync_2023; its claim differs.
  The target keeps its own evidence for sample_dt_factory_2022; its claim differs.
  The target keeps its own glossary definition of Staleness; the source's differs.
Gate: passes (9 citations checked)
Dry run: nothing written. Each draft written is snapshotted first; add --apply to carry.
```

Both papers already have evidence blocks in the target, so no
`evidence.md` write is listed. Add `--apply` to carry it, and `--move`
to take it out of the source as well. `--apply` prints the same report,
then the carry's id, its record and its snapshot. `--json` prints the
payload, the webapp's own. Every flag, default and exit code is in
[CLI.md](CLI.md#-chitragupta-draft-carry).

Only a person applies a carry. An agent may run the dry run, with or
without `--move`, alone, piped or chained, and the approval model asks a
person every time for `--apply`, piped or not, since a carry writes two drafts
and an agent's grant names one ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)).

## 🚫 When a carry is refused

A refusal writes nothing.

| Refused when | Exit | In the webapp |
| --- | --- | --- |
| The source or the target does not exist | 1 | 404 |
| A draft is not Markdown, is not under `content/drafts/`, belongs to a book whose outline does not parse, or has no dossier (it names `dossier init`); or source and target are one draft | 1 | 422; the dialog shows the draft disabled with its reason |
| The heading is not in the source, or is there more than once (select by line with `--blocks` instead), or the lines hold only blank lines | 1 | 422 |
| The composed target, or a move's source, would fail the gate | 1 | 422 |
| The target rejected a carried paper and the source keeps no evidence block for it | 1 | 422 |
| Taking a reopened paper's key out of a `rejected.md` row would not keep that row's other keys | 1 | 422 |
| More than 20 blocks would be brought along | 1 | 422 |
| A figure or image path is absolute, uses `..`, a backslash or a drive letter, or a file to read or write is a symlink or lies outside the draft's folder | 1 | 422 |
| `--on-left-ref refuse` and staying text cites a moved block; every carried block clashes with the target's `math.md`; the target already shows every selected figure | 1 | 422 |
| A file the carry read changed between the plan and the write | 1 | 409, with **Look at it again** |
| A topic folder on the way to a file it writes is a symlink | 1 | 422 |
| Another carry or Undo is still writing one of these files, or left one unfinished that could not be finished | 1 | 409 |
| Writing failed before the commit (disk full, permission denied): `not_written` | 1 | 500 |
| The agent bound to a draft the carry would write has a turn running | -- | 409 |
| Flags that do not combine, `--blocks` that is not a range inside the draft, or a `--ref` for a block the selection does not cite from outside it, with another answer than `bring`, `cut` or `leave`, or answered two ways | 2 | 400 |
