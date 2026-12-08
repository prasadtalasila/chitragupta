# LaTeX assets

## `chitragupta-lualatex.tex`

What chitragupta's own `pdf` render adds to its preamble (#996). A pdf
render runs LuaLaTeX with the fonts in `chitragupta/core/pdf_fonts.py`; this
file makes a character no font in that chain has a build error that
names the character, instead of a silent gap in the PDF:
`\tracinglostchars=3`, plus a `glyph_not_found` callback whose message
(`! Missing character: There is no X (U+XXXX) ...`) is the one line
pandoc shows. `chitragupta/cli/draft/render.py` reads that message
for its `[unicode]` hint. A `tex` or `--fragment` output never gets this
file: whoever compiles those chooses their own engine.

## `chitragupta-unicode.sty`

Tells pdflatex how to print about 1,900 Unicode characters its default
fonts cannot: math-style letters (𝑡 𝐀 ℝ), Greek, sub- and superscript
digits (₂), Roman numerals (Ⅳ), circled numbers (①) and the common math
operators (≤ ∈ →). The rest are the characters the pre-#948 NFKC fold
used to turn into plain text (a thin space, `（`, `⑴`, `‼`, `⅓`), printed
as that text so a draft that compiled before still does. It is
**generated**: run `python -m scripts.generate_unicode_sty`, never edit
it by hand. `tests/test_unicode_sty.py` fails when the two disagree.

**Who it is for, since #996.** chitragupta's own `pdf` renders run
LuaLaTeX, which prints these characters from its font chain
(`tests/core/draft/test_render_output_fonts.py` renders all 1,873), so a pdf render
no longer loads this file. It is kept because a `.tex` output or a
`--fragment` is compiled later by someone else's document, and many
university thesis templates are pdflatex. Since #1037 it is the opt-in
for that case: LuaLaTeX is the recommended engine for a document that
assembles a fragment, and a fragment that needs either file gets
`chitragupta-lualatex.tex` beside it too, for that document to
`\input` after `fontspec` and `unicode-math`.
`chitragupta draft render` copies it beside such an output when the
draft contains one of these characters
(`chitragupta/core/draft/render_output/_unicode.py`); the document that `\input`s a
fragment loads it with `\usepackage{chitragupta-unicode}`. It costs
nothing to keep: under LuaLaTeX or XeLaTeX it ends at its `\ifPDFTeX`
guard.

Three properties a change must keep (#948):

- **It never changes the text.** Each line says how to *draw* a
  character; the draft keeps it.
- **It never overrides LaTeX.** A character the kernel, or the user's own
  preamble, already prints keeps that glyph.
- **It does nothing under XeLaTeX or LuaLaTeX,** which read Unicode
  themselves.

A character in none of its tables still stops a pdflatex build, naming
the character. A project can add its own in `content/unicode-extra.tex`,
for example `\DeclareUnicodeCharacter{2603}{\ensuremath{\ast}}`. That
file reaches a render behind a shim that defines
`\DeclareUnicodeCharacter` on `newunicodechar` where the engine lacks it,
so the same line also works in chitragupta's own LuaLaTeX pdf render.

## `chitragupta-check.tex`

The `checkbox` environment a textbook chapter's Check yourself block
(`::: {.check}`) is drawn in, by `assets/pandoc/check_blocks.lua`: a
breakable `tcolorbox` framed in the figure style's `cgAccent`, so a box
and a figure on one page agree, and it splits across pages. tcolorbox is
loaded only if the preamble has not loaded it already. The colours come
from one macro, `\cgcheckcolors`; a book that wants others redefines it
in its `preamble.tex`, which loads after this file, and calls it. A
standalone render with a block includes this file; a `--fragment` gets
it copied beside it, and a book `\input`s it (book-assembler's
`references/latex-conventions.md`).

## `chitragupta-index.ist`

The `upmendex` style for a book's index (#1168). `python -m
chitragupta.draft registry index` writes it beside `book.tex` as
`book.ist`, with `headings_flag` set from `index.toml`'s
`letter_headings`, and runs `upmendex` with it. Its only other choices
are the bold letter heading and the names of the symbol and number
groups. See [docs/book/BOOK-INDEX.md](../../docs/book/BOOK-INDEX.md).
