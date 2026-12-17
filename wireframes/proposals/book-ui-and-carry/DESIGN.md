# Book screen redesign, and carrying sections into book chapters

Status: **approved by the owner**, 2026-12-17. Issues: #1517 (registry label finding), #1518 (carry), #1519 (Book screen), #1516 (full-book Word and Markdown, later). Wireframes: `00` to `24` in this folder.

## Intent

A book author works through the Book screen: outline, chapters, assembly, reading. Today that screen
shows every button's result in a side sheet or the console, puts the same buttons on every chapter, has
no rendered book, splits the outline from its sign-off, and ends in a stop ("Sign-off 2") that records
nothing. Separately, `draft carry` refuses any draft that belongs to a book, so a section cannot be
moved into or out of a chapter.

Success: an author can see every chapter and its state on one page, act on one or many chapters, run the
assembly with one click and watch it, read any part of the built book in four formats, and carry a section
into a chapter with the book consequences shown first.

## Goals

- Four stages in the left pane: **Outline, Chapters, Assemble, Read**. Same layout as the current webapp
  (top bar, Pipeline pane, paper panel, Agent pane, console).
- Results print in the paper panel. No result sheet, no full file paths (names relative to the book).
- Chapters is one table (wireframes `13`, `14`), grouped by part, chapter names link to the draft page,
  "Open" shows the rendered chapter in an overlay, a row menu holds the rest, bulk accept (`20`, `21`).
- Outline merges spec and sign-off: read, edit, diff against the signed text, sign (`04`).
- Assemble is a core command run as a job, with a confirmation dialog and live steps (`16` to `19`).
- Read shows the PDFs cut from `book.pdf`, with format tabs (design D1, `22`) and a list of the files.
- Carry accepts book chapters as source and target, with a Book panel in the review step (`07` to `09`).

## Non-goals

- No sign-off after reading the book. Read is a viewer; the CLI's `spec status --pipeline` keeps its five
  stops.
- No full-book Word or Markdown yet (#1516).
- No `.tex` chapter as a carry target.
- The assembly writes no prose and edits no chapter. A carry never edits `spec.md` unless the author ticks
  "add to the spec", and never signs it.

## Constraints

- Every webapp feature has a CLI twin over one core (owner rule). `draft book assemble` is a CLI command
  first; the page runs it through the job runner.
- A human click and its confirmation dialog are the consent, as for Accept and Sign. No agent is involved
  in assembly.
- No citekeys in wireframes, tests or docs examples (use placeholders).
- One PATCH per slice, one MINOR bump and release on the last slice of each issue. A release needs the
  owner's say-so. Policy rows for new write routes are human-only.

## Approaches considered

| Question | Chosen | Dropped, and why |
|---|---|---|
| Stage layout | Left pane, four stages (`02` refined) | Top tabs: the owner wants the left pane kept |
| Chapters page | Table with parts, filters, bulk bar (`13`) | Board by state; list beside text: less room for the table's actions |
| Run the assembly | Core command run as a job | Skill via the Agent pane: permission prompts per write, progress relies on the model, output varies |
| Per-chapter PDFs | Cut from `book.pdf` by page range | One LaTeX run per chapter: about 8 times the build time, numbering differs from the book |
| Read formats | Tabs beside the Show menu (D1, `22`) | Cards (D2), matrix (D3) |

## Decisions

**Carry into books.** Book chapters join the target picker, marked with state; refused drafts fold into one
group. The review step shows a Book panel: the chapter's state change (accepted becomes stale), new
`registry check` findings, `spec align` findings for the touched chapters, a tick-box "add it to the spec"
(needs the author's re-approval), and "Left for you". The carried text's in-text labels are renamed on a
clash (`fig:loop` becomes `fig:loop-2`) and references inside the carried text follow; the source keeps its
label. Moved-out sections get the same checks on the source. Findings warn; they never block.

**Registry.** `registry check` gains a finding: a label (`{#id}` or `\label{id}`) defined in more than one
chapter. Today the anchors are a set and duplicates vanish.

**Chapters.** Row actions: name link (draft page), Open (rendered overlay), one primary button
(Accept, Re-accept, Write…), a ⋯ menu (edit, diff since accepted, unit contract, gate, agenda, render,
copy section, dossier). Part rows: Gate part, Accept ready. Book bar: Gate all, Agenda all, link to Outline.
Bulk accept: one dialog; a re-accept keeps its recorded grounding, a first accept records none; each chapter
runs the gate first, a failure refuses only that chapter. Grounding papers stay in the single-chapter Accept
dialog under "Optional". "Write…" opens the Agent pane with a pre-filled request from the unit contract.

**Assemble command.** `draft book assemble <book> [--author] [--no-pdf] [--style] [--verbatim] --json`:
1. signed outline and every unit accepted (stops); 2. registry check, printed, never stops;
3. registries and back matter (stops); 4. chapter fragments, refusing a table, figure or equation id used
by two units (stops); 5. compose `book.tex` and `book.md` from the outline by the skill's conventions
table; 6. gate on `book.tex` (stops); 7. PDF build (`lualatex`, `bibtexu`, `lualatex` twice, then index and
one more pass) with the dropped-citation check (stops); 8. split the PDF per chapter, appendix and preface
by page range (reports); 9. each chapter's Markdown and Word, by the existing standalone render (reports); 10. optional style and verbatim scans (off by default, reports).
It writes `assemble-status.json` after each step and emits the same events as JSON Lines.

Step 5 decisions made: the author comes from the outline and is editable in the start dialog for that
build only; no `\label{ch-NN}` (the outline id is the label); a chapter drafted as `.tex` is copied into
the rendered folder with `\label{<unit-id>}` inserted after its `\chapter` (skipped and reported if the
`\chapter` spans lines or the label exists). The skill stays for triage of the findings and calls the
command instead of doing the steps by hand.

**Job runner.** `assemble` gets its own job kind, so a sync does not block it, with Stop. The busy message
no longer names only sync and enrich.

**Read.** Show menu (entire book, preface, parts, chapters, appendices, with page ranges); format tabs PDF,
LaTeX, Markdown, Word. PDF is cut from the book. LaTeX is the chapter fragment (entire book: `book.tex`,
view only). Markdown and Word per chapter are the standalone render with the chapter's own reference list,
labelled so. Word is download only. A stale banner links to Assemble.

**Links.** All carry-to-stage buttons go through one `bookStageUrl(stage)` helper, so the redesign changes
one function.

## Order and slices

1. **PATCH issue:** duplicate-label finding in `registry check`.
2. **Carry into book chapters** (first, as the owner asked): S1 eligibility, picker, Book panel with state
   and "Left for you"; S2 registry and `spec align` deltas, add-to-spec; S3 label renaming.
3. **Book screen redesign:** S1 Outline stage and spec edit route; S2 Chapters table and bulk accept;
   S3 `draft book assemble`, job kind, Assemble page; S4 Read page.

## Left open

- Full-book Word and Markdown: filed as #1516. Needs a pandoc pass over all chapters with one reference
  list, not yet tried. D1 shows those tabs for chapters only until then.

## Left to the builder

- Exact tag and wording of the new registry finding; the shape of `assemble-status.json`; how the page
  re-attaches to a running job after a reload; how an unchanged chapter's Markdown and Word are skipped on a re-assembly.
