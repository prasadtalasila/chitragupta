# Carry: copy or move paragraphs and sections between drafts

Status: **built** for
[issue 1470](https://github.com/prasadtalasila/chitragupta/issues/1470),
in the same PR as this plan, in five slices, as version 9.22.0.
Written 2026-12-12. What changed during the build: on a copy only the
target is snapshotted, since the source is not written; the glossary
terms are shown on the review step but cannot be unticked one by one;
unticking a brought block sets it to `leave`; an acronym warning was
added (an acronym the carried text uses that the target never expands,
or uses before its expansion; one neither draft defines is left to
`draft style`); Undo is in the webapp only and refuses naming the
changed file, and snapshots each draft it writes first
(`undo-carry-before-*`); and the agent's file tools may not write a
carry record. Deferred to the roadmap: the outline `carry:` field,
per-term glossary unticking and a Carries count badge; sentence-level
fragments stay not planned. The feature's page is
[docs/CARRY-TEXT.md](../docs/CARRY-TEXT.md).
Related: [1471](https://github.com/prasadtalasila/chitragupta/issues/1471)
(backup gaps found while planning) and
[1472](https://github.com/prasadtalasila/chitragupta/issues/1472) (the docs
catch-up). The file keeps its name because the issue links to it.

**Written for** whoever builds it. **Assumed:**
[docs/DOSSIER.md](../docs/DOSSIER.md) for what a draft's dossier holds,
[docs/USER-EDITS.md](../docs/USER-EDITS.md) for what a hand edit leaves
behind, [docs/FIGURE-DRAWER.md](../docs/FIGURE-DRAWER.md) for the
two-file figure contract, and [SOUL.md](../SOUL.md) for why a citekey is
never typed, only carried. **Not covered here:** merging two sections
into one, rewriting carried prose to fit its new neighbours, and drafts
that belong to a book's signed `spec.md`.

## Why

Moving a section between drafts is a manual job of about ten minutes
with many places to get wrong: the text, the figure markers and files,
equations, tables, `evidence.md`, `math.md` and `sections.md`. Nothing
notices a missed step except `draft gate` and `draft style`, and only for
what they already check
([USER-EDITS.md](../docs/USER-EDITS.md#-edit-by-edit-what-the-dossier-records-and-what-notices)).
One command and one webapp dialog should do all of it, show what will
happen first, and be undoable.

## Goals

1. Copy or move a whole section (with its subsections) or a run of
   blocks (paragraphs, figures, equations, tables) from one Markdown
   draft to another.
2. Everything the text depends on travels with it, by rules that are
   table-driven and tested: figures, images, equations, tables, evidence
   blocks, glossary terms, the outline entry.
3. Dry run first, always. Nothing is written until a person says so.
4. Undo in one click in the webapp, refused if anything has changed since.
5. The composed result is gated **in memory before any write**; a carry
   that would fail the gate is refused, never half-done.

## Non-goals and anti-goals

- **Never invent, rewrite or retype a citekey or a quote.** Evidence is
  copied byte for byte from the source dossier. A key the ledger does not
  hold fails the gate and refuses the carry
  ([CLAUDE.md](../CLAUDE.md)).
- **Never override a rejection silently.** The one edit a carry makes to
  the target's `rejected.md` is removing the carried paper's citekey from
  the rows that name it (the owner's decision, 2026-12-12; see "A paper
  the target rejected"). The original rows are kept in the carry record and
  the reason is logged in `revisions.md`. A carry never adds a row and
  never removes another paper's key.
- No cross-format carry (`.md` to `.tex`) in this item.
- No prose smoothing, no renumbering of hand-numbered headings, no style
  repair. Findings go to a checklist for the author or `draft-reviser`.
- Drafts that are units of a book (a `spec.md` exists) are refused until
  the book track says what a carry means there.
- No marker in the draft text. Provenance lives in `revisions.md` and in
  a carry record (below).
- A draft with no dossier is refused (see "Preconditions"); this item
  does not create dossiers.

## What the owner will see

Nine wireframes in [carry-between-drafts/](carry-between-drafts/), drawn
in the webapp's current layout: the **Steps** panel on the left, the draft
(step) panel in the middle with its toolbar, the **Agent** panel on the
right, the console below and the status bar at the foot. They are
illustrative: the shipped sample project, extended with one figure, a
`math.md` row and, on pages 3 to 6, one rejection, because the sample has
none of them.

| # | Page | Shows |
| --- | --- | --- |
| 1 | [Start](carry-between-drafts/1-start-from-section-or-selection.png) | Draft panel in Read mode: a ⋯ overlay beside the hovered or focused heading offers "Copy / Move section to another draft…"; selecting blocks in Read or Edit mode shows a selection bar that never alters the selection; the toolbar has a **Carry…** entry. The Agent panel says "Reads only"; when it says "Writes: this draft", Move is disabled with the existing "The agent is writing this draft" message and Copy, which only reads, stays enabled |
| 2 | [Target and position](carry-between-drafts/2-choose-target-and-position.png) | Copy or Move; Markdown drafts that have a dossier, with genre and dialect; the `.tex` and the no-dossier rows disabled with their reason; the target's own headings as insertion gaps |
| 3 | [Review what travels](carry-between-drafts/3-review-what-travels.png) | The text as it will read; the figure and what happens to its files; the equation; citekeys, including the reopened paper; a per-file list of the dossier writes with counts and glossary ticks; the in-memory gate; a statement that both drafts are snapshotted first |
| 4 | [Choices](carry-between-drafts/4-choices-to-confirm.png) | Only when a choice arises, each with its default already selected: a figure id that clashes with a different figure in another topic folder, and a `math.md` row the target maps differently. Cited figures, tables and equations outside the selection are not a choice: they are brought along automatically |
| 5 | [Done](carry-between-drafts/5-done-with-undo.png) | The target opened on the carried section: a banner with Undo and View changes, the "carried" chip, the "Left for you" checklist, the equivalent command in the console, and a count on the new **Carries** step (the count is new UI; the step model has marks, not counts) |
| 6 | [Carries step](carry-between-drafts/6-carries-step.png) | A new **advanced** step in the Steps panel's Draft group (so the Advanced list is shown; it is not in the Guided list, which a test pins): the target draft's carry history, Undo while it is valid or the file that changed since, and the selected carry's files and audit |
| 7 | [CLI](carry-between-drafts/7-cli-dry-run.png) | `draft carry` as a dry run that lists every default it took, then `--apply` |
| 8 | [Entry designs](carry-between-drafts/8-entry-designs.png) | The three section-entry designs compared (right-click, button, inline actions); the owner chose the button, B, for touch screens; with the Edit-mode toolbar entry |
| 9 | [Selection in Edit mode](carry-between-drafts/9-selection-in-edit-mode.png) | Edit mode: a selection that starts and ends mid-paragraph and includes an image, and the review step's result: the whole blocks it touches |

The dialog has three steps, with the choices step present only when a
choice arises. Every choice has a safe default, so no choice stops a run:
the dry run lists each default taken and the flag that changes it.

## Design

### Preconditions (a carry is refused, with a reason, when any fails)

- Both drafts are Markdown, both are under `content/drafts/`, neither
  belongs to a book (`spec.md`), source and target differ.
- **Both drafts have a dossier.** The carry writes evidence, glossary and
  math rows into the target's dossier and needs the snapshots' dossier
  copy for Undo. `_copy_dossier` raises on a missing dossier
  (`_versions.py`), and the existing write routes skip the snapshot in
  that case (`_authored.py`); a carry may not skip it, so it refuses and
  names `dossier init`.
- **The editor has no unsaved changes** in either draft (webapp). The
  carry reads drafts from disk, while Edit mode's selection line numbers
  come from the unsaved buffer (`editor/buffers.ts`), so a dirty buffer
  would show the wrong blocks. Copy and Move are disabled with "Save
  first".
- No dossier file the carry would write is a symlink. A snapshot skips
  symlinks, so a write through one could not be undone.
- No agent turn is bound to the target, nor to the source for a move
  (the `WRITING` refusal of `draft_text.py`).

### One core, two front ends

`chitragupta/core/draft/carry/` is a package of small modules (the repo
limits are 250 lines a module and 25 statements a function, so the split
is decided up front): `selection.py` (what a heading or block range is),
`refs.py` (every reference kind, both directions), `assets.py` (figures,
images), `dossier_edits.py` (evidence, math, glossary, outline,
`sections.md`, `revisions.md`), `plan.py` (the read-only planner),
`apply.py` (snapshots and writes) and `undo.py`. The parser for the CLI
verb lives in `chitragupta/cli/draft/carry.py` and the routes in
`chitragupta/webapp/_routes/carry.py`; both call the core in-process, and
core never prints or exits (`DEVELOPER-AGENTS.md`).

`plan` is a JSON value: the lines carried, the assets, the evidence
blocks, the dossier edits, the choices and the defaults taken, the
warnings, and the
`expect` fingerprints it was built against.

### What a selection is

- `--section "<heading>"`: the heading's line to the line before the next
  heading of the **same or a higher level**, subsections included. This is
  computed on top of `core/draft/dossier/_sections.py`, whose `Section`
  ends at the next heading of any level; a heading inside a code fence is
  not a heading.
- `--blocks A-B`: blank-line-separated blocks, snapped outward to block
  edges. A figure marker and its caption are one block; an equation
  marker and its displayed form (`<!-- math -->` fence or `$$`) are one
  block; a table and its caption line are one block. There is no `--lines`
  option, because a line range can cut a block in half.
- No heading shift. A section is copied as written. Hand-numbered
  headings are not renumbered; the clash is a warning on the checklist.

### Selecting text and images

A selection can include prose and images and can start or end in the middle
of a paragraph. **In this item a selection always becomes whole blocks, in
both modes, and the figures, tables and equations the selected
blocks cite come with them automatically (images come with the blocks they
sit in).** That is the owner's decision of
2026-12-13 (paragraph-level selection with automatic inclusion of cited
images and equations is sufficient), and the recommendation of the Opus
review:

- **Read mode.** What is selected is rendered HTML (a citation shows as a
  number, a formula is typeset, emphasis marks are gone), so a partial
  selection cannot be mapped back to source characters. It snaps outward
  to whole blocks through `[data-line]`. A block holding an image is a
  block like any other; a figure block (marker and caption) has no
  `data-line`, so it snaps using its neighbours.
- **Edit mode.** CodeMirror's selection is source text, but it too snaps
  outward to the blocks it touches, so a carry never rewrites inside a
  paragraph. Blockquotes, list-item continuations, definition lists and
  footnote definitions snap to their whole block.
- The review step shows the blocks that result, with a note when the
  selection began or ended mid-paragraph ("the whole paragraph is
  carried").
- Everything a block contains travels by the rows of "What travels": its
  citekeys (and evidence), images, figure markers, glossary terms, math
  rows and the cited blocks brought along. An image is carried by the
  figure-file rule: same figures directory, nothing is copied; a
  different one, the file is copied beside the target and a clash gets the
  first free `-N`.
- Disabled while the editor has unsaved changes, like every Edit-mode
  entry.

Page 9 shows the Edit-mode case.

**Sentence-level fragments are not planned.** The owner decided on
2026-12-13 that paragraph-level selection with automatic inclusion of the
cited images and equations is sufficient. For the record, what a
fragment feature would have needed, from the Opus review: token-safe edges
computed on `blank()`-ed text (`_markdown_inert.blank`; nothing in
`core/draft/` knows `$…$`, emphasis pairs, or an image's `![alt]` as one
token), sentence snapping with `core/sentences.py` (it admits "a seam
landing a clause early or late", which on a move would delete part of the
next sentence), footnote references and reference-style links as a
fourth reference kind, offsets in Unicode code points, and about three
times the block work.

### What travels

Marker syntax is read from the renderer's own parsers
(`render_output/_figure_captions.py`, `_tables.py`, `_equation_captions.py`,
`_assets.py`), never copied into a second regex.

| Thing | Rule |
| --- | --- |
| Text | Copied verbatim |
| Figure whose marker is inside the range | The pair `figures/<id>.tex` and `.txt` lives in the **topic directory's** `figures/`, shared by every draft in it (flat drafts share `content/drafts/figures/`). **Same figures directory** (the common case, and the sample's): nothing is copied, renamed or deleted; the marker and caption travel and the ids are already the same files. **Different directory**: copy both files as a pair; identical bytes reuse; same id with different bytes is a **choice** (rename to the first free `<id>-N`, starting at `-2` and counting on if that is taken too, the safe default; use the target's; leave out). Markers are written with `as_posix()` |
| Same figure already placed in the target | **Choice**: the target already has a marker for this id, so a second marker would duplicate the figure and its label. Default: drop the carried marker and caption, and let the carried `figureref` resolve to the target's figure; or keep both |
| Markdown image `![..](path)` in the range | Same rule as a figure file: same directory means nothing to copy; otherwise copied beside the target, clash is the same choice |
| Figure, table or equation **cited by the selected blocks but outside them** (a `figureref`, `tableref` or `equationref`; a Markdown image has no reference marker, so images travel only when they sit inside the selected blocks) | **Brought along automatically** (the owner's decision, 2026-12-13): the cited block (the figure marker and caption, or the table, or the equation, with its files) is added. **Placement:** after the first selected block that cites it; a block reached only through another brought block goes after that block; each block is placed once, at its first citer. **Closure:** followed over a visited set, so a cycle ends; a block already inside the selection is not brought again; a block cited from two blocks is brought once; unique blocks count toward the cap of 20, past which the carry is refused and says so. **Ids:** a brought figure follows the same clash and duplicate-figure choices as a selected one; a brought table or equation id is made unique and every reference in the carried text is rewritten to match; the `math.md` rows, citekeys and glossary terms of a brought block travel with it. The review step lists each with a tick, on by default; unticking sets that block to `leave` (the reference prints unresolved, `draft style` reports `FigureUnknownRef` or its table and equation twins, and it goes on the checklist), because a reference marker stands for the words "Figure N" and cutting it would leave broken prose. `--on-ref bring` is the default; `leave` and `cut` are explicit alternatives |
| On a **move** | A block **brought along** from outside the selection is always **copied and left in the source**: moving it would take a figure or table out of a section the author did not select. If nothing in the source cites it any more, it goes on the "Left for you" checklist. A **selected** block that text staying in the source still cites stays in the source as well, by default (`--on-left-ref keep`); `cut` removes those references to it, `refuse` stops the carry |
| Equation, table | Ids made unique the same way, inside the carried text only. Mathematics has two forms (WRITING-STANDARDS §12): **inline** `$…$`, which is self-contained and needs nothing from `math.md`, and **mapped**, whose LaTeX lives in `math.md`. Details under "Glossary and mathematics" below |
| Citekey | `[@key]` is copied as is. The `evidence.md` block is copied byte for byte if the target has none; if it has one the target's stays and a differing `claim:` is a warning. A `figures (<section>):` line in a copied block names the source heading and is kept as written. A key the ledger does not hold refuses the carry |
| Citekey the **target rejected** | Carried, and the paper is **reopened** in the target: see "A paper the target rejected" below. No choice is asked |
| Glossary term, acronym | Details under "Glossary and mathematics" below. An acronym used before its definition in the target is a warning |
| Footnote reference `[^n]` or reference-style link `[text][ref]` in the selected blocks | **Not carried.** Their definitions sit in other blocks, so the carried text arrives without them; the review step and the checklist name each one and where its definition is in the source. A move leaves the definitions in the source too |
| Dialect | Different `language:` is a warning, never a conversion |
| Outline entry | Copied only if the source has one **and** the target has an `outline.md`; its `queries:` will read as "not run" in the target's status |
| `sections.md` | Derived, not edited: both drafts' files are regenerated with `sections_markdown`, and a warning says so if the existing file had been hand-edited |
| The other dossier files | See "Every dossier file, one by one" below |

### A paper the target rejected

The owner's decision (2026-12-12): **carry it, remove it from the
target's `rejected.md`, and copy its `evidence.md` block from the source.**
This is the move [DOSSIER.md](../docs/DOSSIER.md) already allows ("move a
citekey to `evidence.md` when a change genuinely reopens it, and say why
in `revisions.md`"), done by the carry instead of by hand:

1. The `[@key]` text is carried unchanged.
2. The source's `evidence.md` block for the key is copied byte for byte
   into the target's `evidence.md` (the target has none, or it would
   not have been "rejected").
3. The key is removed from the target's `rejected.md` with the existing
   `_rejected_rows.drop_rejected(text, key)` (written for #1449), applied
   to each row that names it. A row's citekey cell can name several papers
   (`` `a`, `b` ``, or `@a`); only the carried key's token is removed,
   in either form, and the row is dropped only if no key is left in it,
   backticked or `@`-written. Every other byte stays. The
   original rows are stored verbatim in the carry record as an **audit
   copy**; Undo restores `rejected.md` from the snapshot under its digest
   guard and has no second restore path.
4. The target's `revisions.md` gets a line naming the key, the carried
   section, its source, the **earlier reason for the rejection**, and any
   other keys still named in an edited row, so the reversal is on record.
5. Page 3 shows the row being removed, with its reason, before anything
   is written. It is shown, not asked: there is no choice.

My calls, for the owner to confirm: if the source has **no** evidence
block for that key (the draft cites a paper it never recorded), the carry
is refused and names the key, because there would be nothing to reopen the
paper with; and if the target has both an evidence block and a rejected
row for the key (an inconsistent dossier), the target's block stays and
only the row is removed. The source's `rejected.md` is never touched,
on a copy or a move.

### Glossary and mathematics

**Glossary** (`scope.md`, `## Glossary`: one bullet per term,
`- **Term** -- definition`, wrapped lines indented, an abbreviation in
brackets belonging to the term):

- A source term is **used** if its name or bracketed abbreviation appears
  as a whole word, case-insensitively, in the carried text, or if a carried
  `## Symbols` row links it (``| `M_0` | **Baseline** |``).
- Each used term the target lacks is appended to the end of the target's
  glossary, byte for byte, wrapped lines included. Page 3 lists them with a
  tick each, on by default, because whole-word matching can over-collect.
- A term the target already has stays as the target wrote it; a
  differing definition is a warning, never an overwrite.
- A textbook-chapter target reads the glossary to find where a term first
  appears and reports a body section with no Check yourself block
  (`SectionNoCheck`); a carried first appearance can trigger it, and it
  goes on the checklist.
- On a move the source's glossary is not pruned: a term may be used
  elsewhere, so unused ones are listed under "Left for you".

**Mathematics.**

- **Inline** `$…$` and `$$…$$` carry as text and need no `math.md`.
- **Mapped** (backtick spans and `<!-- math -->` fences resolved through
  `math.md`): the carry finds every span in the range that equals a key of
  the source's mapping table and **appends that row to the target's
  `math.md`**, creating the file if the target has none. The target's
  mapping stays its own: this copies rows into it, it does not borrow
  another unit's mapping, which the dossier forbids.
- The `## Symbols` rows for the carried mapped symbols are copied too, and
  each brings its linked glossary term along, per the glossary rule.
- The "Not mathematics" table: a carried span that the source lists there
  is added to the target's table.
- **Conflict**: the target already maps the same span to different LaTeX,
  or lists as code a span the source maps as mathematics (or the reverse).
  This is the one choice for mathematics. Default: keep the target's row,
  so the carried equation is set the way the target sets that span; the
  alternative is to skip that block. The carry never overwrites a
  target row.
- New mapping rows widen the target's "your own symbols" name set, so
  existing backtick spans in the target can raise new `draft render`
  `[math]` gap warnings. The dry run says so and the checklist repeats it.
- **One form per draft** (WRITING-STANDARDS §12): carrying mapped text into
  a target that writes inline, or the reverse, is a warning naming the
  spans, not a conversion.
- A key may not contain a newline, so nothing is reflowed.

### Every dossier file, one by one

All 13 files a dossier can hold and its `versions/` folder, plus the
`style-dismissed.md` file #1479 adds and the `carries/` folder this plan
adds, in the order
[DOSSIER.md](../docs/DOSSIER.md) lists them. "Target" is the draft that
receives; on a copy the source is not written at all.

| File | Written in the **target** | On a **move**, in the source | Not carried, and why |
| --- | --- | --- | --- |
| `README.md` | nothing | nothing | A label, parsed by nothing |
| `scope.md` | **Glossary terms** used by the carried text (above) | nothing; unused terms are listed under "Left for you" | `genre`; `language` (compared, a warning if different); `corpus` and `draft digest` (the target's digest is not re-stamped, so `dossier status` reads "changed since last stamp", which is true); the argument fields `problem.condition`, `problem.consequence`, `question`, `key_terms`, `objections`, which are the author's; `Reader`, `Covers`, `Does not cover`, `Arc`, which describe the whole draft |
| `evidence.md` | **One block per carried citekey**, byte for byte (`relevance:`, `claim:`, `quote:`, any `figures (<section>):` line as written), only if the target has none; where it has one, the target's stays and a differing `claim:` is a warning | Blocks of citekeys no longer cited anywhere in the source are pruned (the logic of `dossier prune --citekey`) | A block the target already has; blocks for keys the range does not cite |
| `rejected.md` | **Each carried paper's citekey is removed from the rows that name it** (above); a row left naming other papers stays | untouched | Every other row; the source's rows, which judge papers for another draft |
| `sections.md` | Regenerated from the target (`sections_markdown`) | Regenerated from the source | Hand edits to the table are overwritten, with a warning |
| `steering.md` | nothing | nothing | What the author asked in chat for the **other** document; copying it would override the target's own instructions |
| `revisions.md` | One appended line: what was carried, from where, which citekeys, figures and glossary terms, and any paper reopened with its earlier reason | One appended line, on a move only | History is never edited. An Undo appends its own line |
| `provenance.json` (thesis and deep-research drafts only) | nothing | nothing | It maps sections to citekeys and is **out of date after a carry**; listed under "Left for you" so the author regenerates it |
| `retrieval.md` | nothing | nothing | A log of searches run for another draft. Consequence, stated in the `revisions.md` line: re-grounding the target will not know the queries that found the carried evidence, so the carried section is re-grounded from its evidence blocks only |
| `math.md` | **Mapping rows, "Not mathematics" spans and `## Symbols` rows** for the carried text (above), appended; the file is created if the target has none | Rows whose span is no longer used anywhere in the source are removed | Rows for spans the range does not use |
| `outline.md` | The section's entry (`brief:`, `claim:`, `queries:`, `picks:`), only if the source has one **and** the target has an `outline.md`. Its `queries:` read as "not run" in the target's status | The entry is removed | An outline the target does not have is never created |
| `paper.md` | nothing | nothing | Research-paper-wide inputs (software, venue, message, contributions) |
| `style.md` | nothing | nothing | The target's learnt style governs. Style findings on the carried text go on the checklist |
| `figure-conventions.md` | nothing; a carried figure that departs from the target's conventions is a warning | nothing | Per-section blocks written by `figure-drawer` for the target |
| `style-dismissed.md` (#1479) | nothing | nothing | A dismissal names a finding in **this** draft's sentence; the owner chose (2026-12-14) not to carry it, as for `style.md`. A finding dismissed in the source shows again on the carried text in the target and goes on the checklist. On a move the source's entry for the moved sentence is left; it matches no sentence there, so it is inert. Carry reads nothing from #1479's file format |
| `versions/` | A `carry-before-...` snapshot of the target (draft, both figure forms, top-level dossier files) | The same, of the source, on a move only | |
| `carries/<id>.json` (new) | The **carry record**: snapshot names, every file written or created with its post-carry digest, the removed `rejected.md` rows, the choices taken | nothing | A snapshot copies top-level dossier files only, so Undo cannot resurrect a deleted record |

Besides the dossier: the draft file itself; `figures/<id>.tex` and
`.txt`, and images, under the rules in "What travels"; and nothing else.
Project-level files such as `acronyms.toml` are not touched; running
`dossier acronyms-suggest` afterwards is a line on the checklist.

### What a move also does to the source

1. Removes the carried lines. Blocks brought along from outside the
   selection are copied and stay in the source.
2. Regenerates `sections.md` and removes the `outline.md` entry.
3. Prunes the `evidence.md` blocks of exactly the citekeys no longer cited
   anywhere in the source (the logic of `dossier prune --citekey`, not its
   whole-file default; it refuses duplicate blocks, and the carry reports
   those). The source's `rejected.md` is never touched.
4. Removes `math.md` rows whose span is gone, and appends its own
   `revisions.md` line.
5. **Never deletes a figure or image file.** A pair the source no longer
   uses is listed under "Left for you", because the files may be used by
   another draft in the same topic directory, and the carry cannot see
   them all.

### Order of writes and failure

1. Re-read everything the plan read. Refuse with 409 if any fingerprint
   differs: both drafts, **and** the dossier files and figure files the
   plan read (`picks.py` and `_authored.dossier_files` do the same), so
   page 3 can never say "copied" and apply write "the target's stays".
2. Compose the new target text, and the new source text for a move, **in
   memory**, and run the gate's `check_text` on both. `check_text` needs
   the citable set, which today is the private `_citable()` in
   `citation_gate.py`; the carry first exposes it as a public function
   instead of importing a private name across modules. A failure refuses the
   carry and writes nothing.
3. Take a snapshot of each draft involved with a new public helper,
   `take_carry_snapshot`, in `_rollback.py`'s neighbourhood (its `_label`
   is private and fixes the `webapp-` prefix), labelled `carry-before-...`
   for the CLI and the webapp alike. It is unconditional; the dialog states
   it and offers
   no tick box.
4. Write the figure and image files, then the target's dossier files
   (`evidence.md`, `rejected.md`, `scope.md` glossary, `math.md`,
   `outline.md`, `sections.md`), then
   the target draft, then, for a move, the source dossier and draft. Each
   file through `write_atomically`. A move fails towards a duplicate, never
   towards loss.
5. Write the **carry record** to the target's dossier
   (`carries/<id>.json`): the snapshot names, every file written or
   created, the post-carry digest of each, and any `rejected.md` row
   removed. Append a `revisions.md` line to the target's dossier, and to the
   source's on a move only. A failure anywhere in steps 4 and 5, an
   interrupt too, puts back every file written from the bytes held before
   its first write (the `revisions.md` entries included), deletes every
   file created and every folder made that is left empty, and tries every
   path; any not put back are named in one error with the snapshots. A
   file to be created that exists by its write is refused (409).

### Undo

`rollback()` writes back **every** file a snapshot holds and deletes
nothing (`_rollback.py`), so calling it would revert unrelated later edits
(a hand-edited `steering.md`, a redrawn figure that sibling drafts share).
The only rollback route today, `POST /api/agent/rollback`, is also tied to
an agent session's bind snapshot. So Undo is new code that does not call
`rollback()`: a core `undo_carry` and `POST /api/draft/carry/undo`.

- The carry record lists every file the carry **wrote** (changed) or
  **created**, with the post-carry digest of each.
- Undo checks only those files. If any no longer matches its digest it
  refuses with 409 naming the file, and touches nothing. A later edit to
  anything the carry did not write is neither a reason to refuse nor
  something Undo reverts.
- Otherwise, for each changed file it copies back the bytes from the
  `before-carry` snapshot, and it deletes each created file (figure and
  image files, a new `math.md` or `outline.md`, the record itself).
- It touches the source draft and dossier only for a move, because only a
  move wrote them. The `revisions.md` log is append-only: a line written
  by a carry stays after Undo, and Undo appends its own line.
- A failed Undo puts back what it changed the same way, so the carry
  stays whole and undoable.
- A person's click only. No CLI verb rolls back; the CLI prints the carry
  id and says to use Undo in the webapp, as `_rollback.py` prescribes.
- `GET /api/draft/carry/list?draft=` returns the records and whether each
  is still undoable, so Undo survives a server restart and is offered
  whenever the target is opened while it is valid.

### Approval model and parity

Per `DEVELOPER-AGENTS.md`, a new verb or write flag needs rows in
`core/policy/rows.py` and a webapp route with a parity case, and a new
`/api/` route needs a row or a `WEBAPP_ONLY` entry:

- `draft carry` without `--apply`: a read row, tier 1.
- `draft carry --apply`, with `--move` as an extra mode under it: human-only,
  like `dossier pick --apply` (`_HUMAN`), tier 4 `every_time`. A plain
  `--move` dry run writes nothing and stays on the read row. One
  draft-scope grant binds one
  `draft_arg`, and a carry writes two drafts, so an agent may dry-run a
  carry and may not apply one.
- `DISPLAY` holds builder argument names: `section`, `blocks`, `after`,
  `before`, `end`, `on_clash`, `on_ref`, `on_left_ref`,
  `on_duplicate_figure`, `on_math_conflict`.
  `apply` and `move` are in a row predicate, so they must not be there
  (`tests/cli/test_policy_leaves.py` fails an option that is both).
- The new rows move the count asserted in `tests/core/policy/test_rows.py`;
  the parity cases are separate and do not.

### The carry record: why it exists and what it holds

A snapshot answers "what did these files look like before?". It cannot
answer the three questions Undo has to ask, so the record exists:

1. **Which files did the carry write or create?** Undo may touch only
   those. A snapshot holds every top-level dossier file and cannot tell a
   file the carry changed from one the author edited later.
2. **Is each of them still as the carry left it?** That is the post-carry
   digest; without it Undo cannot refuse before clobbering a later edit.
3. **What must be deleted?** Files the carry created (a new `math.md`, a
   figure file, the record itself) are in no snapshot, so nothing else
   knows to remove them.

It also holds what no snapshot shows and the Carries step displays: the
choices taken and the `rejected.md` rows removed (an audit copy; Undo
restores that file from the snapshot). Keeping it in memory would lose
Undo on a server restart; keeping it only in the UI would lose the CLI's
carries. A subdirectory of the dossier is used because a snapshot copies
top-level files only, so no rollback can delete the record.

`carries/<id>.json`, one per carry, in the **target's** dossier:

| Field | Holds |
| --- | --- |
| `id`, `at`, `kind` | Timestamp id, ISO time, `copy` or `move` |
| `source`, `target` | Project paths of both drafts |
| `selection`, `position` | The heading or block range, and where it went |
| `snapshots` | The `carry-before-...` names, target and (move only) source |
| `written` | Each file the carry changed: path and post-carry SHA-256 |
| `created` | Each file the carry created: path and post-carry SHA-256 |
| `removed_rejected_rows` | The original `rejected.md` rows, verbatim (audit copy) |
| `choices` | Each choice and the answer taken, default or not |
| `citekeys`, `glossary`, `figures` | What travelled, for the Carries step's summary line |

The record never holds text from either draft, so it adds nothing to the
1 MiB body cap and nothing a reader could mistake for a source of quotes.

### Entry points, and why selection is never altered

A whole **section** and a **selection** are two entry points. Neither
changes how text is selected, copied or deleted today.

- **Selection.** The browser's or CodeMirror's selection is never altered.
  A selection bar is an overlay that appears for a non-collapsed selection
  inside the draft panel only. The whole blocks the selection touches are
  worked out **when the bar's button is clicked**: in Read mode by walking
  from the selection's two ends to the nearest `[data-line]` block
  (`MarkdownRead.vue` already does this), in Edit mode from the CodeMirror
  selection. Figure blocks carry no `data-line` (`render.ts` skips them),
  so they snap using their neighbours. Read mode cannot delete text, and
  in Edit mode the bar only sits on top of the editor. On the narrow tier
  the bar is pinned to the bottom so the phone's own copy/paste menu does
  not cover it. The paper panel's Pick has its own button and is
  unaffected.
- **Section.** Three designs were compared (page 8, owner's request):
  right-click only, a button only, and inline Copy and Move beside the
  title. **Chosen by the owner: design B, the button** (it works on touch
  screens, which have no hover and no right-click), and an Edit-mode
  toolbar entry. Right-click was dropped: it has no touch path and hides
  the browser's own menu. Inline actions were rejected: they crowd the
  title and leave no room for a third action.
  - The button is **one overlay outside the rendered content**, placed
    beside whichever heading is hovered, tapped or keyboard-focused, and
    always visible on the narrow tier. It is not a node inside the heading:
    `MarkdownRead` patches rendered HTML straight into the pane
    (`patchChildren`), which would drop or fight a node added there, and a
    button inside each heading would add a tab stop and break the pane's
    one-block-in-the-tab-order navigation.
  - No `contextmenu` handler is added anywhere. For the keyboard, the
    overlay appears when a heading block gets focus through the Read pane's
    arrow-key navigation (`MarkdownRead.vue`), and is the next Tab stop after
    it (or Enter on the focused heading opens the menu). It lives outside
    the subtree that `patchChildren` re-renders.
  - The menu reuses the Popover pattern of `DraftToolbar.vue`'s "Agent
    writes" menu; `components/ui` has no dropdown and `MenuSheet` is the
    theme sheet.
  - In Edit mode a heading is a CodeMirror line with no button, so the
    toolbar gets a **Carry…** entry (marked `data-tool`, so it joins the
    toolbar's arrow-key order). It acts on the section containing the
    cursor in Edit mode and the focused block in Read mode, on the
    selection when there is one, and follows the same "Save first" rule.

### Backup before a carry

Yes, and it is unconditional: a `carry-before-...` snapshot of **each draft
involved** (the target on a copy, both drafts on a move), taken before the
first write. It holds the draft's bytes; for each figure marker in the
draft at that moment, both `.tex` and `.txt` (`_versions.py`); and the
dossier's top-level regular files, including `rejected.md`, `math.md`,
`scope.md` and `provenance.json`. It does **not** hold subfolders
(`versions/`, `carries/`), symlinks, Markdown images, figure files the draft
does not reference, or any other draft in the topic directory. That
leaves nothing the carry *changes* uncovered: it never overwrites a figure
or image file (a clash is renamed), so every such file is one it created,
which Undo deletes, as it does a new `math.md` and the record.

**What a backup holds, compared.** There are three kinds of backup in
the repo and the carry's snapshot is the second:

| | `mark-revision` and `dossier snapshot --label` | Webapp snapshots: `webapp-bind-*`, `webapp-before-rollback-*`, `webapp-edit-*` (editor and dossier-file Save), `webapp-<row>-*` (authored writes), and the carry's `carry-before-*` | `dossier export` bundle |
| --- | --- | --- | --- |
| The draft file | Yes | Yes | Yes (every draft, or the ones named) |
| Figure `.tex` and `.txt` | Only those a marker names at that moment; a symlink inside the draft's directory is followed | Same | **Everything under `drafts/` for the whole project or a topic name; a single draft's name leaves the figures out** (`figures/<id>.tex` does not match `dt-overview/survey`) |
| Markdown images and other files beside the draft; a flat draft's shared `content/drafts/figures/` | No | No | Same rule as figures: yes for the whole project or a topic, no by draft name |
| Dossier top-level files (`evidence.md`, `rejected.md`, `math.md`, `scope.md`, `provenance.json`, …) | **No** (`take()` is called without `with_dossier`) | Yes; a symlinked file is skipped | Yes |
| Dossier subfolders (`versions/`, `carries/`) | No | No | Yes (the dossier is walked recursively) |
| Review reports | No | No | `.md` and `.json` by default. By draft name, only reports whose suffix is a review aid; **`<stem>.accepted.json` is not one, so it is left out**. Other review files need `--with-rendered` |
| Evidence sidecar and renders (`content/rendered/`) | No | No | Only with `--with-rendered` |
| Other drafts of the topic | No | No | Yes for the whole project or a topic name |
| Where it lives | The dossier's `versions/` | The same | A `.tar.gz` outside the project |
| How it comes back | `draft diff --against`, never a restore | The agent bind snapshot: rollback in the webapp (`POST /api/agent/rollback`). Edit and authored snapshots: `draft diff --against` only. The carry's: Undo | `dossier restore`, a dry run unless `--force`; a **symlink in the bundle makes restore refuse the whole archive** |

Neither carries the ledger, `content/parsed/`, `bibliography.bib`,
`content/specs/`, `acronyms.toml`, `seed_topics.toml`,
`verbatim_allowlist.toml`, `content/tldr/`, `content/style-notes/` or
`config.toml` ([MIGRATION.md](../docs/MIGRATION.md)). A snapshot is a
local undo point, not a backup that survives losing the project; an
export is that. The page advises exporting before a move that touches
several drafts. **Four findings outside this item**, to file separately:
exporting one draft by name leaves out its figure files and images;
exporting one draft by name leaves out its `<stem>.accepted.json`;
`dossier snapshot --label` and `mark-revision` keep no dossier files
although the roadmap lists adding them; and a symlink inside a bundle
makes `dossier restore` refuse everything.

**No automatic snapshot after a carry** (the owner asked; decided with
Opus). The before-snapshot, the live files and the carry record already
define the carried state; the first webapp Save after a carry takes an
automatic snapshot because the bytes on disk differ from the last saved
ones (`draft_text.py`), and that is the post-carry state; and a rollback
to an after-snapshot would clobber later edits like any rollback. The one
gap is an edit made in a terminal or by the agent, which no snapshot
covers; the result banner therefore names the before-snapshot and offers
the existing **Snapshot** button. There is no `--snapshot-after` flag.

### Using outline.md

The owner asked why the choice is not made in `outline.md`. The dialog and
the CLI stay primary: `outline.md` is optional (most dossiers have none),
it declares structure and per-section briefs, queries and picks, not text
moves, and a dry run, block-level selection, choices and Undo do not fit
a file edit. Two uses of it are in this item: when the target has an
`outline.md`, the position picker also offers the sections it declares
that the draft has not written yet, and the section's outline entry is
copied. **A `carry:` field is deferred to its own item.** Today
`_outline.py`'s `dispatch` knows only `brief:`, `claim:`, `queries:` and
`picks:`: a lone `carry:` line is reported as "unrecognised line", one after
a `brief:` or `claim:` is silently absorbed into that text (so genre skills
would read it as steering), and a section holding only `carry:` reads as
"nothing declared". Adding it means changing the parser, `--check`,
`dossier status`, every genre skill that drafts from `outline.md` and the
help bundle, so this plan promises no syntax for it.

### Webapp surface

| Route | Does |
| --- | --- |
| `GET /api/draft/carry/targets?draft=` | Eligible drafts with genre and dialect, headings, and for each ineligible one the reason (a disabled row says why) |
| `POST /api/draft/carry/plan` | The dry run: a plan, with the choices and the defaults taken |
| `POST /api/draft/carry/apply` | Takes selection, position and answers, **re-plans server-side**, refuses (409) unless every file it reads is in `expect` unchanged and its `plan_digest` matches the plan shown, writes; the text is never in the body, so the 1 MiB cap is not an issue |
| `POST /api/draft/carry/undo` | See Undo |
| `GET /api/draft/carry/list?draft=` | The carry records in this draft's own dossier (the target's; Undo of a move is offered from the target), newest first, each with whether Undo is still valid and, if not, the file that changed; it feeds the Carries step and the page-5 banner |

Every apply response carries a `command` field, which the console prints
as `$ command` (as `picks.py` does); Undo has no CLI equivalent, so it
logs as `webapp: undo carry`. There is **no new Agent-feed line**: the feed
is one agent session's event stream, and a carry into a bound draft
already shows up as the draft watch's gate line; a new event kind is not
worth its generated types for this item. Types are generated like every
other route (#1276). The dialog is a lazily
loaded component, as `RollbackDialog` is, to stay inside the 150 KB
initial-JS budget. The figure preview on page 3 is the `.txt` twin in a
monospace box: it needs no TeX run, and the TikZ render stays in Render.
When an agent is bound but idle, the response carries `agent_bound` as
`draft_text.py`'s does.

### CLI

```text
python -m chitragupta.draft carry SOURCE TARGET
    (--section HEADING | --blocks A-B)
    [--after HEADING | --before HEADING | --end]
    [--move] [--apply] [--json]
    [--on-clash rename|reuse|omit]
    [--on-ref bring|cut|leave]            cited blocks outside the selection
    [--on-left-ref keep|cut|refuse]       move only: staying text cites a moved block
    [--on-duplicate-figure drop|keep]     the target already shows the figure
    [--on-math-conflict target|skip]      the target maps a span differently
```

Paths are project paths, as the other draft commands take them. Dry run
unless `--apply`, as `dossier prune`. Every choice has a non-destructive
default (`--on-clash rename`, `--on-ref bring`, `--on-left-ref keep`,
`--on-duplicate-figure drop`, `--on-math-conflict target`); the dry run
lists each default it took with the flag that changes it, and `--apply`
reports them again. A carry is refused, with the house exit code for a
refusal, only for the preconditions, a missing source evidence block for a
paper the target rejected, a stale fingerprint, or a failing gate. Both
front ends label their snapshots `carry-before-...`.

### Security

- Both paths go through `DraftPath` and `confined`, and a symlinked dossier
  file the carry would write is refused (a snapshot skips symlinks).
- A marker's figure path is untrusted text. `_resolve_sibling` rejects only
  absolute paths and `..`, so the carry **adds** refusals for a backslash,
  a drive letter and a symlink. It is resolved with the
  renderer's `_resolve_sibling` and `draft_figure.py`'s `confined` and
  `unlinked` checks, which accept any path inside the draft's directory,
  not only `figures/`; a `..`, a symlink, a drive letter or a backslash is
  refused, and the target-side name is built from the id, never from the
  source path.
- Refusals use the existing refusal classes. The security log records
  approval decisions and runs, not route refusals, so no new log line is
  promised beyond what the approval rows already produce.

## Documentation

Two notes the owner asked for.

**1. Write `docs/CARRY-TEXT.md`**, the page that explains the feature, in
the last slice. Open questions for the owner: every page under `docs/`
is named in upper case with hyphens, never underscores (`USER-EDITS.md`,
`MANUAL-FIGURE.md`), so `CARRY-TEXT.md` or `CARRY.md` would match the
house; the plan uses the owner's `CARRY-TEXT.md` until told otherwise. The
page starts with a `Status:` line like the others (`TOKENS.md:3`), is in
the mkdocs nav, is linked from `FEATURES.md`, `USER-EDITS.md` (the "Move a
section" row) and `INDEX.md`, and explains: what travels and what does not
(the file-by-file table), the reopened-paper rule, the choices and their
defaults, the backup and Undo, and the three entry points. Also update
`CLI.md`, `ARCHITECTURE.md` (the `core/draft/carry/` package and its
routes) and the webapp task page: extend `docs/web/DRAFT-ITERATION.md` and
its terminal twin `docs/DRAFT-ITERATION.md` rather than adding a page,
because `tests/test_docs_web_twins.py` requires every `docs/web/` page to
have a twin that links back, a row in `INDEX.md` and a place in the nav.
Only pages in the mkdocs site are changed, and none of the **six**
`WRITE-A-*` guides (BOOK, DEEP-RESEARCH, SURVEY, TEXTBOOK-CHAPTER,
THESIS-CHAPTER, TUTORIAL; the project memory says five).

**2. A separate docs catch-up item**, not part of this one: write
`plans/docs-refresh-<yyyy-mm>.md` (the shape of
`plans/docs-refresh-2026-10.md`: a `Status:` line, then Written for /
Assumed / Not covered here) that audits which features shipped since the
last whole-docs audit (6.155.0) lack documentation, found from `git log
--first-parent` and the release notes, and writes the missing pages. It is
limited to pages in the mkdocs site and leaves the `WRITE-A-*` guides
alone. It starts from the recent merges visible in `git log` (for
example #1464 activity, #1466 token log, #1454 dossier discover), but the
list of what is actually missing comes from the audit, not from this plan.

## Approaches considered

| | Trade-off |
| --- | --- |
| **A. A deterministic carry command plus a webapp dialog (chosen)** | Same result every time, testable byte for byte, no model in the loop. Costs a planner that must know every marker kind |
| B. A skill that has the agent do the manual steps | Cheapest to write, but every run re-derives the steps and spends tokens, and an LLM is what is most likely to retype a citekey |
| C. Webapp only | Smaller, but the CLI is where scripts and the agent work, and its dry-run report is the best test surface |
| D. Declare the carry in the target's `outline.md` | Declarative and reviewable, but the file is optional, has no notion of a text move, and its parser would need a new field (see "Using outline.md"). Deferred to its own item |

## How it gets built

One issue, one branch, one PR; the single MINOR bump on the last slice,
the earlier slices PATCH. At most two subagents at a time, in separate
worktrees.

| Slice | Content | Size |
| --- | --- | --- |
| 1 | Selection, planner and applier for text, figures, images and citekeys; the carry record; `draft carry` copy and move; dry run; in-memory gate; snapshots; the policy rows and parity entry; **the line in `docs/FEATURES.md` naming `draft carry`**, because `tests/test_features_doc.py` fails the slice that adds a `draft` verb until FEATURES.md names it | Largest: about 2 days |
| 2 | Equations, tables, `math.md` tables, glossary, outline, `sections.md`, `revisions.md`, the automatic closure of cited figures, tables and equations (placement, visited set, 20-block cap, id rewriting) and `--on-left-ref`, the choices and their flags | About 2 days |
| 3 | Routes, generated types, `undo_carry` and its route | About 1 day |
| 4 | The hover and selection entry points, the dialogs of wireframes 2 to 4, the result banner and "carried" chip, the **Carries** step (a new row in `workspace/catalogue.ts`, group Draft, advanced), the "Save first" rule and the console command | About 2 days; the Carries row is `view: "carries"` (a new `StepView` member and panel, as `tokens`/`TokensPanel`), `runs: []`, `guided: false`, `marks: []`, because the catalogue test requires every `runs` entry to be a registered read or write view and the carry routes are custom, like `picks.py`; it must not join `GUIDED_IDS`. The heading button is one overlay outside `MarkdownRead`'s patched content; the Edit-mode **Carry…** is a `data-tool` toolbar button |
| 5 | The documentation in the next section, a FEATURE-ROADMAP.md entry, and the help bundle (about 1 KB under its cap at v9.11.0, so check it first) | About 1 day |

Total about 8 working days.

## Tests

- Fixtures extend the shipped sample project, so every citekey is a real
  one; the figure, the equation and the rejection are added in the
  fixture.
- Copy then gate passes; move then Undo restores both drafts and dossiers
  byte for byte and removes every file the carry created; Undo after a
  later edit refuses with 409 and names the file; Undo after a server
  restart works.
- One test per row of "What travels", including the same-directory and
  different-directory figure cases, identical and different bytes on a
  clash, a heading inside a code fence, `$$` and fenced equations, an image
  reference, a table, and each of the three reference kinds in both
  directions; the automatic closure (a cited figure that cites an
  equation), the 20-block cap and its refusal; a move that leaves a cited
  block in the source because other text still cites it.
- A paper the target rejected: its key leaves `rejected.md` (other rows
  byte for byte; a two-key row loses one key and the other stays
  rejected), the source's evidence block arrives, `revisions.md` names
  the earlier reason, and Undo puts the row back; a key with no source
  evidence block refuses the carry.
- Glossary: whole-word and abbreviation matches, a term pulled in by a
  `## Symbols` link, a target term that already exists, wrapped
  definitions byte for byte.
- `math.md`: mapped rows, symbol rows and not-math spans appended; a key
  conflict keeps the target's row; a target with no `math.md`; inline into
  mapped and the reverse warn; a source `<!-- math -->` fence.
- Undo keeps what the carry did not write: copy, hand-edit `steering.md`
  (or redraw a shared figure), Undo; the edit survives and Undo succeeds.
- Move never deletes a figure file another draft in the directory uses.
- Refusals: stale fingerprint (409, including a dossier file that moved),
  agent bound, agent bound but idle (`agent_bound`), `.tex` target, a book
  unit, no dossier on either side, a marker path with `..`, a symlinked
  figure, a Windows drive-letter path.
- Policy and parity: the row count, the human-only rows, the parity census.
- One browser run through pages 1 to 6 and 9. The webapp has two known flaky
  e2e tests (#1413, #1432); do not add a third.

## Left to the builder

- Where in the outline the "carried" chip clears (next save is the
  proposal).
- The exact wording of refusals, in the house voice.
- Whether Undo also appears on the Activity screen; the proposal is the
  result banner and reopening the target only.
