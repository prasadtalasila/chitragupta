# 📦 Carrying a section to another draft

Status: **reference.**

`draft carry`, and its dialog in the webapp, copies or moves a section
(with its subsections) or a run of whole blocks from one Markdown draft
into another, with everything the text depends on. Nothing is written
until you have seen what will happen, the result is gated before the
first write, each draft written is snapshotted first, and the webapp can
undo it.

Both drafts live under `content/drafts/` and have a dossier
([DOSSIER.md](DOSSIER.md)). A carry does not merge two sections into one
or rewrite the prose to fit its new neighbours, and it cannot read a
`.tex` draft.

## ✂ What a selection is

- **A section** is its heading and everything down to the next heading
  of the same or a higher level. A heading inside a code fence is not a
  heading. Headings are copied as written: a hand-numbered `## 2.` keeps
  its number in the target.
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
| A figure whose marker is in the selection | Drafts in one topic folder share `figures/`, so nothing is copied. From another folder, the `.tex` and `.txt` pair is copied beside the target; a file with identical bytes is reused, and a different file of the same name is a [choice](#-the-choices-and-their-defaults) |
| A figure the target already shows | A choice: by default the carried marker and caption are dropped and the carried reference uses the target's figure |
| A Markdown image in the selection | The figure-file rule: shared when the folder is the same, otherwise copied beside the target |
| A figure, table or equation the selected blocks cite from outside them | **Brought along**: the block is added after the first selected block that cites it, and a block reached only through another brought block goes after that one. Each is brought once. More than 20 brought blocks refuses the carry |
| A label (`{#id}` or `\label{id}`) the carried text defines that the target, or any other chapter of the target's book, or the book's outline already defines | Renamed `-2`, `-3`, ... in the carried text, with every reference to it there (`[text](#id)`, `\ref`, `\eqref`, `\cref` and the other commands [the registries read](book/REGISTRIES.md)); the source keeps its own, and a warning names each rename. A label shown inside code, in either draft, is example text: it is neither counted nor renamed |
| A table or equation id the target already uses | Made unique the same way |
| A citekey | `[@key]` is copied as is. Its `evidence.md` block is copied byte for byte when the target has none. When the target has one, the target's stays, and a different `claim:` is a warning. A key the ledger does not hold fails the gate and refuses the carry |
| A citekey the target rejected | Carried, and the paper is reopened in the target ([below](#-a-paper-the-target-rejected)). No choice is asked |
| Inline mathematics `$…$` and `$$…$$` | Carried as text; it needs no `math.md` |
| Mapped mathematics (a backtick span or a `<!-- math -->` fence that `math.md` maps) | The source's mapping row is appended to the target's `math.md`, created if the target has none, with the `## Symbols` rows and the "Not mathematics" spans the carried text uses. A span the target maps differently is a choice |
| A glossary term | Each source term the carried text uses (its name or its bracketed abbreviation, as a whole word, in any case), or that a carried `## Symbols` row links, is appended to the target's glossary byte for byte. A term the target has stays as the target wrote it; a different definition is a warning |
| The outline entry | Copied only when the source's `outline.md` has one for a carried heading and the target has an `outline.md` with none for it; an `outline.md` is never created. Its `queries:` read as not run in the target's status. A move takes an entry out of the source only when it was copied |
| A footnote `[^n]` or a reference-style link `[text][ref]` | Not carried with its definition when that sits in another block of the source; the checklist names each one. One whose definition is in the carried text goes with it |
| Dialect | Two different `language:` values are a warning, never a conversion |

## 🗂 Every dossier file, one by one

"Target" is the draft that receives. On a copy the source is not
written at all.

| File | In the target | In the source, on a move | Not carried, and why |
| --- | --- | --- | --- |
| `README.md` | nothing | nothing | A label that nothing parses |
| `scope.md` | the glossary terms the carried text uses | nothing; terms the source no longer uses go on the checklist | everything else, which describes the whole draft. The draft digest is left, so `dossier status` reads "changed since last stamp", which is true |
| `evidence.md` | one block per carried citekey the target has none for | the blocks of citekeys the source no longer cites anywhere are pruned; one with two blocks is left, with a warning | a block the target already has |
| `rejected.md` | each carried paper's citekey is taken out of the rows naming it ([below](#-a-paper-the-target-rejected)) | untouched | every other row, and the source's rows, which judge papers for another draft |
| `sections.md` | regenerated; a hand edit to it is overwritten, with a warning | the same | |
| `steering.md` | nothing | nothing | what you asked for the other document |
| `revisions.md` | one entry: what came, from where, its citekeys, figures and terms, and any paper reopened with its earlier reason | one entry | |
| `provenance.json` | nothing | nothing | out of date after a carry; the checklist says to regenerate it |
| `retrieval.md` | nothing | nothing | searches run for another draft, so re-grounding the carried text works from its evidence blocks only |
| `math.md` | the rows the carried text uses, appended; the file is created if missing | rows whose span the source no longer uses are removed | rows for spans the carried text does not use |
| `outline.md` | the carried section's entry, under the conditions above | the entry is removed once the target has it | an outline the target does not have |
| `paper.md` | nothing | nothing | inputs for the whole research paper |
| `style.md` | nothing | nothing | the target's learnt style governs; style findings on the carried text show in `draft style` |
| `authorship/` | one entry: the carried words, equations, code blocks and figures keep the authors they had in the source, as its record or its snapshots give them ([AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md)) | one entry: the words went to the target, and nobody cut them | a copy writes nothing in the source |
| `figure-conventions.md` | nothing | nothing | blocks `figure-drawer` wrote for the target's own sections |
| `style-dismissed.md` | nothing | nothing | a dismissal names a finding in that draft's own sentence, so a finding dismissed in the source shows again in the target |
| `style-fixed.md` | nothing | nothing | a fix is a choice you made in that draft, and `draft preferences` counts it there |
| `feedback.json` | nothing | nothing | an agent's comments on the way to `review feedback`, which deletes it |
| `reader.json` | nothing | nothing | an agent's findings on the way to `review reader`, which deletes it |
| `versions/` | a `carry-before-…` snapshot | the same, on a move | |
| `carries/<id>.json` | the carry record: the snapshot, each file written or created with its digest after the carry, the `rejected.md` rows taken out, and the choices taken | nothing | |

Beyond the dossiers a carry writes the drafts, the figure and image files
named above, and with `--add-to-spec` the book's outline. It does not
touch project files such as `acronyms.toml`.

The carry record is written only by `draft carry --apply` and its webapp
route, and the agent's file tools may not write it, so a record always
describes a carry that happened. It holds no prose from either draft,
only the `rejected.md` rows it took out and, when the carry edited a
book's outline, the outline's earlier text.

## ♻ A paper the target rejected

When the carried text cites a paper the target's `rejected.md` turned
down, the carry reopens it:

1. The `[@key]` text is carried unchanged, and the source's
   `evidence.md` block for the key is copied into the target's. If the
   target already has one, its own stays.
2. The key is taken out of each `rejected.md` row that names it. A row
   naming several papers loses only that key, and is dropped only when no
   other key is left in it: no backticked token, no `@key`, and no bare
   key the ledger holds. Every other byte stays. If the row would not
   keep every other key it names, for example because it names the
   carried key twice, the carry is refused. The carry record keeps the
   original rows.
3. The target's `revisions.md` entry names the key, the earlier reason
   for the rejection, and any other key still named in an edited row.

The review step shows the row and its reason before anything is
written. If neither draft keeps an evidence block for the key, there is
nothing to reopen the paper with, and the carry is refused. The source's
`rejected.md` is never touched.

## ➖ What a move also does to the source

A move takes the carried lines out of the source and updates its dossier
as the table above says. Three things stay:

- **A block brought along from outside the selection**, which is copied.
  So is a selected block that text staying in the source still cites, by
  default (`--on-left-ref`, below).
- **A figure the carry leaves out**, because the target already shows it
  (`--on-duplicate-figure drop`) or a clash was answered `omit`; a
  dropped figure adds a **Left for you** line.
- **Every figure and image file.** Another draft in the same folder may
  use it, so a pair the source no longer uses goes on the checklist.

## 🔀 The choices, and their defaults

Every choice has a default that neither overwrites nor deletes, so no
choice stops a run. The dry run lists each choice it met, the answer it
took and the flag that changes it; the webapp asks the same ones, only
when one arises.

| Flag | When it arises | Default | The others |
| --- | --- | --- | --- |
| `--on-clash` | a figure or image file the target already holds with different bytes | `rename`: copy it under the first free `<name>-N`, and update the marker and its references | `reuse` the target's file (its caption may describe a different picture); `omit` it, so its reference prints unresolved |
| `--on-ref` | a figure, table or equation the selection cites from outside it | `bring` it along | `leave` it behind, so its reference prints unresolved and `draft style` reports it, or, when the target declares the same id, prints the target's block, which a warning names; `cut` the references to it |
| `--on-left-ref` | on a move, a selected block that text staying in the source still cites | `keep` it in the source | `cut` the references to it in the source; `refuse` the move |
| `--on-duplicate-figure` | the target already shows a selected figure | `drop` the carried marker and caption, so the reference uses the target's figure | `keep` both |
| `--on-math-conflict` | the target's `math.md` maps a carried span to different LaTeX, or lists it as code | `target`: keep the target's row, so the carried text is set the way the target sets that span | `skip` the block that uses it |

In the webapp the review step lists each brought block with a tick, on by
default; unticking one leaves it behind, as `leave` does. The glossary terms
cannot be unticked one by one. In the terminal, `--ref "table
strategies=leave"` gives one block its own answer, named as the report's
choices name it; it is repeatable. A `--ref` naming a block the selection does
not cite from outside it, or answering one block two ways, is refused.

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
do: a footnote carried without its definition, a link left in the source
to a label the move took, a figure pair the source no longer uses, a
brought block the source no longer cites, glossary terms the source no
longer uses, a stale `provenance.json`, an acronym
to expand, a reference left unresolved. Work it by hand or ask
`draft-reviser`.

## 📚 Carrying into and out of a book chapter

A chapter of a book can be either end of a carry. For each book it
touches, the report's **Book** part (a panel in
the webapp's review step) shows what the carry does to it, and never
blocks on it:

- **The chapter's state**: an accepted chapter becomes
  `stale: draft changed since accepted`; any other state stays.
- **New `registry check` findings** the carried text adds, set against
  what the book already had. A move gets the same check on the source.
- **New `spec align` findings** for the touched chapters: a carried
  section the outline does not declare, or, on a move, a declared
  section now missing.
- **Add it to the spec** (`--add-to-spec`, a tick-box in the webapp),
  offered when the chapter's outline describes it at section level and
  the carry brings a section the outline lacks: it appends a `####`
  section for each, after the chapter's last one. The outline's
  approval of that chapter then no longer holds, and the carry never
  signs; re-approving is `spec sign`. Undo puts the outline's earlier
  text back, and refuses if the outline has changed since the carry.
- **Left for you**: accept the chapter again, build the registries again
  (when they were written), assemble the book again, and approve the
  outline again when it was edited. In the webapp each is a button to
  that stage of the Book screen.

A file in a book's folder that the outline does not name as a unit is
carried like a plain draft, with no Book part.

## 💾 The backup, and Undo

**Before the first write**, a carry takes a `carry-before-…` snapshot of
the target, and on a move of the source too: the draft, both forms of
every figure it names, and the dossier's top-level files. A snapshot is a
local undo point; before a move between drafts you care about, `dossier
export` is the backup that survives losing the project
([the two compared](DRAFT-ITERATION.md#-snapshot-mark-revision-and-export-compared)).

**A carry is all or nothing**, even across a crash or a kill. It first
writes every new file as a hidden `.<name>.<id>.jtmp` beside the file it
replaces, with a journal of what it is about to do in
`content/.journal/`, and then commits with one rename of that journal.

- **Before the commit** nothing in the drafts has changed. If a write
  fails or the carry is interrupted, it deletes its temps and the empty
  folders it made, and reports why: `not_written` for a disk or
  permission failure, a conflict for a file changed, or created, since
  the plan. There is no record and nothing to undo, so carrying again is
  safe. The snapshots stay.
- **After the commit** the carry stands and is never rolled back. A
  Ctrl+C is ignored until it finishes. Each temp is renamed over its
  file. If one cannot be placed, the carry still reports its id and
  snapshots, names each file still to be placed and why, and exits 3; the
  webapp's banner says the same.

**An unfinished carry** is finished by the next carry, Undo or rollback
on these drafts, or the next webapp start. A `dossier rollback --force`
writes through the same journal, so a killed rollback is unfinished in
the same way. Until then the dry run, the **Carries** step and `dossier
status` name it ("Unfinished carry, Undo or rollback <id>") without
writing anything. Every other command that writes a draft, its figures,
its dossier's files or a book's outline refuses to write a file it names
(exit 1, or 409 in the webapp), saying whether that carry is still
writing (try again in a moment), stopped with files left to place, or
stopped before its commit and left only temporary files. `figure sync`
skips such a figure with the same reason, and `retrieve search --log`
prints its results and says the line was not logged.

**An edit made meanwhile.** An edit to a file the carry has not yet
placed is overwritten, and the file is named: in the result's
`overwritten` list, a `[warning]` line and the webapp's banner, or the
webapp's log when its start finishes the carry. An edit made after a file
was placed is left alone, and so is a file re-created after the carry
deleted it; recovery names each as changed after it was placed, one put
back to its text before the carry included. What recovery found is part
of the result (a `[warning]` line and the `notes` list), or of the
refusal, of the carry, Undo or rollback that ran it.

**Limits.** On Windows, a file held open by another program, such as an
editor or a sync client, can make a carry refuse with `not_written`, or
leave that file to be placed later. Windows cannot sync a folder to disk,
so there the commit survives a crash of the program but not necessarily a
power cut. Two carries or Undos started at the same moment can get a 409
that only the timing caused; try again. The journal's lock is the
operating system's file lock, which is unreliable on NFS and some WSL
mounts: keep `content/` on a local disk.

**Paths.** Every path is checked before the journal is written and again
before each rename or delete: it must lie in the draft's folder or its
dossier, with no symlink on the way from `content/drafts/` or
`content/dossiers/`. A symlinked topic folder is refused; those two
folders themselves may be symlinks, and so may the project folder.
`dossier export` and the snapshots leave the journal and its temps out.

**Undo** is in the webapp only, on the result banner and on the target's
**Carries** step, and survives a server restart. It reads the carry
record, not the whole snapshot:

- It checks only the files the carry wrote or created. If any of them
  changed since, it refuses, names that file and touches nothing. A
  later edit to anything else is neither a reason to refuse nor
  something Undo reverts.
- Otherwise it copies each changed file back from the `carry-before-…`
  snapshot and deletes each file the carry created (a copied figure or
  image, a new `math.md`, the record itself). It writes the source only
  for a move.
- It refuses a record a carry could not have written: one missing a
  field, or naming a file a carry never writes (in a dossier, only
  `evidence.md`, `rejected.md`, `scope.md`, `math.md`, `outline.md` and
  `sections.md`). The Carries step lists such a record as one Undo cannot
  read, with the reason.
- When a figure or image file it deletes is named by another Markdown
  draft in the same folder, it still deletes it, and warns, naming both.
- It snapshots each draft it writes first, as `undo-carry-before-…`,
  so an Undo can itself be undone by hand.
- `revisions.md` keeps the carry's entry and gains one for the Undo.
- It is all or nothing the way a carry is. A failure before its commit
  leaves the carry whole and still undoable.

## 🌐 In the webapp

A carry starts from the draft you are carrying **from**, in one of three
ways:

1. **The ⋯ button beside a heading** in Read: hover, tap or focus a
   heading and choose **Copy section to another draft…** or **Move
   section to another draft…**. On a narrow screen the button is always
   shown.
2. **A selection.** Select text in Read or Edit and a bar offers **Copy
   to…** and **Move to…**. It is widened to the whole blocks it touches
   when you press the button.
3. **Carry…** on the toolbar: the selection if there is one, otherwise
   the section holding the cursor in Edit, or the focused block in Read.

A section whose heading the draft writes more than once is carried by
its lines. All three wait with "Save first" while the editor has unsaved
changes, because a carry reads the drafts from disk; so does Undo. Move
is disabled while the agent is bound to the draft, since a move writes
it; Copy stays enabled. Beside Move the page says why: wait while the
agent works or a rollback runs, or, with the agent idle, take the draft
back first (**Agent writes ▾** › **Take back**).

The dialog has three steps:

1. **Choose where.** Copy or Move; the target draft, each with its genre
   and dialect; then a gap before one of its headings, or its end. The
   gap before a heading the target repeats is disabled, since it names no
   one place. When the target has an `outline.md`, its sections not yet
   written are offered too. A book's chapters are grouped under the book
   and marked with their state (accepted, drafted, stale). A draft with
   unsaved text is disabled, and the drafts that cannot be a target, one
   the agent is writing in a turn or a background subagent included, fold
   into one closed group with their reasons.
2. **Choices**, only when one arises, each with its default selected.
3. **Review what travels.** The text as it will read, each figure's
   `.txt` twin, the brought blocks with their ticks, the citekeys with
   any paper reopened and its reason, each dossier write, the glossary
   terms, the gate's result, and a **Book** panel per book
   ([above](#-carrying-into-and-out-of-a-book-chapter)). Nothing is
   written until you press **Copy now** or **Move now**. If a file
   changed since the review was built, or the carry would now do anything
   other than what the review shows, it is refused and offers **Look at
   it again**. The choices wait while an answer is being planned again,
   and if that plan is refused the answer goes back to the one shown.

The target then opens on the carried text, marked with a **carried**
chip until its next save, under a banner with **Undo**, **View
changes** (the Carries step) and the **Left for you** checklist, with a
button to the Book screen's stage for each book item. The console prints
the equivalent command, one `--ref` per tick. **Draft › Carries**, under
Advanced, lists every carry into the draft, newest first, with the files
each wrote and whether each is still as the carry left it, the rows taken
out of `rejected.md`, the choices taken and the snapshots.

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
webapp's own payload. Every flag, default and exit code is in
[CLI.md](CLI.md#-chitragupta-draft-carry).

Only a person applies a carry. An agent may run the dry run, with or
without `--move`, alone, piped or chained, and the approval model asks a
person every time for `--apply`, piped or not, since a carry writes two
drafts and an agent's grant names one
([APPROVAL-MODEL.md](APPROVAL-MODEL.md)).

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
| Another carry, Undo or rollback is still writing one of these files, or left one unfinished that could not be finished | 1 | 409 |
| Writing failed before the commit (disk full, permission denied): `not_written` | 1 | 500 |
| The agent bound to a draft the carry would write has a turn or a background subagent running, or a card waiting | -- | 409 |
| A rollback of a draft the carry would write is running | -- | 409 |
| Flags that do not combine, `--blocks` that is not a range inside the draft, or a `--ref` for a block the selection does not cite from outside it, with another answer than `bring`, `cut` or `leave`, or answered two ways | 2 | 400 |
