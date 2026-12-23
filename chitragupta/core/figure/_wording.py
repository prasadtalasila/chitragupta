"""The wording rules, `w1` to `w4`, read from a figure's source, since TikZ keeps no label tokens.

Only w4 (no emoji or pictograph) is objective: a thesis without the render's font chain drops the
glyph with only a log warning. Only a `cglab` call gives certain names and glosses; a hand line
break may wrap one phrase. A formula counts as one word.
"""

import re
from dataclasses import dataclass

from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.figure._focal import declaration
from chitragupta.core.figure._rules import Finding
from chitragupta.core.review.figure_layout._scan import path_spans

TAG_WORDS = 3
GLOSS_WORDS = 6
_TITLE_LETTERS = 4

_LOWER_BY_CONVENTION = frozenset(
    {"tikz", "pgf", "pdflatex", "lualatex", "xelatex", "latexmk", "git", "pip", "npm", "make"}
)

_PICTOGRAPHS = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0xFE0F, 0xFE0F))

_CGLAB_RE = re.compile(r"\\cglab\s*(?=\{)")
# Not `node distance=` or another key starting with it.
_NODE_RE = re.compile(r"(?:\\|(?<![\w\\]))node\b(?![\w\s]*=)")
_JOINS_RE = re.compile(r"--|-\||\|-|\bto\b|\bedge\b|\.\.")
# `\textcolor{cgAccent}` is not the word `cgAccent`.
_NOT_TEXT_RE = re.compile(
    r"\\fontsize\s*\{[^{}]*\}\s*\{[^{}]*\}"
    r"|\\(?:textcolor|color|colorbox|hspace|vspace|cite[pt]?|ref|label)\*?"
    r"\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}"
)
# Blanked before asking whether a path joins two points, so `to` in a label or `|-` in a coordinate
# does not count.
_GROUP_RE = re.compile(r"\{[^{}]*\}|\([^()]*\)")
_TOKEN_RE = re.compile(
    r"(?P<math>\$[^$]*\$)|\\texttt\s*\{(?P<tt>[^{}]*)\}|\\\\(?:\[[^\]]*\])?"
    r"|\\[a-zA-Z@]+\*?|\\.|[{}~\s]+|(?P<text>[^\\{}~\s$]+)"
)


@dataclass(frozen=True)
class _Word:
    text: str
    verbatim: bool = False  # a formula, or `\texttt{}`: never case-read

    @property
    def letters(self) -> str:
        return "" if self.verbatim else "".join(c for c in self.text if c.isalpha())

    @property
    def capitalised(self) -> bool:
        """Neither an acronym nor a single letter, which is a symbol or a unit."""
        letters = self.letters
        return len(letters) > 1 and letters[0].isupper() and sum(map(str.isupper, letters)) < 2


def wording_rules(source: str) -> tuple[list[Finding], list[Finding]]:
    """`(objective findings, advisory reports)`."""
    text = strip_comments(source)
    advisory: list[Finding] = []
    for name, gloss in _cglabs(text):
        advisory += _case(name) + _gloss(name, gloss)
    advisory += [finding for tag in _tags(text) for finding in _tag(tag)]
    return _pictographs(text), sorted(advisory, key=lambda f: f.rule)


def words(label: str) -> list[_Word]:
    """Not `_source._label_words`, which counts `$x + 1$` as three words."""
    found = []
    for match in _TOKEN_RE.finditer(_NOT_TEXT_RE.sub(" ", label)):
        if match.group("math"):
            found.append(_Word(match.group("math"), verbatim=True))
        elif match.group("tt") is not None:
            found += [_Word(part, verbatim=True) for part in match.group("tt").split()]
        elif match.group("text") and any(c.isalnum() for c in match.group("text")):
            found.append(_Word(match.group("text")))
    return found


def _shown(label: str) -> str:
    return '"' + " ".join(word.text for word in words(label)) + '"'


def _case(name: str) -> list[Finding]:
    found = words(name)
    if not found:
        return []
    first = found[0]
    lower = len(first.letters) > 1 and first.letters[0].islower()
    if lower and first.text.lower() not in _LOWER_BY_CONVENTION:
        return [Finding("w1-case", _shown(name), "starts lower-case; sentence case capitalises it")]
    later = [
        word for word in found[1:] if len(word.letters) >= _TITLE_LETTERS and not _acronym(word)
    ]
    if later and all(word.capitalised for word in later):
        return [
            Finding(
                "w1-case", _shown(name), "Title Case; sentence case capitalises only the first word"
            )
        ]
    return []


def _acronym(word: _Word) -> bool:
    return sum(map(str.isupper, word.letters)) >= 2


def _gloss(name: str, gloss: str) -> list[Finding]:
    count = len(words(gloss))
    if count <= GLOSS_WORDS:
        return []
    return [
        Finding("w3-gloss", _shown(name), f"{_shown(gloss)}: {count} words, over {GLOSS_WORDS}")
    ]


def _tag(tag: str) -> list[Finding]:
    found = words(tag)
    why = []
    if len(found) > TAG_WORDS:
        why.append(f"{len(found)} words, over {TAG_WORDS}")
    if any(word.capitalised for word in found):
        why.append("capitalised; a tag is lower-case")
    return [Finding("w2-tag", f"tag {_shown(tag)}", "; ".join(why))] if why else []


def _pictographs(text: str) -> list[Finding]:
    found, seen = [], set()
    for name, label, span in _labels(text):
        hits = _hits(label)
        if hits:
            seen.update(range(*span))
            found.append(Finding("w4-pictograph", name or _shown(label), f"{hits} in the label"))
    outside = "".join(char for i, char in enumerate(text) if i not in seen)
    hits = _hits(outside)
    if hits:
        found.append(Finding("w4-pictograph", "figure", f"{hits} outside any node's label"))
    return found


def _hits(text: str) -> str:
    chars = dict.fromkeys(
        char for char in text if any(low <= ord(char) <= high for low, high in _PICTOGRAPHS)
    )
    return ", ".join(f'"{char}" (U+{ord(char):04X})' for char in chars)


def _cglabs(text: str) -> list[tuple[str, str]]:
    """None from a definition (a body holding `#1`)."""
    found = []
    for match in _CGLAB_RE.finditer(text):
        name, end = _group(text, match.end())
        gloss, _ = _group(text, end)
        if "#" not in name + gloss:
            found.append((name, gloss))
    return found


def _tags(text: str) -> list[str]:
    tags = []
    for start, end in path_spans(text):
        body = text[start:end]
        if _JOINS_RE.search(_blanked(body)):
            tags += [label for _, label, _ in _labels(body) if not label.startswith("\\cglab")]
    return tags


def _blanked(body: str) -> str:
    while True:
        emptied = _GROUP_RE.sub(" ", body)
        if emptied == body:
            return body
        body = emptied


def _labels(text: str) -> list[tuple[str, str, tuple[int, int]]]:
    """The word `node` inside a label already read is text, not a node."""
    found, close = [], 0
    for match in _NODE_RE.finditer(text):
        if match.start() < close:
            continue
        _, name, end = declaration(text, match.end())
        if end < len(text) and text[end] == "{":
            label, close = _group(text, end)
            found.append((name, label.strip(), (end, close)))
    return found


def _group(text: str, start: int) -> tuple[str, int]:
    """`("", start)` where none opens there."""
    i = start
    while i < len(text) and text[i].isspace():
        i += 1
    if i >= len(text) or text[i] != "{":
        return "", start
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i + 1 : j], j + 1
    return text[i + 1 :], len(text)
