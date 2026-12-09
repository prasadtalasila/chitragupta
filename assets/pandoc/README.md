# Pandoc filters

`breakable_inline_code.lua` is loaded on every pandoc invocation that can
produce LaTeX/PDF output, via `--lua-filter` in
`chitragupta/core/draft/render_output/_pandoc.py:_pandoc_command()`. It re-escapes
each inline Markdown code span (`` `like/this` ``) with a `\penalty0`
break point after every `/` and `_`, so a long, space-free span -- a URL,
a REST path, a file path -- can wrap instead of bleeding past the right
margin. See the file's own header comment for why pandoc's default
`\texttt{...}` output can't do this on its own.

The filter no-ops (`FORMAT ~= "latex"`) for every other pandoc writer, so
it is safe to pass unconditionally regardless of the render's requested
output format.

`bib_raw_tex_as_text.lua` (#996) is loaded on every render that runs
`--citeproc` (all but `--fragment`, which defers citations to the book's
`bibtex`), right **before** `--citeproc` on the command line and before
`breakable_inline_code.lua`: pandoc runs citeproc and filters in argv
order, this filter rewrites the bibliography citeproc is about to read,
and running it after the breakable filter would turn that filter's
`\penalty0` break nodes into visible text in a `.bib` title's `\texttt`.
pandoc's BibTeX reader turns a command it does not understand into raw
LaTeX, and keeps `$...$` as a math node whose source it prints verbatim;
citeproc carries both into the reference list and the citations, where
under LuaLaTeX a `\directlua{...}` would run. The filter reads every
entry with `pandoc.utils.references` (each `--bibliography` file and the
draft's own `references:` block), turns every raw TeX node in them into
a code span, which every writer escapes, and does the same for a math
node that contains a code-running or file-reaching primitive
(`\directlua`, `\csname`, `\input`, `\write` and the like); plain
mathematics is left as math. A normal entry has no such node after the
reader, so its output is byte-identical with or without the filter. It
rewrites the entries and not citeproc's output because citeproc merges a
citation's prefix and suffix, which the author typed, into the same Cite
node as the `.bib` text: walking that node turned an author's
`[\emph{cf.} @key]` into visible `\emph{cf.}` (#1022).

`drop_csl_path.lua` is loaded wherever `--citeproc` is, straight
after it. `--csl` sets the `csl` metadata field, and the Markdown writer
prints the metadata, so a `.tex` draft rendered to `md` named the style
file: the temporary copy that collapses citation runs, deleted when the
render ends and named anew each run, or else a path on the rendering
machine. citeproc has already formatted the citations by then, so the
field is dropped; no other writer prints it.

`unit_labels.lua` (#1122) is loaded on a `--fragment` render only, via
`chitragupta/core/draft/render_output/_unit_labels.py`, which passes the draft's
stem plus a hyphen as `chitragupta-label-prefix` metadata. It prefixes
every heading label pandoc derived from the heading's text, and every
in-unit link to one, so two book units that both have a "Summary"
section no longer both define `\label{summary}`. An id the author wrote,
as a Markdown `{#id}` or a LaTeX `\label{id}`, is read from the source
file and left alone. Order against the other filters does not matter:
neither of them reads or writes an identifier.
