# 🖨 Rendering flow

Status: **reference.**

This page describes how `python -m chitragupta.draft render` turns a draft
into `.md`/`.tex`/`.pdf`/`.docx`, for someone changing
`chitragupta/core/draft/render_output/` or tracing where a rendered
file's bibliography or figure came from. The flags are in
[CLI.md](CLI.md), the TikZ rules in [TIKZ-STYLE.md](TIKZ-STYLE.md) and a
book's single `bibtex` pass in [WRITE-A-BOOK.md](WRITE-A-BOOK.md).

## 🔀 The two paths through `render()`

`render()` (`__init__.py` of that package) takes these steps:

1. **The citation gate.** A draft with a citekey the ledger does not hold
   is refused before any format is chosen; no flag skips it. A draft with
   no citation never opens the ledger. Figure, table and equation
   problems are printed as `[figure]`, `[table]` and `[equation]` lines
   and stop nothing.
2. **`--format md` on a Markdown draft** ends here, and never reaches
   pandoc.
3. **Every other combination** is checked (the mathematics below, and no
   figure, image or `\input` that is a symlink out of the draft's
   directory), then goes through pandoc against `config.BIB_FILE_PATH`
   and, for `pdf`, LuaLaTeX. A missing program, font or `tikz.sty` is a
   `[missing-binary]` refusal, never a poorer output. A `--format` pandoc
   does not know is refused too, and leaves no file behind.

