# 📚 Back matter: glossary, symbols, lists and the index

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

Which reference pages close the book, and in what order. What goes into
the Glossary and List of Symbols, and how to fix an entry, is in
[step 5](REGISTRIES.md#-the-glossary-and-the-list-of-symbols).

## 🧭 The default

`spec init` ends every outline with:

```markdown
## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}

### Solutions to selected exercises {#solutions}

### Index {#index}
```

The book prints them in that order, after the last chapter and any
[appendices](APPENDICES.md), with the bibliography directly before the
index, which is always last. A book that cites nothing has no
bibliography.

## ⚙ Generated pages

Each of those six ids names a page the assembler makes:

| Id | Page | Printed when |
| --- | --- | --- |
| `{#glossary}` | Glossary | at least one accepted unit has a glossary term |
| `{#symbols}` | List of Symbols | at least one accepted unit has a `math.md` `## Symbols` row |
| `{#figures}` | List of Figures | at least one chapter has a captioned figure |
| `{#tables}` | List of Tables | at least one chapter has a captioned table |
| `{#solutions}` | the outline's heading for it | the policy is `back-matter` and at least one chapter has `### Solutions and hints` ([exercises and solutions](SOLUTIONS.md)) |
| `{#index}` | Index | always; built from the glossary, tuned by `index.toml` ([the index](BOOK-INDEX.md)) |

A generated page has **no file, no unit and no sections**: `unit status`
does not list it, and a `####` under it is a parse problem. A page with
nothing to show is left out, and nothing is said about it. Each page that
prints is listed in the table of contents.

## ✂ Changing the order, or dropping a page

The outline is the switch:

- **Drop a page:** delete its line. The Solutions page goes only with a
  `- solutions: chapter-end` or `none` line, since the default policy
  needs it.
- **Reorder:** move the lines. The Solutions page stays directly before
  the index.
- **Move a page to the front:** put its line under `## Front matter
  {#front}` ([front matter](FRONT-MATTER.md)). Not the index or the
  Solutions page, which only `{#back}` may hold. The lists are the usual
  candidates.
- **Add your own pages:** any other chapter under `{#back}` is a unit you
  write and accept ("About the author", "Further reading"). It prints
  where you put it, unnumbered.

Each is an edit to the outline, so re-sign it afterwards
([changing the outline](CHANGING-THE-OUTLINE.md)).

## 🔢 Back-matter pages carry no number

LaTeX does not number the chapters of the front and back matter, so
nothing can point at one by number. **Glossary terms therefore belong in
numbered chapters**, where a definition can end "Chapter 3" or "Appendix
A" ([what is reported](REGISTRIES.md#-the-glossary-and-the-list-of-symbols)).

## ↩ Outlines without reserved parts

An outline with no `{#back}` part ends with the Glossary and then the
List of Symbols, each if it has an entry and `{#front}` does not hold it,
then the bibliography. It has no index. It needs a
`- solutions: chapter-end` or `none` line, because the default policy
needs a page in `{#back}`. Once there is a `{#back}` part, the outline
decides: each page prints only where it has a line.
