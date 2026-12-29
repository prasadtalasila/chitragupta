"""The `draft style` findings about typesetting: a bare URL shown as prose, and a fenced code line
wider than the page. A verbatim line is one unbreakable box, so nothing downstream fixes it.
"""

import re
from pathlib import Path

from chitragupta.core.markup import code_regions
from chitragupta.core.draft import references_section
from chitragupta.core.draft import citation_gate, style_elements, style_quotes
from chitragupta.core.draft.render_output import _paths
from chitragupta.core.draft.render_output._tables import line_of

RULES = {
    "bare-url": "chitragupta.BareUrl",
    "wide-code-line": "chitragupta.WideCodeLine",
}

# The widest verbatim line that fits under `render()`'s defaults (12pt, 1in); the book page fits
# 79. Re-measure through pandoc's template if the template or font changes.
MAX_CODE_COLUMNS = 76

# Scheme required. The last character is constrained so trailing punctuation is not swallowed.
_URL_RE = re.compile(r"""https?://[^\s<>"']*[^\s<>"'.,;:!?)\]}]""")

# An inline code span holding only a URL is being shown, so it wants a link too. A span with other
# tokens is code, and rewriting it would corrupt the command.
_URL_ONLY_SPAN_RE = re.compile(r"`(https?://[^`\s]+)`")

# Blanked so a correct link's URL is not itself reported.
_LINK_TARGET_RE = re.compile(r"\]\([^)]*\)")
_LINK_DEFINITION_RE = re.compile(r"^[ \t]*\[[^\]]+\]:[ \t]*\S+", re.MULTILINE)
# Nothing prints a comment. `<!-->` and `<!--->` close themselves and an unclosed one is prose, as
# pandoc reads them.
_COMMENT_RE = re.compile(r"<!--(?:-?>|.*?-->)", re.DOTALL)

# In step with `vale.ini`'s `BlockIgnores` (a test feeds both the same texts): reference-list URLs
# come from the ledger. "Further reading" is this check's own addition. A heading is `#` or
# setext, and so is the next one, which ends the section; a setext one follows a blank line.
_TITLE = rf"(?:{references_section.REFERENCE_TITLE}|Further[ \t]+reading)[ \t]*"
_UNDERLINE = r"(?:=+|-+)[ \t]*$"
_REFERENCES_RE = re.compile(
    rf"(?ism)^((?:#{{1,6}}[ \t]*{_TITLE}|{_TITLE}\n{_UNDERLINE})$.*?)"
    rf"(?=\n#+ |\n[ \t]*\n[^\n]*\S[^\n]*\n{_UNDERLINE}|\Z)"
)

# Code bodies come from `markup.code_regions`, not `citation_gate._blank_code`, which includes the
# delimiter lines; an info string cannot overflow.


def _finding(rule: str, match: str, line: int, message: str, repair: str = "edit") -> dict:
    return style_elements.finding(RULES, rule, match, line, message, repair)


def _blank(pattern: "re.Pattern", text: str) -> str:
    """Blanked in place, so line numbers do not move."""
    return pattern.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def _bare_urls(text: str) -> "list[dict]":
    scannable = _blank(_LINK_DEFINITION_RE, _blank(_LINK_TARGET_RE, _blank(_COMMENT_RE, text)))
    scannable = _blank(_REFERENCES_RE, scannable)
    quotes = style_quotes.spans(text, latex=False)
    found = []
    for match in _URL_RE.finditer(scannable):
        if style_quotes.inside(match.start(), quotes):
            continue
        url = match.group(0)
        found.append(
            _finding(
                "bare-url",
                url,
                line_of(text, match.start()),
                f"`{url}` is shown as a bare URL. Write it as a "
                "`[descriptive text](url)` link instead, so the sentence reads "
                "and the PDF has something to click "
                "(docs/writing-standards/page.md §14).",
            )
        )
    return found


def _wide_code_lines(bodies: "list[tuple[int, str]]", why: str) -> "list[dict]":
    """`bodies` are `(first line number, body)` pairs, as `markup.code_regions` returns them."""
    found = []
    for first, body in bodies:
        for index, raw in enumerate(body.split("\n")[:-1]):
            if len(raw.rstrip()) <= MAX_CODE_COLUMNS:
                continue
            found.append(
                _finding(
                    "wide-code-line",
                    raw.strip()[:60],
                    first + index,
                    f"this code line is {len(raw.rstrip())} columns wide, over "
                    f"the {MAX_CODE_COLUMNS} a page fits. {why} "
                    "(docs/writing-standards/page.md §14).",
                    # A wide line may be deliberate, a URL or literal in a block verified to run,
                    # so a person decides.
                    repair="review",
                )
            )
    return found


def findings(draft: Path) -> "list[dict]":
    text = draft.read_text(encoding="utf-8")
    # A `.tex` fragment gets only the width check: its preamble is the user's, and `\url{}` is
    # LaTeX's correct idiom.
    if draft.suffix.lower() not in _paths._MARKDOWN_SUFFIXES:
        return sorted(
            _wide_code_lines(
                code_regions.latex_verbatim_bodies(text),
                "A verbatim environment cannot wrap, and a fragment is `\\input` "
                "into a document whose preamble this pipeline may not change, so "
                "nothing downstream can repair it",
            ),
            key=lambda finding: (finding["line"], finding["rule"]),
        )
    # Width runs on the original text; the URL check on a blanked copy, with URL-only spans'
    # backticks spaced out first so they stay visible.
    prose = citation_gate._blank_code(_URL_ONLY_SPAN_RE.sub(r" \1 ", text))
    found = _bare_urls(prose) + _wide_code_lines(
        code_regions.fenced_bodies(text),
        "A fenced block renders as LaTeX `verbatim`, which wraps only because "
        "the render loads `fvextra`; keeping the line short avoids the "
        "continuation marker a wrap leaves behind",
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