The Markdown path is citation numbering, not conversion:
`references.write_numbered` renumbers `[@key]` markers and appends an
IEEE list, because pandoc's Markdown writer would escape every marker to
`\[1\]` and wrap the bibliography in `::: {#refs}` divs that read as
literal punctuation elsewhere. It also drops the draft's raw LaTeX
(`_raw_tex.py`): each ```` ```{=latex} ```` or `{=tex}` block and each
`` `...`{=latex} `` span, as pandoc's `docx` and `html` writers do. A raw
block shown inside a longer code fence is an example and stays, and
`{=html}` is kept.

The rest of this page is the pandoc path, which a `.tex` fragment
rendered to `.md` takes too. Output lands mirrored: a draft at
`content/drafts/<topic>/<name>.tex` renders to
`content/rendered/<topic>/<name>.{md,pdf,...}`, with the local images and
`\input` files it names copied beside it.

## 📚 Citation resolution: resolve now, or defer to the consuming document

A draft cites with `[@citekey]` markers, or `\citep{}`/`\citet{}` in
`thesis-chapter-writer`'s `.tex` fragment. `_pandoc_command` picks one of
two strategies:

| Render | Flags | Who numbers the citations |
| --- | --- | --- |
| Ordinary (the default) | `--citeproc --bibliography <bib> --csl <ieee.csl>` | pandoc, here and now, into the output |
| `--fragment` | `--natbib --bibliography <bib>` | the document that `\input`s it, via one `bibtex` pass |

**Why a fragment must defer.** Citeproc numbers as it builds the list,
so each chapter would restart at `[1]`, and a book would compile cleanly
with half its markers pointing at the wrong entry.

A redline (`draft diff --format pdf`) defers too, or one new citation
would renumber every later one and latexdiff would mark each as a
change. Both sides render to `.tex` with `defer_citations=True`,
latexdiff compares them, and the result compiles with LuaLaTeX,
`bibtexu` (only when the first pass found a citation), then LuaLaTeX
twice more. A LuaLaTeX failure is retried once with
`--math-markup=whole` (`chitragupta/core/draft/draft_diff/_redline.py`).

The deferred path also writes the bibliography beside the output, because
`bibtex` resolves `\bibliography{...}` against the directory it runs in.

Fixups run first, on temp copies only (`_citeproc.py`); neither the draft
nor `papers/bibliography.bib` is ever written to:

- **A citekey containing `--` is aliased**, because pandoc's tokenizer
  truncates it there and drops the citation. Only the places the
  citation gate reads as citations are rewritten
  (`citation_gate.citation_places`), so the same key shown in a code
  span or a fenced block prints as written. The `.bib` beside a fragment
  aliases every such key, not just one draft's, so the result does not
  depend on which unit rendered last.
- **Control characters are stripped and decomposed accents joined**
  (NFC), since `content/parsed/` text can carry them and LaTeX cannot.
  Every other character reaches pandoc as written.

Two things keep the rendered bibliography the one the gate checked:

- **A draft's own `references:` metadata block is ignored.** citeproc
  prefers such a block to the `.bib`, so it could print another title and
  author under a key the gate verified. `bib_raw_tex_as_text.lua` drops
  it before citeproc runs, and every render of a Markdown draft that
  carries one prints a `[bibliography]` note saying so. The `md` render,
  which runs no citeproc, writes its output without the block's
  `references:` and `bibliography:` keys and keeps the rest of it.
- **A citation citeproc cannot find refuses the render.** Pandoc exits
  `0` and prints the key in bold with a question mark; `_run_pandoc`
  reads the warning, deletes the output and names the key. The gate
  passed it from the ledger, so the `.bib` no longer holds it, or spells
  its entry in a way pandoc cannot read: re-export, then run
  `python -m chitragupta.corpus sync`.

## 🔤 The pdf engine and its fonts

A `pdf` render runs **LuaLaTeX**, the only engine for this project's own
pdfs, without shell escape and behind a read fence
([SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)).
The fonts are in `chitragupta/core/pdf_fonts.py`: STIX Two Text and Math,
Latin Modern Mono for code, and a `luaotfload` fallback chain (STIX Two
Math, Noto Serif, DejaVu Sans, Noto Sans Symbols 2, Noto Serif Telugu,
Devanagari and CJK SC, Unifont and Unifont Upper; the code font's chain
puts DejaVu Sans Mono first). The shipped header
`assets/latex/chitragupta-lualatex.tex` sets the chain, because older
pandoc templates (Ubuntu 24.04's pandoc 3.1.3) silently drop pandoc's
`mainfontfallback`. It prints every one of the 1,909 characters
`chitragupta-unicode.sty` prints under pdflatex
(`tests/core/draft/test_render_output_fonts.py`), plus Telugu, Devanagari
and Chinese.

Pandoc runs under a limit of 1800 seconds (`tex_engine.TIMEOUT`), since
TeX in a draft or a figure can loop for ever. At the limit, on Ctrl-C and
on SIGTERM, `tex_engine.run` ends pandoc and the LuaLaTeX it started
together, and the render is refused. Pandoc's `tex2pdf.*` folder stays in
the temp directory after such a stop. If the process running the render
is killed outright (SIGKILL), pandoc and LuaLaTeX are left running, as
they were before the limit existed. The webapp's slow-command processes
are not killed that way first: when the server stops or dies, each one
ends the pandoc and LuaLaTeX it started, then exits, and the server
kills only one still running 5 seconds later.

SIGTERM is caught only on the main thread, where it ends the render as
Ctrl-C does: `draft render` then exits with status 130, not 143. The
webapp renders off the main thread when a call runs on its core thread
(`draft evidence`, `figure look`, `draft diff` and the review aids'
written formats), where no signal reaches pandoc's own session. The
stopping server's first step, before it waits on any request, is
`tex_engine.stop_running()`, which ends every tree a `run()` has open;
the render then fails as for any killed pandoc and the route answers.
A process with no such step that SIGTERM ends while a render runs off
its main thread leaves pandoc and LuaLaTeX running.

**A character no font has stops the build, by name**
(`! Missing character: There is no X (U+XXXX) ...`), with a `[unicode]`
hint; LuaTeX's default would drop the glyph with only a log warning. The
exception is a Unicode private-use code point (U+E000 to U+F8FF and
planes 15 and 16) in a review report or evidence sidecar, which quotes a
source's text layer: `chitragupta/core/_private_use.py` writes each as a
visible `[U+E230]`, with a `note:` line naming them. A report's `.json`
keeps the original.

**A `tex` or `--fragment` output** whose draft has a character
`assets/latex/chitragupta-unicode.sty` maps gets that file copied beside
it, because the consuming document may use pdflatex; a fragment gets
`chitragupta-lualatex.tex` too, and a `[unicode]` line with the preamble
lines to add. A project's `content/unicode-extra.tex` goes into every
standalone LaTeX-bound preamble, behind a shim that defines
`\DeclareUnicodeCharacter` where the engine lacks it.

**A `.bib` field's raw TeX prints as text**, as does a `$...$` math node
holding a code-running primitive: `bib_raw_tex_as_text.lua` runs just
before citeproc, because LuaLaTeX would run a `\directlua` in either.
Plain mathematics stays math. It rewrites the entries, not citeproc's
output, which merges in the author's own citation prefix and suffix. TeX
in the draft body, in a citation's prefix or suffix, and in figure files
still runs; that is an accepted residual, set out in
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md).

**Build time** (TeX Live 2023, a 170-page document, warm cache):
pdflatex 5.2 s, this LuaLaTeX setup 27.3 s (38.6 s on the first run,
which builds the font cache).

## 🔢 Mathematics: substituted on the pandoc path only

`_math.py` turns a draft's ASCII into mathematics pandoc can read
(`` `tau` `` into `$\tau$`, a `<!-- math -->` fence into `$$…$$`), using
the table in the dossier's `math.md` ([DOSSIER.md](DOSSIER.md),
[WRITING-STANDARDS.md](WRITING-STANDARDS.md) §12). `--format md` leaves
the ASCII as it is, which is why the LaTeX lives outside the draft. A
span with no row is left alone, so `as_of` stays `\texttt{as\_of}`.

**It writes `$…$`, never `\(…\)`**, whose backslashes pandoc's Markdown
reader silently drops.

Two conditions fail a render that reaches pandoc, because the output
would carry verbatim text where the author said an equation goes: a
`<!-- math -->` marker with no row or no fenced block, and one with no
`math.md` at all (what renaming a draft looks like, since a dossier is
found by path). Heuristic gaps only print `[math]` warnings (none for a
review report, which has no `math.md`), and so do the `## Symbols`
findings: a symbol with no meaning, a meaning with no row, a malformed
row. `## Symbols` is cut out before the mapping is read; glossary spans
count as uses of a row, though substitution never touches the glossary.

