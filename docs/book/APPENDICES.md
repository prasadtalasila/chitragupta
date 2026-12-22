# 📎 Appendices

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

An appendix holds material that supports the chapters but would interrupt
them: an installation guide, a proof, a data set's description. Pages
about the whole book, such as the glossary, are
[back matter](BACK-MATTER.md).

## 🧭 Where appendices go

After the last chapter and before the back matter, the order both the
*Chicago Manual of Style* and BCcampus's textbook outline give.

## 📝 In the outline

Appendices are chapters of one reserved part, `{#appendices}`, which
sits after every ordinary part and before `{#back}`:

```markdown
## Part III: Living with one {#part-iii}

### Where this goes next {#ch-next}

## Appendices {#appendices}

### Installing the toolchain {#app-install}

What a reader needs installed to run chapter 4's examples.

### Proofs {#app-proofs}

#### The fidelity bound {#sec-bound}

#### The staleness bound {#sec-stale-bound}

## Back matter {#back}
```

An appendix is a chapter in every respect but its number: it has a brief,
may declare sections, and is a unit. `spec init` writes no
`{#appendices}` part, since most books need none. Put it anywhere else
and `spec show` names the problem.

## ✍ Writing and accepting one

As for any chapter ([steps 3 to 4](CHAPTERS.md)): give a genre skill its
contract, or write it yourself, then

```bash
chitragupta draft unit accept content/drafts/twins app-install
```

Its glossary goes into the book's Glossary, and its citations into the
one bibliography.

## 🔢 How it prints

The `book` class letters the appendices A, B, C, in outline order:

| You write | The book prints |
| --- | --- |
| the appendix's `# Installing the toolchain` heading | "Appendix A Installing the toolchain" |
| `\Cref{app-install}` in any chapter | "Appendix A" (`\cref` prints "appendix A") |
| a section inside it | "A.1", "A.2" |
| a table or figure inside it | "Table A.1", "Figure A.1" |
| a glossary term defined in it | the definition ends "Appendix A" |

There is no "Part" page for the appendices; the table of contents lists
them after the last chapter.

**You need not letter the heading yourself.** The book's conversion drops
a leading `Appendix A:` (or `Appendix A --`, `Appendix A.`), as it drops
`Chapter 1:` from a chapter, so the letter does not print twice. Your
`.md` and the appendix's own pdf keep it. The prefix goes wherever the
unit sits: left in an ordinary part, "Appendix A: Proofs" prints as
"Chapter 7 / Proofs", so move it under `## Appendices {#appendices}`. A
`.tex` unit is not converted: `draft style` reports the prefix there as
`chitragupta.ChapterSelfNumbered` for you to delete.
