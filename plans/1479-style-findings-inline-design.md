# #1479 Style findings beside the draft: fix and dismiss in the webapp and the CLI

Issue: #1479. Wireframes: branch `issue-assets/webapp-layout`,
`wireframes/proposals/style-findings-in-context/`.

## Intent

`draft style` finds things an author settles in seconds ("obviously",
"is comprised of"), but today both surfaces make them slow to act on. The
webapp underlines whole lines and lists `Line N · rule: message` under the
editor, the CLI only reports, Vale's own fixes are thrown away, and the
only way to set a finding aside is `style_exceptions.toml`, which silences
a term in every draft. The goal: each finding sits next to its words and
the author resolves it there, with every action in both the webapp and the
CLI over one core.

## Goals

- Every occurrence carries its exact span (line, start column, end column)
  and, where the rule has a Vale action, the edit that fixes it.
- Stable ids: a **group** id per (rule, matched words) and an **occurrence**
  id per place it appears. The same finding has the same id in the webapp
  and the CLI, and across runs while its sentence is unchanged.
- Webapp Edit view: exact-span underlines coloured by severity, one margin
  card per occurrence, Fix / Edit here / Dismiss, filter chips (All,
  Errors, Warnings, Suggestions, Dismissed; 20 vendored rules are
  `level: error`).
- CLI: `draft style` lists groups with their occurrence ids;
  `draft style fix`, `draft style dismiss`, `draft style restore`,
  and `--dismissed`.
- Per-sentence dismissal in the draft's dossier, returning when the
  sentence changes. `review agenda` skips dismissed occurrences.

## Non-goals

- **"Ask agent" on a card.** Out of this issue; to be filed separately
  (it needs its own agent-session wiring).
- Changing `style_exceptions.toml` (project-wide exceptions stay as they are).
- Fixes for rules with no Vale action, and for Vale's `edit` action (2
  rules, regex rewrites): those get "Edit here" only.
- Any new gate. `draft style` stays advisory and exits 0.

## Anti-goals

- A fix that touches a citekey, or that applies to text that no longer
  says what the finding matched.
- Style logic in the browser (owner's webapp rule: the core computes, the
  page displays). The webapp only splices an edit the core described.
- Dismissing a term everywhere by accident: a dismissal is one occurrence
  in one sentence.

## Decisions already made (owner)

1. **Dismissal is per sentence (option A)**, kept in the draft's dossier,
   with an optional reason; it comes back if that sentence changes.
2. **CLI parity** for every action.
3. **Grouping (option B):** the CLI keeps today's grouped list (one line
   per rule + matched words, with a count), each group listing its
   occurrence ids. The webapp shows one card per occurrence. `fix
   <group-id>` fixes every fixable occurrence in the group; `fix
   <occurrence-id>` fixes one.
4. **A fix in the webapp changes the editor text only.** Fix several, save
   once: one gate run, and at most one snapshot (the existing save takes
   one only when the bytes on disk are not the ones it last saved). A
   fixed card greys out ("fixed, save to re-check") until the post-save
   style run replaces it.
5. **Approach A:** the core attaches the exact edit to each occurrence.
   The CLI applies it to the file; the webapp splices it into its buffer.

## Approaches considered

- **A. Core attaches the edit to each occurrence (chosen).** One source of
  truth for what a fix is, no style logic in the browser, the CLI and the
  webapp apply the same data. Cost: a slightly larger payload.
- B. Webapp asks the server to fix its unsaved text per click. A round
  trip per click, and offsets must be re-matched against text the author
  has since edited.
- C. Every fix writes the file. Simplest, but contradicts decision 4.

## Design

### Core data (`chitragupta/core/draft/style_check.py` and friends)

`collapse()` today keeps one finding per (rule, match) with the first line
and a count. It keeps doing that, and each group gains:

- `id`: group id, 7 hex chars of sha256 over `rule \x00 match`.
- `occurrences`: every place it appears, in draft order, each with
  - `id`: `<group-id>.<4 hex>`, the 4 hex from sha256 over the normalised
    sentence containing the span plus the occurrence's index among the
    group's matches in that sentence;
  - `line`, `column`, `end_column` (Vale's `Span`, 1-based, inclusive);
  - `fix` (optional): `{"kind": "replace", "replacements": [...]}` or
    `{"kind": "remove"}`, from Vale's `Action` (`replace` with its
    `Params`, `remove`). Absent for `edit`, `suggest` and no action;
  - `dismissed` (optional): `{"reason": str | null, "date": "YYYY-MM-DD"}`.
- `count` stays the number of occurrences that are **not** dismissed, and
  a new `dismissed` gives how many are. Existing readers of `count` keep
  working.

Python-side checks (acronym drift, the profile findings, the block
checks) already produce findings without Vale. Several can emit the same
(rule, match) at different lines, so they are merged into groups by
(rule, match) like Vale's, each finding becoming one occurrence with its
`line`, no columns and no fix; `count` for those rules becomes the merged
count. A line-level occurrence's "sentence" for its id is its whole line,
normalised; a line of 0 hashes the empty string. Their cards are
line-level.

**Fix text (my call).** A replacement keeps the match's initial capital
("Utilize" becomes "Use"). A removal also removes one adjacent space, and
capitalises the next word when the removed text began a sentence. Stray
punctuation (the comma after a removed "Obviously,") is left for the
author; the post-save style run shows the sentence as it now reads.