## 🗂 Five places a rendered bibliography can live

Confusing these five stores is the easiest way to misread what a
rendered draft proves:

| What | Where | Who reads it |
| --- | --- | --- |
| The bibliographic data | `papers/bibliography.bib` (`config.BIB_FILE_PATH`), your Zotero/JabRef export | pandoc's `--citeproc`; for `--fragment`, an aliased copy beside the output, for `bibtex` |
| The verification record | `content/ledger.sqlite` | the gate (`draft gate`, and inside every render), `references.py`, retrieval; never pandoc |
| The rendered bibliography | generated fresh into `content/rendered/...` | a preview artefact; nothing reads it back |
| The real bibliography, for a `.tex` fragment | your thesis's `\bibliography{...}`/biblatex resource, outside this repository | your own `pdflatex`+`bibtex` run |
| The real bibliography, for an assembled book | `content/rendered/<book>/`, copied there by the fragment render | `book.tex`'s `\bibliography{...}`, one `bibtex` pass |

For every genre but the thesis chapter (row four) and book units (row
five), the rendered list is the one a reader sees. A thesis fragment's
`.md`/`.pdf` preview (`thesis-chapter-writer` step 12) uses rows one and
three, because a preview must resolve citations to be readable; the
deliverable is the fragment on disk, unresolved markers and all.

## 📄 The manual References section, and why citeproc replaces it

Every prose genre but the thesis chapter runs
`python -m chitragupta.draft references <draft>` after the gate, writing
a citekey-labelled `## References` section. At render time
`_swap_manual_refs_for_citeproc` (`_citeproc.py`) replaces its entries
with pandoc's placement anchor (`::: {#refs}\n:::\n`) and keeps the
heading, so citeproc's numbered list lands there instead of as a second,
untitled list at the end.

`core/markup/structure.py` finds the section by its title (References,
Bibliography, Works cited), numbered or not, under a `#` heading or an
underlined one, so `draft references` replaces a hand-titled
`## Bibliography` too. One written `##References`, or with up to three
spaces before it, opens the list as well, though pandoc reads it as
text; one inside a comment, code or a list item does not. The section
ends at the next heading of either kind. The uncited-prose report, the
style checks, the acronym suggestions and the book's registries ask the
same function.

`thesis-chapter-writer` skips the step: `draft references` refuses a
`.tex` draft (exit 2), and a `.tex` fragment has no Markdown heading, so
the swap changes nothing there.

## 🖼 Figure substitution: four combinations, one left to LaTeX

`_with_figures_for` (`_figures.py`) switches every figure marker to the
form the target format can draw:

