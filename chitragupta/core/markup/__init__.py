"""What a Markdown or LaTeX text cites, and which of it is prose, read from the text alone. It
imports nothing from the corpus, drafting or review layers. The citation gate decides through this
package, so a change here changes what the gate accepts. The exceptions are `quote_spans.py` and
`tex_comments.py`, which it does not use, and `structure.py` and `_prose_lines.py`, which it must
not: they read headings, by the gate's answer to what is code.
"""
