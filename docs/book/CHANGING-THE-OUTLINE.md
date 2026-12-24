# 🔁 Changing the outline after sign-off

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

For a book that has outgrown its signed outline: a chapter to add, drop,
split or move. A change to a chapter's prose is `draft-reviser`'s job and
needs none of this.

**The book is the outline.** Every assembly writes `book.tex` afresh from
the signed outline and the units accepted under it, and prints nothing
else.

## 🧭 The loop

1. **Edit `spec.md`.** Add, remove, rename or move entries.
2. **See what moved.** Here `ch-cost`'s brief is reworded and `ch-sync`
   removed:

   ```bash
   chitragupta draft spec status content/drafts/twins
   ```

   ```text
   content/specs/twins/spec.md: Composable Twins
     2 parts, 3 chapters, 4 sections
     changed since sign-off: approved at f4e651439a8d, now 0e7d2ca16875.
     chapters changed: ch-cost
     chapters no longer in the outline: ch-sync
   ```

   Until you re-sign, the assembler refuses to build.
3. **Re-sign.** `chitragupta draft spec sign content/drafts/twins`.
   Accepted units in the chapters you left alone stay accepted.
4. **Write and accept what is new or changed** ([steps 3b and 4](CHAPTERS.md)).
   `spec align` lists each chapter whose headings no longer match its
   sections.
5. **Reassemble** ([steps 6 and 7](ASSEMBLE.md)).

## ✂ What each change does

| You | The next build |
| --- | --- |
| add a chapter | includes it once accepted; until then `unit status` shows it `unwritten` and the assembly stops at its first step |
| remove a chapter (or the preface, or a whole part) | leaves it out: no `\input`, no table-of-contents line, nothing in the registries |
| edit a chapter's own brief, or reword its heading | includes it once re-accepted; until then it is `stale: inputs changed`. Every `\cref` still resolves, because they follow the id |
| move a chapter to another part | the same, because the id of the part above a unit is one of its inputs; `unit accept` refuses it until you re-sign |
| reword a part's heading, or edit its brief | prints the new title; no chapter goes stale, but `unit accept` refuses that part's chapters until you re-sign |
| add, drop, move or retitle a **section** of a chapter | the assembly stops: the chapter is `stale: inputs changed` until its headings match, as `spec align` reports, and it is re-accepted |
| edit a section's brief | includes the chapter, still `accepted` |
| add or drop a back-matter page | prints or leaves out that page ([back matter](BACK-MATTER.md)) |
| change the `- author:` line | prints the new name on the title and copyright pages; no chapter is affected |

## 🗂 What a removal leaves behind

Removing an entry deletes nothing. `unit status` lists an accepted unit
that lost its entry below its summary, and `--json` carries the ids under
`"orphaned"`; neither counts towards the exit code:

```text
  accepted, but no longer in the outline: ch-sync (records and prose are left on disk)
```

What is left is yours to keep or delete:

| File | What it is |
| --- | --- |
| `content/drafts/twins/ch-sync.md` | the prose you wrote |
| `content/dossiers/twins/ch-sync/` | its dossier, if it has one |
| `content/specs/twins/units/ch-sync.json` | the record that you accepted it |
| `content/rendered/twins/ch-sync.tex`, `formats/ch-sync.md` and `.docx` | its last conversions, no longer part of the book |

Put the entry back with the same id, in the same part, with the same
title and brief, and the record applies again: if the prose is unchanged
too, the unit is `accepted`.

## 🧩 A chapter with no sections

A chapter with no `####` lines is a unit by itself, written as
`<chapter-id>.md`. Give it two or more sections later, or one with a
different title, and it is still the same unit and file, but `spec align`
now compares its headings with them
([why](DESIGN-NOTES.md#-why-a-chapter-is-the-authored-document)).

Adding exactly **one** section with the chapter's own title makes the
*section* the unit, written as `<section-id>.md`, and the chapter's old
record is then listed as no longer in the outline. That is the
[retrofitted](RETROFIT.md) shape; unless you are retrofitting, give the
section its own title.
