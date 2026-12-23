# 📐 Plan the outline

**Webapp twin:** [Write a book in the webapp](../web/WRITING-A-BOOK.md).

Status: **tutorial**, step 1 of [Write a book](../WRITE-A-BOOK.md).

You need a synced corpus
([before you start](../WRITE-A-BOOK.md#-before-you-start)). Writing the
chapters is [step 3](CHAPTERS.md).

## ▶ Step 1: write the outline

```bash
chitragupta draft spec init content/drafts/twins --title "Composable Twins" --author "Prasad Talasila"
```

```text
Wrote content/specs/twins/spec.md. Edit it, then approve it with `python -m chitragupta.draft spec sign content/drafts/twins`.
Wrote content/drafts/twins/preface.md: the preface is yours to write.
Wrote content/specs/twins/copyright.tex: the copyright page is yours to edit.
Wrote content/specs/twins/index.toml: the index's exceptions are yours to edit.
```

A book that already has a `spec.md` is refused, and none of the other
three is ever overwritten. All four files are yours:

| File | What it is |
| --- | --- |
| `content/specs/twins/spec.md` | the outline skeleton, with [front and back matter](#-front-matter-appendices-and-back-matter) in it |
| `content/drafts/twins/preface.md` | a preface template ([front matter](FRONT-MATTER.md)) |
| `content/specs/twins/copyright.tex` | the copyright page ([front matter](FRONT-MATTER.md#-the-copyright-page)) |
| `content/specs/twins/index.toml` | what the index cannot learn from the glossary ([the index](BOOK-INDEX.md#-indextoml)) |

Two lines under the title set the whole book:

- `- author:` is the name on the title and copyright pages. `--author`
  writes it; without the option, add the line by hand. A book with no
  author does not assemble unless you name one for that build.
- `- solutions:` says where the exercises' solutions print:
  `back-matter` (what `spec init` writes), `chapter-end` or `none`
  ([exercises and solutions](SOLUTIONS.md)). A book with no exercises
  sets `none` and deletes the Solutions page.

Edit the outline into the book you mean to write. It has four heading
levels and no more:

| Markdown | Is | Generates |
| --- | --- | --- |
| `# Title` | the book | nothing |
| `## Part {#part-i}` | a part | nothing |
| `### Chapter {#ch-1}` | a **chapter** | one authored document, and what `unit accept` records |
| `#### Section {#sec-1}` | a section | one heading inside that document, never a file |

Give a part or a chapter no number in its title, since LaTeX numbers
both in the PDF. The assembly drops a leading `Part I:` from the outline's
title, and a leading `Chapter 1:` from a Markdown chapter's own.

The sub-headings an author writes below a section are theirs, not the
outline's. [Why a chapter is the document](DESIGN-NOTES.md#-why-a-chapter-is-the-authored-document).

Text beneath a heading is its **brief**: what it must establish, and
what it leaves to another. Text under the title, before the first part,
is a note for whoever opens the file, and is never handed to a
generator.

Every part, chapter and section needs an explicit `{#id}`, and no two
may share one ([why](DESIGN-NOTES.md#-why-an-id-is-required-on-every-heading)).
An id becomes a filename, so it follows the rule a citekey does: no
`/ \ : * ? " < > |`, no control character, not `.` or `..`, and not a
name Windows reserves. An id that breaks it is reported, never rewritten.

This `spec.md` shows all four levels, the briefs and the two settings.
The sample output in steps 1 to 4 is what the commands print for it,
grounded in the sample project's corpus:

```markdown
# Composable Twins {#book}

- author: Prasad Talasila
- solutions: none

This outline is signed before any prose is generated. Text up here is
the preamble: it belongs to no heading, is never handed to a generator,
and exists for whoever opens the file next. Audience: practising
engineers who have built one twin and are now asked for five.

## Part I: Foundations {#part-i}

### What a twin is, and is not {#ch-what}

Establish the vocabulary the rest of the book leans on, and settle the
twin/shadow distinction early -- later chapters assume it. Must not
drift into architecture; that is Part II's job.

#### The model half {#sec-model}

What the model must reproduce, and the fidelity question stated but not
answered. The answer is `ch-fidelity`.

#### The data half {#sec-data}

Synchronisation, sampling and staleness, as vocabulary only.

### What a twin costs {#ch-cost}

The honest chapter. Build cost, maintenance cost, and the cost of a
twin nobody trusts. Leans on `ch-what`'s vocabulary and nothing else.

## Part II: Building one {#part-ii}

### Choosing fidelity {#ch-fidelity}

Answers the question `sec-model` raised. This is the book's technical
core and the chapter most likely to need two passes.

#### Fidelity against a decision {#sec-decision}

#### When more fidelity makes things worse {#sec-worse}

### Keeping it in step {#ch-sync}

Staleness, dropped links, and what an operator should see when the twin
is behind. Cross-references `sec-data` for the vocabulary.
```

Three things to copy from it:

- **A brief says what the chapter must leave to another**, which stops
  two chapters writing the same section.
- **Ids are stable names, not numbers.** `ch-fidelity`, not `ch-3`: a
  chapter that moves keeps its id, and every `\cref{ch-fidelity}` still
  resolves.
- **Cross-references are declared in the brief** ("answers the question
  `sec-model` raised"), so the author writes them as links that step 5's
  registry check can follow.

A longer outline, with a third part, is at
[`examples/dossiers/book/spec.md`](../examples/dossiers/book/spec.md).

Check what you wrote:

```bash
chitragupta draft spec show content/drafts/twins
```

```text
Composable Twins
  author: Prasad Talasila
  solutions: none
  [part-i] Part I: Foundations
    [ch-what] What a twin is, and is not
      [sec-model] The model half
      [sec-data] The data half
    [ch-cost] What a twin costs
  [part-ii] Part II: Building one
    [ch-fidelity] Choosing fidelity
      [sec-decision] Fidelity against a decision
      [sec-worse] When more fidelity makes things worse
    [ch-sync] Keeping it in step
```

`spec show`, `spec sign` and `spec status` refuse an outline that does
not parse, exit 1, and print **every** problem at once.

## 📚 Front matter, appendices and back matter

`spec init`'s skeleton already has the parts of a book that are not
chapters:

```markdown
# Composable Twins

<!-- ... what the outline is, and how to approve it ... -->

- author: Prasad Talasila
- solutions: back-matter
- reader: who this book is for, and what they already know
- scope: what it covers, and what it deliberately leaves out

## Front matter {#front}

### Preface {#preface}

Why this book exists and who it is for. You write this page yourself.

## Part title {#part-i}

### Chapter title {#ch-1}

#### First section {#sec-1}

What this section must establish, and what it leaves to another.

## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}

### Solutions to selected exercises {#solutions}

### Index {#index}
```

Three part ids are **reserved**. Each is optional, and none prints a
"Part" page. The heading text is yours; the id is what is read.

| Part | Must sit | In the book |
| --- | --- | --- |
| `## ... {#front}` | first, before every other part | after the table of contents, pages numbered i, ii, iii; its chapters are unnumbered |
| `## ... {#appendices}` | after every ordinary part, before `{#back}` | after the last chapter, numbered Appendix A, B, ... |
| `## ... {#back}` | last, after every other part | after the appendices, unnumbered, followed by the bibliography |

Six chapter ids are reserved too: `{#glossary}`, `{#symbols}`,
`{#figures}`, `{#tables}`, `{#solutions}` and `{#index}` are
[**generated pages**](BACK-MATTER.md#-generated-pages), which you write
no file for. An outline is refused when:

- `{#front}` is not the first part, or `{#back}` is not the last;
- `{#appendices}` is not after every ordinary part and before `{#back}`;
- a generated page is anything but a `###` chapter, without sections, of
  `{#front}` or `{#back}`;
- `{#index}` or `{#solutions}` is anywhere but `{#back}`;
- the `- solutions:` line and the `{#solutions}` page disagree, or
  `{#solutions}` is not directly before `{#index}`
  ([exercises and solutions](SOLUTIONS.md#-what-spec-refuses-and-what-registry-check-reports));
- a reserved id is used at the wrong heading level (`### Intro {#front}`).

An outline with none of the three reserved parts still assembles, if it
says `- solutions: chapter-end` or `none`
([what prints then](BACK-MATTER.md#-outlines-without-reserved-parts)).

Next: [sign the outline off](SIGN-OFF.md).
