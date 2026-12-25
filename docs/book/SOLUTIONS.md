# 🧩 Exercises and solutions: one policy for the whole book

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

For a textbook whose chapters carry exercises, especially one written by
several people. How to write an exercise or a solution is in
[the textbook chapter guide](../WRITE-A-TEXTBOOK-CHAPTER.md).

## 🧭 The policy line

One line under the book's `#` title in `spec.md`, beside `- author:`,
says where the book prints its solutions:

```markdown
# Composable Twins

- author: Prasad Talasila
- solutions: back-matter
```

| Value | A chapter's `### Solutions and hints` | Where it prints |
| --- | --- | --- |
| `chapter-end` | expected in every chapter with `## Exercises` | in the chapter, under its exercises |
| `back-matter` | expected in every chapter with `## Exercises` | moved into one back-matter page, chapter by chapter |
| `none` | optional | nowhere: it is left out of the book |
| no line | as for `back-matter`, the default | as for `back-matter` |

A `- solutions:` line in a chapter's brief belongs to that brief, not to
the book. `spec init` writes `back-matter` and the page it needs, and
`spec show` prints the policy.

## ✍ Where a chapter writes its solutions

Always in one place, whatever the policy: a `### Solutions and hints`
subsection directly under the chapter's `## Exercises`.

```markdown
## Exercises

**Exercise 1 (Objective 2, easy).** ...

**Exercise 2 (Objective 3, medium).** ...

### Solutions and hints

**Exercise 1.** ...

**Exercise 2.** Hint: start from the update rule in the worked example.
```

The subsection runs to the next heading of the same or a higher level,
except that a further `### Solutions ...` or `### Hints ...` heading
joins it. A chapter with more than one Exercises section gives each its
own subsection: assembly moves or leaves out all of them together, in
order, and `registry check` names an Exercises section that has none. It
counts only inside the exercises of a textbook chapter: a Markdown unit
whose dossier says `- genre: textbook-chapter`. A heading such as
`## Solutions to the scaling problem` elsewhere, or in a survey or
thesis chapter, is ordinary prose and always prints.

The policy changes only what assembly does with the subsection. When the
book changes its policy, no chapter is rewritten.

## 📚 Solutions in the back matter

`back-matter`, stated or by default, needs one more
[generated page](BACK-MATTER.md#-generated-pages), `{#solutions}`: a `###`
chapter of `{#back}`, **directly before** `{#index}`, or last when the
book has no index. The heading text is yours:

```markdown
### List of Tables {#tables}

### Solutions to selected exercises {#solutions}

### Index {#index}
```

The page prints one section per chapter that has solutions, in outline
order, each headed by the chapter's number and title.

Two commands make the page, and the assembler runs both on every
assembly:

```bash
chitragupta draft registry build content/drafts/<book> \
    --solutions content/rendered/<book>/solutions.tex
chitragupta draft render content/drafts/<book>/<unit>.md \
    --format tex --fragment --omit-solutions
```

`render` writes two files: the chapter without its solutions as
`<unit>.tex`, and the solutions alone as `<unit>.solutions.tex` beside it.
It splits them after every marker is resolved, so a solution that points
at a figure, table or equation in its chapter prints the same number as
the chapter's text. `solutions.tex` holds the headings and an `\input` of
each chapter's file.

No page the book inputs goes stale. When no chapter has solutions,
`registry build` removes last run's `solutions.tex` and the page is left
out. A chapter that no longer has any loses its `<unit>.solutions.tex`
the next time it is rendered.

**A citekey inside a solutions subsection stops the build** (exit 1, no
page written). The citation gate reads `book.tex`, not the pages it
inputs, so moved text must not cite. Move the citation into the exercise,
or out of the solution, through `draft-reviser`.

## 🚦 What `spec` refuses, and what `registry check` reports

`spec show`, `spec sign` and `spec status` refuse an outline whose
policy and pages disagree:

- a `- solutions:` value other than `chapter-end`, `back-matter` or
  `none`;
- `back-matter`, stated or by default, with no `{#solutions}` page;
- a `{#solutions}` page under `chapter-end` or `none`;
- `{#solutions}` anywhere but a section-less `###` chapter of `{#back}`
  directly before `{#index}` (last in `{#back}` without an index).

`registry check` reads every accepted textbook chapter outside the front
and back matter and reports, as `[apparatus]` findings:

- a chapter with no learning objectives, no summary, or no exercises,
  so that every chapter of a book by several authors has the same parts;
- under `chapter-end` or `back-matter`, a chapter with `## Exercises`
  and no `### Solutions and hints`.

A heading outside a code block counts if its text starts with the right
words, in any case:

- `Learning Objectives` or `Objectives`, or a line that starts
  `**Learning Objectives` in Before You Start;
- `Summary`, which includes `Summary and where to go next`;
- `Exercises`;
- `Solutions` or `Hints`.

Like every registry finding, these exit 0 and block nothing
([why](DESIGN-NOTES.md#-why-registry-check-exits-0-when-the-two-status-commands-do-not)).

## ↩ A book outlined before this

An outline written before the policy existed has no `- solutions:` line
and no `{#solutions}` page, so `spec show`, `spec sign`, `spec status`
and every `unit` command refuse it until you choose. Add one of:

- `### Solutions to selected exercises {#solutions}` under `{#back}`,
  directly before `{#index}`, to collect the solutions at the back;
- `- solutions: chapter-end` under the title, to keep them where they
  were;
- `- solutions: none`, for a book with no exercises, or one that prints
  no solutions.

Then re-sign the outline
([changing the outline](CHANGING-THE-OUTLINE.md)). The policy line and
the page sit outside every chapter you wrote, so no accepted unit
changes.

Next: [build the registries](REGISTRIES.md).
