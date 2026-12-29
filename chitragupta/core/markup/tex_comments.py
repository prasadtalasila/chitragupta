r"""TeX comment stripping. Every reader of figure source strips comments before matching, or
commented-out drawing code gives a wrong answer. A `%` after a double backslash is misread and left
alone. A leaf module, so its importers cannot form a cycle.
"""

import re

_COMMENT_RE = re.compile(r"(?<!\\)%[^\n]*")


def strip_comments(source: str) -> str:
    return _COMMENT_RE.sub("", source)


def blank_comments(source: str) -> str:
    """Comments as spaces, so a match's offset is the source's."""
    return _COMMENT_RE.sub(lambda match: " " * len(match.group()), source)
