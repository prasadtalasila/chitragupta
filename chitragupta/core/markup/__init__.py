"""What a Markdown or LaTeX text cites, and which of it is prose, read from the text alone. It
imports nothing from the corpus, drafting or review layers. The citation gate decides through this
package, so a change here changes what the gate accepts. `_prose_lines.py` is the exception: only
readers of headings use it, and the gate must not.
"""
