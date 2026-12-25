"""The line shapes that open a block in pandoc's Markdown, for `_markdown_inert.py`."""

import bisect
import re

# Pandoc's grammar after the opener: a raw attribute, or a word holding no backtick or brace and
# then an attribute block. Anything else is no fence, and a tilde line is then prose.
_NAME = r"[^\W\d_][\w\-:.]*"
_CHAR = r"(?:\\[^\n]|[^\n\\]|\\(?=\n|$))"
_QUOTED = rf"(?>\"(?!\s){_CHAR}{_CHAR}*?\"|'(?!\s){_CHAR}{_CHAR}*?')"
_ATTRIBUTE = rf"(?>#[\w\-:.]+|\.{_NAME}|{_NAME}=(?>{_QUOTED}|\"\"|''|[^ \t\n\r}}]*)|-)"
FENCE_RE = re.compile(
    r"(`{3,}|~{3,})[ \t]*(?:\{[ \t]*=[\w-]+[ \t]*\}"
    rf"|[^\s`{{}}]*+[ \t]*+(?:\{{[ \t]*+(?:{_ATTRIBUTE}[ \t]*+)*+\}})?)[ \t]*\r?$"
)
# A citation command inside is live in a LaTeX render, so not blanked.
RAW_TEX_RE = re.compile(r"\{=(?:latex|tex)\}")
# A false match costs only a larger indent; a miss would read indented paragraphs as code.
MARKER = (
    r"[-*+]|\d{1,9}[.)]|#[.)]|\(\d{1,9}\)|[A-Za-z][.)]|\([A-Za-z]\)"
    r"|[ivxlcdmIVXLCDM]+[.)]|\([ivxlcdmIVXLCDM]+\)|\(@[\w-]*\)|@[\w-]*[.)]|[:~]"
)
ITEM_RE = re.compile(rf"(?:{MARKER})(?=[ \t]|$)")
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


def is_definition(rest: str, columns: int) -> bool:
    """Pandoc's definition marker has at most two spaces before it."""
    return columns < 3 and bool(DEFINITION_RE.match(rest))


def interrupts_lazily(text: str, chars: int, listed: bool) -> bool:
    """Whether a line that is not indented into an item still ends it."""
    if listed:
        # A rule or a definition marker is not a list marker to pandoc, so `- - -` here can be a
        # table's border.
        return bool(ITEM_RE.match(text, chars)) and not (
            RULE_RE.match(text, chars) or DEFINITION_RE.match(text, chars)
        )
    return bool(is_definition(text[chars:], chars) or FOOTNOTE_RE.match(text, chars))


# Container markers that may stand before a block on its line.
# Disjoint and atomic: overlapping alternatives under a repeat backtrack exponentially.
_PREFIX = (
    r"(?:(?>(?:>|[-*+:~]|[A-Za-z0-9]{1,9}[.)]|\([A-Za-z0-9]{1,9}\)|\(?@[\w-]*[.)])(?=[ \t<]))"
    r"[ \t]*+)*+"
)
_LINE_COMMENT_RE = re.compile(rf"^{_PREFIX}<!--", re.MULTILINE)
_UNDERLINE_RE = re.compile(r"(?:>[ \t]*)*(?:=+|-+)[ \t]*\r?")
_SELF_CLOSED_RE = re.compile(r"-?>")
_SPACES_RE = re.compile(r"[ \t]*")
# A line that would make the one above it a heading, a table's header or a term.
_FOLLOWER_RE = re.compile(r"[ \t>]*+(?:[-=|:+][-=|:+ \t]*\r?$|[:~][ \t])")
_BROKEN_END_RE = re.compile(r"--(?:\s+|!)>")


class _CommentEnds:
    """Each `-->` and broken end found once, so a run of unclosed openers stays linear."""

    def __init__(self, text: str) -> None:
        self._text = text
        self._closers = [match.end() for match in re.finditer("-->", text)]
        self._broken = [match.start() for match in _BROKEN_END_RE.finditer(text)]

    def end(self, start: int) -> "int | None":
        """Where the comment opening at `start` ends; None when unclosed or broken."""
        empty = _SELF_CLOSED_RE.match(self._text, start + 4)
        if empty:
            return empty.end()
        k = bisect.bisect_left(self._closers, start + 7)
        if k == len(self._closers):
            return None
        b = bisect.bisect_left(self._broken, start + 4)
        if b < len(self._broken) and self._broken[b] < self._closers[k] - 3:
            return None
        return self._closers[k]


def _line(text: str, pos: int) -> str:
    """The line holding `pos`, without its line break; "" past the end."""
    end = text.find("\n", pos)
    return text[text.rfind("\n", 0, pos) + 1 : len(text) if end < 0 else end]


def _reads_the_same(text: str, match: "re.Match", rest: int) -> bool:
    """Whether the second reading would read the comment's block as the first does, so need not
    run: the comment opens a top-level block, and what follows it is a blank line or a prose line
    starting with a letter that opens no block and carries no underline, border or definition.
    """
    if match.end() - match.start() != 4:
        return False
    end = text.find("\n", rest) % (len(text) + 1)
    first = text[rest:end]
    if not first.strip(" \t\r"):
        end = text.find("\n", end + 1) % (len(text) + 1)
        first = _line(text, end - 1) if end > rest + len(first) + 1 else ""
    if match.start() and _line(text, match.start() - 1).strip(" \t\r"):
        return False
    if not first.strip(" \t\r"):
        return True
    below = _line(text, end + 1) if end < len(text) else ""
    return first[0].isalpha() and not ITEM_RE.match(first) and not _FOLLOWER_RE.match(below)


def comment_blocks_split(text: str) -> str:
    """`text` as pandoc's blocks see it when a line opens with a closed comment: a raw block, and
    the rest of the line after it a new block. Offsets are kept: the comment becomes spaces, and the
    character before the rest a line break. A setext underline after a comment that closes on its
    own line makes a heading instead.
    """
    chars = list(text)
    ends = _CommentEnds(text)
    done = 0
    for match in _LINE_COMMENT_RE.finditer(text):
        start = match.end() - 4
        stop = None if start < done else ends.end(start)
        if stop is None:
            continue
        eol = text.find("\n", start) % (len(text) + 1)
        underline = text[eol + 1 : text.find("\n", eol + 1) % (len(text) + 1)]
        if stop <= eol and _UNDERLINE_RE.fullmatch(underline):
            continue
        rest = _SPACES_RE.match(text, stop).end()
        if _reads_the_same(text, match, rest):
            continue
        # An opener inside a span already blanked closes there too: skipping it keeps this linear.
        done = rest
        chars[start:rest] = [char if char == "\n" else " " for char in text[start:rest]]
        if rest < len(text) and text[rest] not in "\r\n":
            chars[rest - 1] = "\n"
    return "".join(chars)
