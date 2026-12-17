---
name: book-assembler-opencode
description: Assembles accepted, gate-passed units into one LaTeX book -- front matter, parts, chapters, back matter -- from the outline `python -m chitragupta.draft spec` holds and the acceptance records `python -m chitragupta.draft unit` wrote. Triggers when the user asks to assemble, build, compose or "put together" a book from units already drafted, or asks for the whole book as one LaTeX document. Writes no prose of its own and drafts no unit -- a missing or unaccepted unit is the relevant genre skill's job, and this skill stops and says which. Runs `python -m chitragupta.draft registry check` and reports every finding before composing, runs `python -m chitragupta.draft gate` on what it composed, and stops at the second of the book track's two human sign-offs rather than declaring a book finished. Never fabricates a citekey and never edits a unit's prose.
tags: [book, latex, assembly, composition]
---

# book-assembler-opencode

Assembles accepted, gate-passed units into one LaTeX book: the last step
of the book track (`docs/WRITE-A-BOOK.md`), deterministic composition
plus a human sign-off, and not a drafting genre. The composition is code:
`python -m chitragupta.draft book assemble` runs it, and this skill runs
that command, reads what it reports, and sends each finding to whoever
owns it. Paths in this skill are from the project root, not from this
skill's own folder.

**It writes no prose.** The command authors only the book document -- a
preamble, the structure, and one `\input` per unit -- and its Markdown
twin. This skill authors nothing. It never fabricates a citekey and never
edits a unit's prose, a fragment or `book.tex`: every citekey in the book
is one a unit already carried through the gate, every change of wording
goes to the unit that owns it, and the command regenerates what it wrote
on every run. It stops at the second of the book track's two human
sign-offs rather than declaring a book finished: it presents what the
command built and leaves that verdict to the user.

Before step 1, read `.claude/skills-common/references/book-steps.md` §1
and §2: what the spec and the acceptance records are, and what each
sign-off covers.

## What this skill is not

| Situation | Action |
| --- | --- |
| A unit named in the outline has no prose | Stop. Say which. Drafting it is `thesis-chapter-writer-opencode`'s job (or another genre's; a preface is the author's), not this skill's |
| A unit exists but nobody accepted it | Stop. `python -m chitragupta.draft unit accept` is a human's call, made per unit |
| The user wants a unit's wording changed | `draft-reviser-opencode`. Never edit a unit while assembling it |
| The outline itself is wrong | `python -m chitragupta.draft spec` and a fresh sign-off. Never rewrite an outline here |
| The user wants one chapter, not a book | The relevant genre skill. This skill composes what exists; it does not write |

## What the command does

Ten steps, each reported as it ends; a step that *stops* ends the run,
the rest report and go on:

1. the outline is signed, every unit is accepted, and the book has an
   author (stops);
2. `registry check`, every finding printed (reports);
3. `registry build`, with the glossary, symbols, index terms and
   solutions pages the outline has (stops);
4. each unit as a fragment, refusing a table, figure or equation id two
   units share (stops);
5. `book.tex` and `book.md` from the outline (stops);
6. `draft gate` on `book.tex` (stops);
7. the PDF by `lualatex` and `bibtexu`, with the index, and the check
   that every citation reached the bibliography (stops);
8. one PDF per chapter, appendix and preface (reports);
9. each chapter's Markdown and Word (reports);
10. the style check and the verbatim scan, only with `--style` and
    `--verbatim` (reports).

## Conventions as data

The composition is one table, from the outline
(`content/specs/<book>/spec.md`) to `book.tex`, and the command follows
it. Before the first run, read
`.claude/skills/book-assembler/references/latex-conventions.md` §1 and
§3: the table, and where the command puts front matter, appendices and
back matter. Its other sections are read when a finding below sends you
to one: `.claude/skills/book-assembler/references/latex-conventions.md`
§2, §4, §5, §6, §7, §8 and §9. A character the fonts do not have is
fixed by the author, in the book's `preamble.tex` or in the unit through
`draft-reviser-opencode`, never by this skill.

## Process