| Draft carries | Output wants | What happens |
| --- | --- | --- |
| Markdown `figure:` marker + ASCII twin | LaTeX-bound (`tex`/`latex`/`pdf`) | the marker becomes `{\centering\input{figures/<name>.tex}\par}`; for `pdf`, with a page mark before the `\par` (below) |
| Markdown `figure:` marker + ASCII twin | non-LaTeX | the marker becomes a fenced ASCII block |
| `.tex` fragment's inline `\input` + ASCII twin | non-LaTeX (`.md` preview) | `\input{...}` becomes a `\begin{verbatim}` block of the ASCII twin |
| `.tex` fragment's inline `\input` | LaTeX-bound | left as written: the `\input` reaches LuaLaTeX (see [a `.tex` draft's own preview](#-a-tex-drafts-own-preview)) |

Without the third row the figure would silently vanish: pandoc's default
LaTeX reader resolves the `\input` and drops the `tikzpicture`. A marker
naming no readable file is left alone and reported.

- **Only `tex`/`latex`/`pdf` draw the TikZ.** `md`, `html` and `docx`
  render the ASCII twin, so a panelled figure's `(a)`/`(b)` sub-captions
  must exist in the `.txt` as well as in the picture.
- **The TikZ libraries are loaded in the preamble**, as the union of
  `\usetikzlibrary` names across the draft's figure files
  (`_tikz_libraries.py`). Loaded inside a `figure` float, the macros
  would be local but the loaded flag global, so the second figure would
  find none. A `--fragment` has no preamble and prints the union, for the
  book that `\input`s it ([WRITE-A-BOOK.md](WRITE-A-BOOK.md)).
- **Float placement is set there too.** Standalone LaTeX-bound renders
  include `assets/latex/chitragupta-floats.tex`, whose float fractions
  keep a figure that fits on a text page off a page of its own; a
  `--fragment` with a figure gets the file copied beside it and a
  `[floats]` line. A `pdf` render prints a `[float-page]` line for each
  figure still alone on a page.
- **A Check yourself block is boxed in LaTeX-bound output only.**
  `assets/pandoc/check_blocks.lua` turns a `::: {.check}` div into the
  `checkbox` environment `assets/latex/chitragupta-check.tex` defines. A
  standalone render with a block includes the file; a `--fragment` gets
  it copied beside it and a `[check]` line. Other formats keep the div as
  written.
- **A `pdf` render of a Markdown draft marks each figure's page** with a
  PDF named destination `cgfig:<marker base>` (`_figure_anchor.py`),
  which adds no ink. `draft render` reads the marks with
  `pdfinfo -dests` and writes each figure's `figure look` pictures and a
  PNG of its page beside the PDF, as `[figure-look]` notes that never
  fail the render. A `.tex` draft gets no mark, since pandoc's LaTeX
  reader would print it as text.

## 🔢 Figure numbering: a caption wraps the marker, in two passes

The author writes no number. A `figure:` marker followed directly by its
caption, with no blank line between, is a captioned figure
(`_figure_captions.py`):

```markdown
<!-- figure: figures/delivery-modes -->
One reading path under three delivery modes.
```

Two passes run before the substitution above, which destroys that
adjacency (`_substituted`, in `_substitution.py`):

| Pass | What it resolves | LaTeX-bound (`tex`/`latex`/`pdf`) | Everything else |
| --- | --- | --- | --- |
| `substitute_captions` | The `[marker, caption]` pair | Wraps the untouched marker in `\begin{figure}`/`\end{figure}`, each its own raw `` ```{=latex} `` block; LaTeX's counter numbers it. The caption stays pandoc text, with `` `\caption{`{=latex} `` and `` `}\label{fig:<id>}`{=latex} `` spans around it | `<marker>\n**Figure N:** <caption>`, N counted in document order among captioned figures only |
| `substitute_refs` | An inline `<!-- figureref: <id> -->` | `` `Figure~\ref{fig:<id>}`{=latex} `` | `Figure N` |

**Why two raw blocks.** Pandoc copies a bare `\begin{env}...\end{env}`
span as one opaque block, so a caption inside it would go unescaped: a
`&` breaks the build, a `%` silently truncates the line (the `\label`
included), and a `[@key]` reaches the PDF unresolved.

An uncaptioned marker renders with no float, number or `\label`. A
`figureref` naming an uncaptioned or undeclared figure is left as
written; `python -m chitragupta.draft style`
(`chitragupta/core/draft/style/_figures.py`) reports it, and the render
does not fail. A `.tex` fragment carries neither marker: it hand-authors
a real `\begin{figure}`, which the thesis's own counter numbers.

**The renderer never scales a figure, and must not gain a way to.** It
`\input`s a figure bare, at its natural size, with no `\resizebox`,
`\scalebox` or width option. A scaled figure prints its type at whatever
the factor happens to be: six figures wrapped in
`\resizebox{\textwidth}{!}{...}` printed their smallest type between
5.5pt and 7.1pt against a 9pt body, with `pdflatex` exiting 0
([TIKZ-STYLE.md](TIKZ-STYLE.md#-draw-for-the-width-it-will-be-printed-at)).
An overflowing figure is answered by its layout, which
[`figure check`](figure-checks/README.md)'s `size-width` reports. A scale
in a thesis that `\input`s a fragment is outside every check here; the
drafting skills tell the author not to add one.

## 🔢 Table numbering: four cases, and pandoc numbers in only one

`_tables.substitute` resolves
[WRITING-STANDARDS.md §13](WRITING-STANDARDS.md)'s two markers
(`<!-- table: <id> -->` under a caption line, and the inline
`<!-- tableref: <id> -->`) into whatever the target format can count
with. Measured on pandoc 3.1.11.1:

| Draft | Output | Caption becomes | Reference becomes |
| --- | --- | --- | --- |
| `.md` | `tex`, `latex`, `pdf` | `: <caption>\label{tab:<id>}`; LaTeX counts it | `` `Table~\ref{tab:<id>}`{=latex} `` |
| `.md` | `md` | `**Table N:** <caption>`, a paragraph, since this path never reaches pandoc | `Table N` |
| `.md` | `docx`, `html`, ... | `: Table N: <caption>`, a real caption carrying a number pandoc will not supply | `Table N` |
| `.tex` | any | untouched; the fragment writes `\caption{}\label{}` itself | untouched |

- **The reference is a raw span** because pandoc's Markdown reader
  escapes a bare `~` to `\textasciitilde{}`. `\label` survives a caption.
- **Pandoc has no caption-attribute syntax**: `: Caption {#tbl:x}` sets
  the literal text `\{\#tbl:x\}`. Nor is pandoc-crossref's `@tbl:x`
  available, since `citation_gate.py` reads a bare `@key` as a citekey.

A marker shown inside code (a fenced example in a tutorial, an inline
code span) is left as written: a figure-caption, table or equation
marker takes no number, a `figure:` marker names no file and is not
looked up, and a `math` marker needs no `math.md` row. `_markers.py`
keeps only the markers `citation_gate._blank_code` leaves unblanked,
which is what `style/_tables.py` and `style/_figures.py` number too.

The order in `_substituted` is figures, tables, mathematics, equations: a
figure can insert a fenced ASCII block, which the mathematics rules read,
and equation numbering reads what mathematics leaves. On the Markdown
path `_raw_tex.dropped` runs after all four.

## 🔢 Equation numbering: the one pass that reads what `_math` left behind

An author opts an equation in with `<!-- equation: id -->` directly above
its `<!-- math -->` marker ([WRITING-STANDARDS.md](WRITING-STANDARDS.md)
§12); an unmarked block, such as a derivation step, is untouched
(`_equation_captions.py`):

| Draft | Output | A marked block becomes | An `equationref` becomes |
| --- | --- | --- | --- |
| `.md` | `tex`, `latex`, `pdf` | `\begin{equation}\n<latex>\n\label{eq:<id>}\n\end{equation}`; LaTeX counts it | `` `Equation~\ref{eq:<id>}`{=latex} `` |
| `.md` | `docx`, `html` | `**Equation N:**` above the kept `$$...$$`; pandoc numbers nothing outside LaTeX | `Equation N` |
| `.md` | `md` (never reaches pandoc) | `**Equation N:**` above the **untouched** `<!-- math -->` marker and fence | `Equation N` |
| `.tex` | any | untouched; the fragment writes `\[...\]` directly and has no markers | untouched |

So the `md` path writes an equation's number and never touches its
content. `python -m chitragupta.draft style`
(`chitragupta/core/draft/style/_equations.py`) reports a numbered equation
nobody refers to, or an id problem.

## ✂ Three rewrites only a fragment gets

All three change what the writer sees, never the draft on disk:

- **The manual References section is dropped**, heading included, with
  any text after it kept. A redline's two sides drop it too. The
  consuming document resolves citations once, so a per-chapter list would
  be a second, differently numbered answer.
- **A chapter number the top heading states is dropped**
  (`_chapter_number.py`), in Markdown or `\chapter{}` spelling, since the
  `book` class supplies "Chapter 1" too. The draft keeps it, for the
  unit's standalone pdf.
- **A derived heading label is prefixed with the unit id**
  (`assets/pandoc/unit_labels.lua`). Pandoc labels a heading without
  `{#id}` from its text, so units that each have a "Summary" would all
  define `\label{summary}`, and a `\ref` would resolve to whichever
  chapter LaTeX read last. `u1.md`'s Summary becomes `u1-summary`, and an
  in-unit link follows. A label the author wrote (`{#id}` or `\label{id}`)
  is left alone, because the outline and the registry resolve against it.
  Pandoc's own `--id-prefix` is ignored by its LaTeX writer. On a
  seven-chapter book: 10 labels defined in more than one unit before,
  none after.

Two flags add more: `--index-terms` places a book's index entries
([book/BOOK-INDEX.md](book/BOOK-INDEX.md)), and `--omit-solutions` moves
a textbook chapter's solutions into `<stem>.solutions.tex`
([book/SOLUTIONS.md](book/SOLUTIONS.md)).

## 🧾 A `.tex` draft's own preview

A thesis fragment's `tex`/`pdf` render is the only place its author sees
it typeset before building the thesis. Pandoc's LaTeX reader would lose
several things there, each with exit `0`, so `_tex_preview.py` changes
the non-fragment render of a `.tex` draft, and nothing else:

| What | How | Formats |
| --- | --- | --- |
| The figure | read with `-f latex+raw_tex`, so `\input{figures/x.tex}` reaches LuaLaTeX, through `TEXINPUTS` and the read fence | `tex`, `latex`, `pdf` |
| Grouped declarations | `\centering`, `\small` and the other alignment and size switches are dropped inside a group or an environment, where `raw_tex` would let them leak into every paragraph that follows. A top-level one stays, as it changes the rest of the thesis too | `tex`, `latex`, `pdf` |
| `\ref` numbers | `--number-sections`, so "Section 1.1" names a heading that reads "1.1" | `tex`, `latex`, `pdf` |
| Absolute column widths | `p{2.6cm}` (and `m`, `b`; `cm`, `mm`, `in`, `pt`, `bp`) becomes `p{0.1633\linewidth}` against the house page's text width, in a spec whose every column is `p`, `m` or `b`: once one column has a width, pandoc gives an `l`, `c` or `r` column none. `em`, `ex` and `*{n}{...}` are left alone | every format |
| The references heading | `--metadata reference-section-title=References` | every format |

**What `raw_tex` costs:** a command pandoc does not know now reaches
LuaLaTeX, and one the thesis's preamble defines stops the pdf. So the
preview loads **the author's preamble file**,
`content/drafts/<topic>/<slug>.preamble.tex` beside the draft or, failing
that, a `preamble.tex` its chapters share. The render names the file
(`[preamble] <path>`), and refuses one that is a symlink out of the
draft's directory, since pandoc reads it with no fence. When the pdf
stops on an undefined command, the error names the command and the file
to define it in, and says an agent leaves the file to the author. A
citation inside a command pandoc keeps raw is not resolved; the error
says to move it out instead. `draft diff` copies the draft's preamble
beside each of its two sides.

## 🕳 Open gaps

- **A `.tex` fragment's `.md` preview prints section numbers its headings
  do not show.** Pandoc's default reader resolves
  `Section~\ref{sec:framing}` to "Section 1.1", while the Markdown writer
  ignores `--number-sections`, so the heading reads "Framing". The
  `tex`/`pdf` preview numbers both.
- **A `.tex` fragment's own `tex`/`pdf` preview resolves citations with
  `--citeproc`, not `--natbib`**, because `thesis-chapter-writer` relies
  on it as the only place the fragment's citations are shown resolved.
