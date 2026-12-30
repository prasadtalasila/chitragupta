# 📖 Build the registries

**Webapp twin:** [Write a book in the webapp](../web/WRITING-A-BOOK.md).

Status: **tutorial**, step 5 of [Write a book](../WRITE-A-BOOK.md).

You need at least one accepted unit
([step 4](CHAPTERS.md#-step-4-accept-the-unit)). The registries show
where chapters disagree with each other.

## ▶ Step 5: build and read the registries

```bash
chitragupta draft registry build content/drafts/twins
chitragupta draft registry check content/drafts/twins
```

`check` prints its findings, here on four chapters without glossaries
(trimmed):

```text
Consistency check -- evidence for a judgement, not a verdict.
  4 of 4 unit(s) accepted and read.
  [glossary] ch-what has no ## Glossary in scope.md
  [claim] the same claim is made in ch-cost, ch-sync: "Most of the cost of a twin is integration work [@sample_dt_factory_2022]."

  5 finding(s). Nothing here blocks anything.
```

`build` writes them under `content/specs/<book>/registries/`:

| Registry | Written from | Flags |
| --- | --- | --- |
| terminology and notation (`terms.md`, `symbols.md`) | each unit's `scope.md` `## Glossary` (`- **Term** -- definition`) and its `math.md` `## Symbols` table | a term defined more than once, a symbol naming two things or typeset two ways, a symbol link or `see` pointer that resolves to nothing, a mapped symbol with no meaning, a glossary span that is mathematics with no row, a glossary bullet in another shape, a unit with no glossary |
| claims (`claims.md`) | every sentence that cites something | the same claim made in more than one unit |
| cross-references (`xrefs.md`) | `[text](#id)`, `{#id}`, `\ref{id}`, `\eqref{id}`, `\pageref{id}`, `\cref{id,id}` and the others below, and `\label{id}` | a reference no unit or outline entry defines, or one to `front`, `appendices`, `back` or a [generated page](BACK-MATTER.md#-generated-pages), which have no label to link to, and, as `[label]`, one defined in more than one unit |

- **They read accepted units only**, and print how many, naming the ones
  they could not read. A registry over half a book claims less than one
  over all of it.
- **No model writes them.** They are a fixed reading of the units, their
  glossaries and their `math.md` files. Anything from a `## References`
  heading on is left out of the claims.
- **The LaTeX references read** are `\ref`, `\eqref`, `\pageref`,
  `\nameref`, `\autoref`, `\autopageref`, `\cref`, `\Cref`,
  `\cpageref`, `\Cpageref`, `\labelcref`, `\namecref` and
  `\nameCref`, each with or without a `*`, and each label in a list.
  `\hyperref[id]{...}`, `\crefrange{a}{b}`, `\vref` and `\subref`
  are not read.
- **A cross-reference is never spelled `@id`.** That is a citekey's
  place, where only a real bibliography entry may go.

`check` exits 0 however much it finds
([why](DESIGN-NOTES.md#-why-registry-check-exits-0-when-the-two-status-commands-do-not)).
[What it cannot see](DESIGN-NOTES.md#-what-the-registries-cannot-see)
includes two chapters that contradict each other.

### 📖 The Glossary and the List of Symbols

The same pass writes the book's two reference pages when asked:

```bash
chitragupta draft registry build content/drafts/<book> \
    --glossary content/rendered/<book>/glossary.tex \
    --notation content/rendered/<book>/notation.tex
```

(`--index` writes the [index](BOOK-INDEX.md)'s term table, and
`--solutions` the [solutions page](SOLUTIONS.md).)

Every word on them is a definition or meaning a unit's author pinned. A
symbol lives in `math.md`, the file that says how to typeset it:

```markdown
## Symbols

| Symbol | Meaning |
| --- | --- |
| `M_0`  | **Baseline** |
| `m_lo` | **Moisture thresholds**, lower |
| `T_c`  | see 02-plant-demonstrator |
| `x_k`  | the state at step k |
```

A bold term links to the glossary entry that defines it, in any accepted
unit; text after a comma tells two symbols of one term apart;
`see <unit>` reuses that unit's row for the same symbol, and must typeset
it the same way; anything else is the meaning in words.
[WRITING-STANDARDS.md §12](../WRITING-STANDARDS.md#-symbols-what-each-mapped-symbol-means)
has the rules.

- **Glossary:** alphabetical. A term with several definitions prints
  each, numbered, in outline order. Each definition ends with its
  chapter as `\Cref{<unit-id>}`, and identical ones print once with every
  chapter. A term's symbols are the `## Symbols` rows that link to it
  from the unit defining it: in the heading, "Moisture thresholds
  (*m*<sub>lo</sub>, *m*<sub>hi</sub>)", or before each numbered
  definition when units use different ones.
- **List of Symbols:** one table for the book. A symbol with one meaning
  is one row, naming every chapter with a row for it; a symbol naming
  different things gets a row per meaning.
- **Typesetting:** each definition and symbol goes through its own unit's
  `math.md`, so `M_0` looks the same here as in the chapter.

**What stops the build.** `--glossary` and `--notation` write the four
registry files, then refuse (exit 1, no page written) when an accepted
unit has:

- a glossary bullet they cannot print: `**Term**:` instead of
  `**Term** --`, several terms in one bullet, an empty definition, one
  that carries a citekey, or a symbol in the bullet;
- a `## Symbols` row that is empty or repeated, that has no mapping row
  and would print as code, or whose link or pointer resolves to nothing,
  which includes a pointer to a unit not yet accepted.

`check` names each. Fix the unit's `scope.md` or `math.md` through
`draft-reviser`. A mapped symbol with no meaning does not stop the build:
it is missing from the List of Symbols, and `check` says so. A page with
nothing to show is not written, and last run's copy is removed.

**Older books.** A symbol in a glossary bullet
(``- **Baseline** (`M_0`) -- ...`` or ``- **`x_k`** -- ...``) is a
finding that names the `## Symbols` row to write instead. A symbol list
in `scope.md`'s House style is read by nothing: move it into the table.

**Glossary terms belong to numbered chapters.** A front- or back-matter
page has no number, so `\Cref` to it would print a reference to nothing.
A term defined there is a `[glossary]` finding: move it to the chapter
that introduces it. Such a page with no glossary is not reported.

Where the two pages print, and how to leave one out, is in
[back matter](BACK-MATTER.md).

### 🧩 Chapter apparatus and the solutions page

For a textbook, `check` also reports `[apparatus]` findings: a chapter
with no learning objectives, summary, exercises or solutions
([which, and when](SOLUTIONS.md#-what-spec-refuses-and-what-registry-check-reports)).

**What the pages cannot catch:** a qualifier inside a well-formed term
(`**Digital twin (DT), working definition for Part I** -- ...`) and a
definition that only says "as before". Both print as written, so read
both pages before the second sign-off.

Next: [assemble, build and sign off the book](ASSEMBLE.md).
