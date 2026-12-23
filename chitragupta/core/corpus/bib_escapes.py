r"""The `file` field as reference managers escape it (#964): `:`, `;` and `\` are escaped in
`Desc:path:mimetype` triples, so a Windows path arrives as `C\:\\Users...` and a split on a bare `:`
loses it. Stdlib-only, so a bare-python caller can read a stored field.
"""

import re

# Exactly the three escapes exporters write; `\\n` stays a backslash and n.
_ESCAPE = re.compile(r"\\([\\:;])")


def split_unescaped(value: str, sep: str) -> list[str]:
    r"""A scan, not a lookbehind split: `(?<!\\):` misreads `\\:` (escaped backslash, then a
    separator), the drive-letter shape. Escapes are kept.
    """
    pieces, current = [], []
    chars = iter(value)
    for char in chars:
        if char == "\\":
            current.append(char + next(chars, ""))
        elif char == sep:
            pieces.append("".join(current))
            current = []
        else:
            current.append(char)
    pieces.append("".join(current))
    return pieces


def unescape(value: str) -> str:
    return _ESCAPE.sub(r"\1", value)


def attachments(file_field: str) -> list[tuple[str, str] | None]:
    """`None` stands for an attachment that is not `Desc:path:mimetype`. The path is everything
    between the first and the last part, so an unescaped drive colon still lands in the path.
    """
    found: list[tuple[str, str] | None] = []
    for attachment in split_unescaped(file_field, ";"):
        parts = split_unescaped(attachment, ":")
        if len(parts) < 3:
            found.append(None)
            continue
        found.append((unescape(":".join(parts[1:-1])), unescape(parts[-1])))
    return found