**Fix and `repair` (my call, check it).** `with_repair` marks some
findings `repair="review"`: every vendored rule, including three with
`replace` actions (`proselint.Nonwords`, `proselint.Needless`,
`Microsoft.Wordiness`), and dialect findings the author did not declare.
One occurrence fixed by a person (a card's Fix, or `fix <occurrence-id>`)
is allowed for any finding with a fix: the person is the reviewer. A
**group** fix applies only to `repair="edit"` groups; for a `review` group
it refuses and lists the occurrence ids to fix one by one.

Sentence normalisation: the sentence is found in the draft's own text
(not Vale's blanked `.tex` text) by scanning from the span to the nearest
sentence end (`.`, `?`, `!` followed by whitespace, or a blank line) on
each side; whitespace runs collapse to one space and case is folded. An
edit elsewhere in the paragraph does not change the id; an edit inside the
sentence does.

The JSON schema (`assets/schemas/`) and the generated front-end types
(#1276) follow the new fields.

### Dismissals (`dossier/style-dismissed.md`)

A new dossier file, `STYLE_DISMISSED_MD` in `dossier/__init__.py`, kept
**out of** `FILES` (as `STYLE_MD` and `PAPER_MD` are) so `dossier init`
does not write it and `dossier status` never reports it missing. It is in
the same human-readable style: a Markdown table with one row per
dismissal: occurrence id, rule, matched words, the sentence's first 80
characters, reason, date. Reading it is by occurrence id. A row whose id no
longer occurs stays in the file (the finding came back as a new id) and
`--dismissed` marks it "no longer in the draft". `restore <id>` deletes a
row. Dismissing writes only this file: no snapshot, since it changes no
draft text and is undone by `restore`. Snapshots already copy the whole
dossier (#1471), so a snapshot carries the dismissals of its moment and a
rollback restores them; that is intended.

A draft without a dossier (rare) cannot record a dismissal; `dismiss`
refuses and says so.

### CLI

- `draft style <draft>...` as today, with the group id on each group line
  and its occurrence ids beneath it (`line 12  3fa9c21.a7b2`, several to a
  row is fine). Dismissed occurrences are left out, and the group header
  says "(2 dismissed)". `--dismissed` lists only the dismissed ones, with
  their reason and date. `--json` carries everything.
- `draft style fix <draft> <id> [--with TEXT]`: re-runs the check, finds
  the id, takes a snapshot (a CLI kind, e.g. `style-fix`), applies the
  edit(s) atomically, re-runs the gate and prints what changed. A group id
  fixes every occurrence with exactly one replacement or a removal;
  occurrences with several replacements need `--with`, or are skipped and
  named. It refuses an id with no fix, an id not found, and any edit whose
  range overlaps a citation (`\cite...{}` / `[@...]`).
- `draft style dismiss <draft> <occurrence-id> [--reason TEXT]` and
  `draft style restore <draft> <occurrence-id>`.
- The verbs are dispatched on the first word (`fix`, `dismiss`,
  `restore`), as `draft style-notes show` does; a draft path never
  starts with those words under `content/`.
- Each new verb gets its terminal-policy row (#1332): `fix` and `dismiss`
  and `restore` are writes.

### Webapp

- `GET /api/draft/style` is unchanged in shape apart from the new fields.
- New `POST /api/draft/style/dismiss` and `/restore`, over the same core
  functions as the CLI. No fix route: the webapp applies the core's edit
  to its buffer and saves through the existing save, which snapshots and
  re-runs the gate.
- `DraftEditor.vue` and `codemirror.ts`: a CodeMirror decoration
  underlines each occurrence's exact span by severity (line-level for
  occurrences without columns). Cards sit in a right-hand margin level
  with their line; at narrow widths they fall below the editor as a
  list. Each card shows severity, the rule's short name, the line and the
  message, and:
  - **Fix**: "Delete '…'" or "Replace with '…'" (one button per
    replacement). It applies the edit as a CodeMirror transaction. Card
    positions map through every later change; if the author has edited
    inside the span, so it no longer reads as the match, Fix is disabled.
  - **Edit here**: selects the span (or the line) and focuses the editor.
  - **Dismiss**: opens a small reason field, then posts the dismissal.
  - Dismissed cards appear only under the Dismissed chip, each with
    **Restore**.
- Offsets: Vale's columns count characters (code points); the editor
  counts UTF-16 units. The conversion is per line and is the builder's to
  place, but it must be right for astral characters.

### Agenda

`review agenda`'s `prose_items` skips occurrences that are dismissed, and
emits no item for a group whose every occurrence is dismissed. Its item id
stays as today (rule + match). The item's `detail` gains the live
occurrences (id and line), and the summary's count is the live count, so
`agenda-reviser` edits only those places; the schema
(`agenda.schema.json`) follows, and the agenda-reviser skill gets one line
saying an item's places are its listed occurrences.

### Docs

The CLI reference for `draft style`, the webapp help page for the Edit
view, and `docs/WRITING-STANDARDS.md` §9 where it says how a finding is
set aside. No WRITE-A-* guide changes.

## Left to the builder

- Splitting new code into modules (e.g. `style_ids.py`, `style_fix.py`,
  `style_dismissed.py`) to keep files within the code standards.
- Exact CLI text layout, card styling, and the snapshot label.
- How the margin aligns cards that collide on nearby lines.

## Release

One MINOR bump for #1479, on its one PR. A release only on the owner's
say-so.
