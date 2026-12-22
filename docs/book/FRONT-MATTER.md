# 📜 Front matter: the preface and the copyright page

Status: **workflow**, part of [Write a book](../WRITE-A-BOOK.md).

You need an outline from `spec init` ([step 1](OUTLINE.md)). Before
chapter 1 a printed book carries, in order:

| Page | Where it comes from | Who writes it |
| --- | --- | --- |
| title page | the outline's `#` title and `- author:` line | generated |
| copyright page | `content/specs/<book>/copyright.tex` | you |
| table of contents | the book | generated |
| the front-matter chapters (a preface, "How to use this book", acknowledgements) | `## Front matter {#front}` in the outline | you |

These pages are numbered i, ii, iii, so chapter 1 still starts on page 1,
and their chapters carry no number.

## ✍ The preface

`spec init` puts `### Preface {#preface}` in the outline and writes a
template, `content/drafts/<book>/preface.md`: a `# Preface` heading and a
comment saying what a preface usually covers. **No skill drafts it**,
because it is in your own voice rather than grounded in the corpus. Write
it, then accept it like any chapter:

```bash
chitragupta draft unit accept content/drafts/twins preface
```

It needs no dossier, and passes the citation gate if it cites nothing. A
paper it does cite must be in your `.bib` and in the ledger, as in every
chapter.

**More front-matter pages** are more chapters under `{#front}`, each a
file you write and accept the same way. They print in outline order:

```markdown
## Front matter {#front}

### Preface {#preface}

### How to use this book {#how-to-use}

### Acknowledgements {#acknowledgements}
```

**No preface?** Delete its line, and the whole `{#front}` part if nothing
is left in it, then re-sign the outline. `preface.md` stays on disk
([changing the outline](CHANGING-THE-OUTLINE.md)).

**Lists in the front.** To print the List of Figures and List of Tables
after the table of contents instead of at the back, move their lines
under `{#front}`:

```markdown
## Front matter {#front}

### List of Figures {#figures}

### List of Tables {#tables}

### Preface {#preface}
```

## 📄 The copyright page

`spec init` copies a template to `content/specs/<book>/copyright.tex`.
The file is yours, and the assembler prints it as you left it, on the
back of the title page. Delete it and the book has no copyright page.

By default it prints:

```text
Composable Twins

© 2026 Prasad Talasila. All rights reserved.

No part of this book may be reproduced, stored in a retrieval system or
transmitted in any form or by any means without the prior written
permission of the author.

Built 2026-12-22 · outline f4e651439a8d · chitragupta 9.34.0
```

| On the page | In the file | Comes from |
| --- | --- | --- |
| the title | `\BookTitle` | the outline's `#` heading |
| the author | `\BookAuthor` | the outline's `- author:` line |
| the year | a plain number | written once, by the first `spec sign` |
| the licence | the sentences after the year | the template; yours to change |
| the build line | `\BuildLine` | the assembler, on every build |

**The title and author live in the outline**, so the title page and the
copyright page cannot disagree. Set the author with
`spec init --author "Prasad Talasila"`, or add the line yourself under
the `#` title, before the first `##` heading:

```markdown
# Composable Twins

- author: Prasad Talasila
```

Changing it means signing the outline again, but affects no chapter's
acceptance. With no author line the assembly stops and invents nothing,
unless you name one for that build with `--author` (the **Author** field
in the webapp).

**The year is written once.** The first `spec sign` replaces the
template's `<year>` placeholder, and no command touches the file again: a
copyright year is the year of first publication, so a book rebuilt in 2027
still says 2026 until you change it.

**"All rights reserved" is the default.** Nobody may copy the book
without your permission. To publish under a Creative Commons licence
instead, replace the licence sentences. The template carries the CC BY
4.0 wording as a comment:

```latex
\noindent\copyright\ 2026 \BookAuthor. This work is licensed under
the Creative Commons Attribution 4.0 International licence (CC BY
4.0), https://creativecommons.org/licenses/by/4.0/.
```

Either way, the notice covers your own words. A figure or passage adapted
from someone else's work keeps that work's licence, and needs the credit
it asks for, in the chapter that uses it.

**The build line** holds the date, the digest of the signed outline and
the pipeline version, so you can tell which build a printed copy came
from. Delete `\BuildLine` from the file if you do not want it printed.

**Do not put the copyright page in the outline.** It is not a chapter: it
has no heading and no line in the table of contents. Editing it needs no
new sign-off.
