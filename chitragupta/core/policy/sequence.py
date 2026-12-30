"""A line of plain commands joined by `;` or `&&`, each perhaps with one
trailer, which `decide_all` judges as those commands."""

from chitragupta.core.policy import lines, spelling


# Never inside quotes, unlike `lines.SEPARATOR`: a part may be allowed, so it must be what the shell
# runs, while a deny rule reads every part that some shell could run.
def _split(line: str) -> list[str]:
    parts, start, quote, at = [], 0, None, 0
    while at < len(line):
        char = line[at]
        if quote == "'":
            quote = None if char == "'" else quote
        elif char == "\\":
            at += 1
        elif quote == '"':
            quote = None if char == '"' else quote
        elif char in "'\"":
            quote = char
        elif char == ";" or line.startswith("&&", at):
            parts.append(line[start:at])
            at += 1 if char == ";" else 2
            start = at
            continue
        at += 1
    return [*parts, line[start:]]


def _placed(part: str) -> bool:
    bare = spelling.untrailed(part)
    return bool(part) and (lines.plain(part) or (bare is not None and lines.plain(bare)))


def split(line: str) -> tuple[str, ...] | None:
    """None for any other operator, or an empty or unplain command."""
    if lines.LINE_BREAKS & set(line):
        return None
    parts = tuple(part.strip() for part in _split(line))
    if len(parts) < 2 or not all(_placed(part) for part in parts):
        return None
    return parts