1. **Run the assembly.** Two commands cost nothing and say what it will
   meet; run them first so a stop can be named before it happens:

   ```bash
   python -m chitragupta.draft spec status content/drafts/<book>
   python -m chitragupta.draft unit status content/drafts/<book>
   ```

   Then the command, which takes minutes with a PDF and prompts the user
   to approve it, since it writes the book's rendered folder:

   ```bash
   python -m chitragupta.draft book assemble content/drafts/<book>
   ```

   Add `--no-pdf` when the user does not want the PDF, `--author "<name>"`
   only when the user gave a name for this build, and `--style` and
   `--verbatim` only when the user asked for those scans. Never invent an
   author: the outline's `- author:` line is the book's author, and the
   command stops without one. It prints each step as it ends, `[3/10]` and
   so on. Done when it exits: 0 and a last line `Assembled.`, or 1 and a
   `Stopped at step N` line, or a one-line refusal for an outline that does
   not parse.

2. **Triage a stop.** A `Stopped at step N` line names the step, and
   the lines under that step in the output say why. Stop there, say which,
   and route it; fix nothing here, and run the command again once the
   owner has. Read `.claude/skills-common/references/book-steps.md` §3, §4
   and §5, for what steps 2 to 6 are for:

   | Stopped at | Whose it is |
   | --- | --- |
   | step 1, the outline | The user signs it, `python -m chitragupta.draft spec sign`, or names an author in it |
   | step 1, a chapter | A unit with no prose is a genre skill's job; one nobody accepted, or that changed after it was accepted, is the user's `unit accept` |
   | step 3 | A glossary, notation or solutions row that cannot print: `draft-reviser-opencode` on that unit; read §8 of the conventions. An index problem is the author's, in `index.toml`: §9 |
   | step 4 | An id two units share: `draft-reviser-opencode` renames it in all but one. A missing `pandoc` is `chitragupta install os-deps` |
   | step 5 | The title page, copyright page and `preamble.tex`: §4 of the conventions |
   | step 6 | A `FAIL` is a failing test: correct the reference or take the claim out through `draft-reviser-opencode`. Never invent or alter a citekey |
   | step 7 | A citation that did not reach the bibliography: §5. A LaTeX error: §7, and §2 or §6 when the log names numbering or a preamble line. A character no font has: the author chooses, in `preamble.tex` or in the unit through `draft-reviser-opencode`, never here |

3. **Report every finding, in full.** Print what the command printed, not
   a summary of it: step 2's findings and its coverage line (`check` exits
   0 whatever it finds, which is why they must be seen), the LaTeX
   warnings and each `chitragupta float page:` line step 7 reported as
   findings about a figure, never a failed build (the fix is a shorter
   figure through `figure-drawer-opencode`), every chapter step 5 or 8 left out,
   and what step 9 could not render. The review aids' results, with
   `--style` and `--verbatim`, go in one table; read
   `.claude/skills-common/references/prose-check.md` and
   `.claude/skills-common/references/verbatim-scan.md` when they ran. Acting
   on a finding is `draft-reviser-opencode`'s copy-edit mode, or `agenda-reviser-opencode`
   for one verbatim finding at a time, in the unit that owns the wording,
   and only if the user asks. Without TeX Live, say so plainly: the
   `.tex` is the deliverable either way.

4. **Stop at the sign-off.** This is the second of the two human gates,
   and there is no command for it. Read
   `.claude/skills-common/references/book-steps.md` §2 again, then
   present what it says: how many units, which the registries could not
   read, every finding from step 3, and what the gate and the two review
   aids said, from the last run:

   ```bash
   python -m chitragupta.draft book status content/drafts/<book>
   python -m chitragupta.draft tokens mark content/rendered/<book>/book.tex --skill book-assembler
   ```

   The second line records what this session spent on the book: run each
   line as its own command, the second straight after the first. Then
   stop.

   **Do not say the book is finished.** Nothing here has read the
   argument; that judgement is the user's, deliberately. Done when the
   user has the book and you have stopped.

## Sources

The front matter, appendices and back matter follow BCcampus's
*Self-Publishing Guide*, "Textbook Outline" (CC BY 4.0). The citation
and what it supplies are in
[`docs/INSPIRATION.md`](../../../docs/INSPIRATION.md#-the-writing-standards-sources).
