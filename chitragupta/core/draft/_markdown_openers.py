"""The line shapes that open a block in pandoc's Markdown, for `_markdown_inert.py`."""

import re

# At most one attribute block or word may follow; more makes it an inline code span to pandoc.
FENCE_RE = re.compile(r"(`{3,}|~{3,})[ \t]*(?:\{[^}\n]*\}|\S+)?[ \t]*\r?$")
# A citation command inside is live in a LaTeX render, so not blanked.
RAW_TEX_RE = re.compile(r"\{=(?:latex|tex)\}")
# A false match costs only a larger indent; a miss would read indented paragraphs as code.
ITEM_RE = re.compile(
    r"(?:[-*+]|\d{1,9}[.)]|#[.)]|\(\d{1,9}\)|[A-Za-z][.)]|\([A-Za-z]\)"
    r"|[ivxlcdmIVXLCDM]+[.)]|\([ivxlcdmIVXLCDM]+\)|\(@[\w-]*\)|@[\w-]*[.)]|[:~])(?=[ \t]|$)"
)
# Pandoc reads a bullet list before a setext heading, and every other list after one.
BULLET_RE = re.compile(r"[-*+](?=[ \t]|$)")
# A label they define makes `@label` outside a bracketed citation an example reference, not a
# citation.
EXAMPLE_RE = re.compile(r"\(@([\w-]+)\)|@([\w-]+)[.)]")
# Read by pandoc before a list item. Deliberately broad: a missed label only over-reports.
UNDERLINE_RE = re.compile(r"[ \t|:+]*[-=][-=|:+ \t]*\r?$")
DEFINITION_RE = re.compile(r"[:~](?=[ \t])")
FOOTNOTE_RE = re.compile(r"\[\^[^\]\s]+\]:")
ATX_RE = re.compile(r"#{1,6}(?=[ \t]|$)")
# A rule, which pandoc tries before a list marker: `-   ---` is a rule.
RULE_RE = re.compile(r"([-*_])(?:[ \t]*\1){2,}[ \t]*\r?$")
# Not prose, unless the label is a citation (`[@k]: x` cites `k`).
REFERENCE_RE = re.compile(
    r"\[(?![\^@]|-@)[^\]\n]+\]:[ \t]*(?:<[^>\n]*>|\S+)"
    r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^)\n]*\)))?[ \t]*\r?$"
)
# The opening tag must be whole on its line: `<pre` alone is prose.
RAW_BLOCK_RE = re.compile(r"<(pre|script|style|textarea)(?:[ \t][^>\n]*)?>", re.IGNORECASE)


def interrupts_lazily(text: str, chars: int, listed: bool) -> bool:
    """Whether a line that is not indented into an item still ends it."""
    if listed:
        # A rule is not a list marker to pandoc, so `- - -` here can be a table's border.
        return bool(ITEM_RE.match(text, chars)) and not RULE_RE.match(text, chars)
    return bool(DEFINITION_RE.match(text, chars) or FOOTNOTE_RE.match(text, chars))
