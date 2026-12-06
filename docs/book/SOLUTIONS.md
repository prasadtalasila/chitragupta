# 🧩 Exercises and solutions: one policy for the whole book

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

**Written for** an author of a textbook whose chapters carry exercises,
especially one written by several people. **Assumed:** a working
outline ([step 1](OUTLINE.md)) and chapters written with
`textbook-chapter-writer`. **Not covered here:** how to write an
exercise or a solution; that is
[the textbook chapter guide](../WRITE-A-TEXTBOOK-CHAPTER.md).

## 🧭 The policy line

One line under the book's `#` title in `spec.md`, beside `- author:`,
says where the book prints its solutions:

```markdown
# Composable Twins

- author: Prasad Talasila
- solutions: back-matter
- reader: who this book is for, and what they already know
- scope: what it covers, and what it deliberately leaves out
```

| Value | A chapter's `### Solutions and hints` | Where it prints |
| --- | --- | --- |
| `chapter-end` | required in every chapter with `## Exercises` | in the chapter, under its exercises |
| `back-matter` | required in every chapter with `## Exercises` | moved into one back-matter page, chapter by chapter |
| `none` | optional | nowhere: it is left out of the book |
| no line | as for `back-matter`, the default | as for `back-matter` |

The line is read only from the lines under the title: a `- solutions:`
line in a chapter brief is about that chapter's brief, not the book.
`spec init` writes `- solutions: back-matter` and the page it needs
(below), so a new outline starts with the default spelled out;
`spec show` prints the policy under the title.

## ✍ Where a chapter writes its solutions

Always in the same place, whatever the policy: a `### Solutions and
hints` subsection directly under the chapter's `## Exercises`.

```markdown
## Exercises

**Exercise 1 (Objective 2, easy).** ...

**Exercise 2 (Objective 3, medium).** ...

### Solutions and hints

**Exercise 1.** ...

**Exercise 2.** Hint: start from the update rule in the worked example.
```

The subsection runs to the next heading of the same or a higher level.
Only a heading inside `## Exercises` of a textbook chapter (a unit whose
dossier says `- genre: textbook-chapter`) counts: a heading such as
`## Solutions to the scaling problem` elsewhere, or in a survey or
thesis chapter, is ordinary prose and always prints.
The policy changes only what assembly does with it, so a chapter never
has to be rewritten when the book changes its mind: the source stays
the same, and only the printed book differs.

## 📚 Solutions in the back matter

With `back-matter`, stated or by default, the outline needs one more
generated page, `{#solutions}`, as a `###` chapter of `{#back}`,
**directly before** `{#index}` (or last in `{#back}` when the book has
no index). `spec init` writes it there:

```markdown
## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}

### Solutions to selected exercises {#solutions}

### Index {#index}
```

The heading text is yours; the id is what the assembler reads. Like the
other [generated pages](BACK-MATTER.md#-generated-pages), it has no
file, no unit and no sections. It prints one section per chapter that
has solutions, in outline order, each headed by that chapter's number
and title, and each chapter's own copy is left out of its pages.

Two commands make it, both run on every assembly:

```bash
chitragupta draft registry build content/drafts/<book> \
    --solutions content/rendered/<book>/solutions.tex
chitragupta draft render content/drafts/<book>/<unit>.md \
    --format tex --fragment --omit-solutions
```

`render` converts the whole chapter once, then writes it twice: the
chapter without its solutions as `<unit>.tex`, and the solutions alone
as `<unit>.solutions.tex` beside it. Because the split comes after every
marker is resolved, a solution that points at a figure, a table or an
equation anywhere in its chapter prints the same "Figure 3.2",
"Table 3.1" or "Equation 3.4" the chapter's own text does, numbered by
LaTeX against the one label in the book. `solutions.tex` itself holds
only the headings and an `\input` of each chapter's file.

No page the book inputs goes stale. If no chapter has solutions, `registry build`
writes no page and removes last run's `solutions.tex`, and the
assembler leaves the page out; a chapter that no longer has solutions
loses its `<unit>.solutions.tex` the next time it is rendered. The
Glossary and the List of Symbols are removed the same way when they
have nothing to show. A policy change away from `back-matter` leaves
the old files on disk, unread: the outline no longer has the page that
inputs them. **A citekey inside a solutions subsection stops the
build** (exit 1, no page written), as one in a glossary definition
does: the citation gate reads `book.tex`, not the pages it inputs, so
moved text must not cite. Move the citation into the exercise, or out
of the solution, through `draft-reviser`.

## 🚦 What `spec` refuses, and what `registry check` reports

`spec show`, `spec sign` and `spec status` refuse an outline whose
policy and pages disagree, with every problem named at once:

- a `- solutions:` value other than `chapter-end`, `back-matter` or
  `none`;
- `back-matter`, stated or by default, with no `{#solutions}` page;
- a `{#solutions}` page under `chapter-end` or `none`;
- `{#solutions}` anywhere but a section-less `###` chapter of `{#back}`
  directly before `{#index}` (last in `{#back}` without an index).

`registry check` reads every accepted textbook chapter (a unit whose
dossier says `- genre: textbook-chapter`, outside the front and back
matter) and reports, as `[apparatus]` findings:

- a chapter with no learning objectives, no summary, or no exercises,
  so a book by several authors does not print one chapter without the
  apparatus the others have;
- under `chapter-end` or `back-matter`, a chapter with `## Exercises`
  and no `### Solutions and hints`.

A heading counts if its text starts with the right words, in any case:
`Learning Objectives` (or `**Learning Objectives**` in Before You
Start), `Summary` (`Summary and where to go next` included), `Exercises`,
and `Solutions` or `Hints`. A heading inside a fenced code block does
not count. Like every registry finding, these exit 0 and block nothing
([why](DESIGN-NOTES.md#-why-registry-check-exits-0-when-the-two-status-commands-do-not)).

## ↩ A book outlined before this

An outline with no `- solutions:` line is `back-matter` by default, so
one written before the policy existed, with no `{#solutions}` page, no
longer parses: `spec show`, `spec sign`, `spec status` and every `unit`
command refuse it until you choose. Add one of:

- `### Solutions to selected exercises {#solutions}` under `{#back}`,
  directly before `{#index}`, to collect the solutions at the back;
- `- solutions: chapter-end` under the title, to keep them where they
  were;
- `- solutions: none`, for a book with no exercises, or one that prints
  no solutions.

Then re-sign the outline
([changing the outline](CHANGING-THE-OUTLINE.md)). The policy line and
the page sit outside every chapter, so no chapter's approval is
affected.

Next: [build the registries](REGISTRIES.md).
