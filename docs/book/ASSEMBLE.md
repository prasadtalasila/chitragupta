# 📦 Assemble, build and sign off the book

**Webapp twin:** [Write a book in the webapp](../web/WRITING-A-BOOK.md).

Status: **tutorial**, steps 6 to 8 of [Write a book](../WRITE-A-BOOK.md).

You need a signed outline and every unit accepted
([step 4](CHAPTERS.md#-step-4-accept-the-unit)).

## ▶ Step 6: assemble the book

One command assembles the book, and also runs steps 5 and 7:

```bash
chitragupta draft book assemble content/drafts/twins
```

It runs ten steps and prints each as it ends
([the table](../CLI.md#-chitragupta-draft-book), with exit codes): it
checks the outline, the units and the author; prints every registry
finding; builds the registries and the back matter; converts each unit to
a fragment; composes `book.tex` and `book.md`; gates `book.tex`; builds
the PDF; cuts it into one PDF per chapter; and renders each chapter's
Markdown and Word.

| Option | Does |
| --- | --- |
| `--author NAME` | names the author for this build only |
| `--no-pdf` | builds no PDF |
| `--style`, `--verbatim` | run the prose check and the verbatim scan on every unit; both only report, and the scan is slow. The prose check also says how many findings [your preferences](../CLI.md#-chitragupta-draft-preferences) left out |

It writes no prose and edits no chapter. The output is in
`content/rendered/twins/`, and `draft book status` says what the last run
did. The webapp's Assemble stage runs the same command as a job.

Ask the agent to assemble the book and `book-assembler` checks what the
command needs, asks you before it runs it, and says whose each finding
is: a chapter's, the outline's, or a missing tool.

**An old PDF never passes for a new one.** Step 4 deletes `book.pdf` and
the per-chapter cuts before it converts a unit, so a run with `--no-pdf`,
without the TeX tools, or that fails later leaves none. A run that stops
earlier (an unaccepted unit, a page step 3 cannot print, an id two units
share) keeps the last build's PDF, and `draft book status` then says the
run stopped. A unit edited while the run is going is caught when step 4
converts it: the run stops and removes that unit's fragment, so neither
this run nor a hand build of the old `book.tex` uses text nobody
accepted. The next run converts every unit again. A second run on the
same book, while one is going, is refused.

**The gate sees only `book.tex`**, which `\input`s the chapters instead of
containing them, so it finds no citations to check. The real checks are
each unit's own gate at accept time, and the search for dropped citations
in the built PDF's log.

Each entry of the outline becomes this in `book.tex`:

| Outline | LaTeX | Label |
| --- | --- | --- |
| `# Title` | `\title{\BookTitle}`, on the title page and the copyright page | none |
| `- author: ...` | `\author{\BookAuthor}`, the same two pages | none |
| `## Part {#part-i}` | `\part{...}`, less any `Part I:` the title states, since LaTeX numbers parts | `\label{part-i}` |
| `### Chapter {#ch-1}` | `\input{ch-1}`, the unit, whose own `#` heading becomes `\chapter{...}` | `\label{ch-1}` |
| `#### Section {#sec-1}` | a heading inside `ch-1.tex`, never a file of its own | `\label{sec-1}`, on the heading in its place |
| `## ... {#front}` | no `\part`; its chapters after `\tableofcontents`, under `\frontmatter` | each chapter's id |
| `## ... {#appendices}` | no `\part`; `\appendix`, then its chapters, numbered A, B, ... | each chapter's id |
| `## ... {#back}` | no `\part`; under `\backmatter`, its entries in outline order, then the bibliography | each chapter's id |
| `### ... {#glossary}`, `{#symbols}`, `{#figures}`, `{#tables}`, `{#solutions}` | a [generated page](BACK-MATTER.md#-generated-pages), where the outline puts it | none |
| `### ... {#index}` | `\printindex`, last, after the bibliography | none |

So a link to a part, a chapter or a section resolves in the PDF by its
outline id. Sections are matched by their order, which `unit accept`
holds to the outline's. A chapter whose converted sections cannot be
matched gets none of their labels, and step 4 says so.

**The bibliography is one list at the end of the book.** Each unit is
converted with

```bash
chitragupta draft render <unit>.md --format tex --fragment
```

plus `--omit-solutions` for a chapter or appendix, unless the outline
says `- solutions: chapter-end`, and `--index-terms` when the book has an
index. `--fragment` leaves out the preamble, turns the unit's `#` heading
into a `\chapter`, leaves code unhighlighted, and writes `\citep{...}`
instead of a resolved `[1]`. One `bibtexu` pass then numbers every
citation in the book at once, so a source cited in two chapters has
**one** number in both. Resolved per unit, every chapter would restart at
`[1]`, and one list at the back would send half the markers to the wrong
entry, in a book that compiles cleanly.

A citekey containing `--` would reach LaTeX truncated and print `[?]`, so
the render rewrites it (`lim_state---art_2020` becomes
`lim_state-x2d-x2d-art_2020`) in the fragment *and* in the `.bib` beside
`book.tex`. Never edit either by hand.

A **standalone** render, without `--fragment`, resolves its own citations
and ends with its own reference list, because a chapter read alone wants
its sources at its end.

A unit you wrote as `.tex` is copied as it is, not converted.

`book.md` is the same structure in Markdown, linking the chapter files
beside it, for anyone who is not building LaTeX.

### 🔠 Brace-protect acronyms in your `.bib` titles

Two IEEE styles format your references: `assets/csl/ieee.csl` for a
standalone render, and `IEEEtran.bst` for the book. They agreed, byte for
byte, on every entry measured, **provided acronyms in a title are wrapped
in braces**:

```bibtex
title = {A Survey of {IoT} and {AI} Digital Twins: An {FMI}-Based Approach}
```

Unbraced, `bibtexu` lowercases them, and only the book's bibliography
reads "a survey of iot and ai digital twins". Fix it in your reference
manager, not in `papers/bibliography.bib`, which a re-export overwrites.
Nothing in the pipeline rewrites your titles, since it would have to
guess which capitalised word is an acronym.

## ▶ Step 7: build the PDF

`draft book assemble` runs these passes as its step 7. To run them by
hand, work in the book's own directory, because the `\input` paths are
relative to it:

```bash
cd content/rendered/twins
lualatex -interaction=nonstopmode book.tex
bibtexu book
lualatex -interaction=nonstopmode book.tex
lualatex -interaction=nonstopmode book.tex
```

The four passes take about 86 s for a 287-page book. `bibtexu`, unlike
`bibtex`, abbreviates a first name by character, so an initial such as
`Ö.` survives. The first `lualatex`
records which keys the document cites, `bibtexu` turns them into
`book.bbl`, the third pass pulls the bibliography in, and the fourth
resolves `\cref`, the table of contents and the citation numbers. Skip
`bibtexu` and every citation prints `[?]` while `lualatex` still exits 0.
`bibtexu` exits 1 when the `.bib` has only warnings; read `book.blg` for
an `error`. A book that cites nothing has no bibliography: the assembly
leaves it out of `book.tex` and does not run `bibtexu`, which would only
report "I found no \citation commands".

`draft book assemble` also hardens every TeX engine it starts, which a run
by hand does not: no `\write18`, a read fence, `openin_any=r` and
`max_print_line=1000`
([SECURITY](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)),
so a chapter's raw LaTeX cannot print a file outside the book.

**With an index, two more steps** ([the index](BOOK-INDEX.md)): once the
third `lualatex` pass has settled the page breaks, `registry index`
turns `book.idx` into `book.ind`, and a fourth `lualatex` pass prints
it:

```bash
(cd - >/dev/null && chitragupta draft registry index \
    content/drafts/twins --idx content/rendered/twins/book.idx)
lualatex -interaction=nonstopmode book.tex
```

**Then read the log before trusting the PDF.** natbib reports a dropped
citation as a warning, not an error. The assembly stops on one; by hand:

```bash
python3 -c "import re,pathlib; log=pathlib.Path('book.log').read_text(errors='replace'); \
    print(sorted(set(re.findall(r\"Citation \`([^']+)' on page\", log))))"
```

Anything but `[]` means a citekey never reached the bibliography.
`grep -c` is no substitute: it has been seen to print nothing at all over
that log.

**`content/specs/<book>/preamble.tex` is the way to override anything
`book.tex` sets.** It is optional. If it exists, the assembly copies it
beside `book.tex` and `\input`s it as the last line of the preamble, so it
wins over the defaults. **Do not edit `book.tex`**: every assembly writes
it again. The defaults you are most likely to change:

| Setting | Default | Note |
| --- | --- | --- |
| margins | `80pt`, about 28mm | the `book` class's own are 94pt inner and 143pt outer (measured), which ran a 15-chapter book to 546 pages |
| `secnumdepth` | 2 | sections and subsections are numbered |
| `tocdepth` | 1 | the table of contents stops at the section |

**If your units number their own sections** (`## 1.0 Before you start`),
put `\setcounter{secnumdepth}{-2}` in `preamble.tex`, or LaTeX numbers
them a second time ("1.1 1.0 Before you start").

**A chapter title that carries its own number needs no such line.** From
`# Chapter 1: Why Anyone Pays` the conversion drops the `Chapter 1:`, so
the number comes from the `book` class alone. Your `.md` keeps it. Do not
use `secnumdepth{-2}` for this: it would take away every section and table
number in the book. A `.tex` unit is not converted, so `chitragupta draft
style` reports the prefix there as `chitragupta.ChapterSelfNumbered` for
you to delete.

## ▶ Step 7b: the one review aid that reads a book

Does the assembled document still carry every citekey its accepted units
stand on?

```bash
chitragupta review union content/rendered/twins/book.tex
```

It exits 0 whatever it finds, and blocks nothing:

| Finding | What happened | Usually means |
| --- | --- | --- |
| `dropped` | an accepted unit the assembly never `\input`s, named with every citekey the book then holds nowhere else | a chapter left out by accident, which a PDF that compiles does not show |
| `appeared` | a citekey in a file the assembly includes that no unit owns | a copyright page or preamble file citing something; fine if deliberate, a leak if not |

It refuses, with exit 1, a path in no book, and a path that is itself one
of the book's units: it would report every *other* unit's citekeys as
dropped.

The per-chapter aids still apply. Run them before assembly:

```bash
chitragupta review agenda content/drafts/twins/ch-fidelity.md
```

## ▶ Step 8: the second sign-off

The assembly reports what it composed and stops. **It does not say the
book is finished**, and neither does anything else in this pipeline. The
checks establish that a book is grounded, consistent and complete.
Whether its argument is any good is for you to judge, and that is the
second human gate. Read the book in the webapp's
[Read stage](../web/WRITING-A-BOOK.md#-step-8-read-the-book), which shows
the book and each chapter and records nothing, or open `book.pdf`.

To change a unit now, revise it with `draft-reviser` (or `agenda-reviser`
for an unattended agenda finding), run `draft style` and the verbatim scan
on that unit again, re-accept it (step 4) and reassemble. A clean scan
does not rule restatement out: it sees verbatim and near-verbatim reuse,
and restatement only where the embedding tier can run
([PLAGIARISM.md](../PLAGIARISM.md)).

## 📝 What one real book looked like

The first book assembled by this track was a 15-chapter textbook,
22,155 lines of Markdown, measured on 2026-08-19:

| | |
| --- | --- |
| outline | 3 parts, 15 chapters, 15 units |
| citations, gate-verified | 864 across the 15 units, 194 distinct citekeys |
| claim register | 388 claims |
| cross-reference graph | 0 edges; the chapters refer to each other in English, not as links |
| `registry check` | 1 finding: one claim made in two chapters |
| the book | 430 pages, 1.7 MB, 0 undefined citations |

Three of its citekeys contain `---` and carried 10 citations, which would
have printed as `[?]` without the rewriting step 6 describes.
