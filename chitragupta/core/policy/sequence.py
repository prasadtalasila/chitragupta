"""A line of plain commands joined by `;` or `&&`, which `decide_all` judges
as those commands."""

from chitragupta.core.policy import lines

# Builtins that change what a later command in the same shell reaches.
_SHELL_STATE = frozenset(
    {"cd", "pushd", "popd", "export", "unset", "set", "shopt", "alias", "unalias", "source"}
    | {".", "eval", "exec", "umask", "ulimit", "trap", "hash", "enable", "declare", "typeset"}
    | {"local", "readonly", "function", "builtin", "command", "shift", "getopts", "read"}
)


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


def split(line: str) -> tuple[str, ...] | None:
    """Each command of a line of two or more plain commands joined by `;` or
    `&&`, or None: any other operator, an empty or unplain command, or one
    that changes the shell for the next."""
    if lines.LINE_BREAKS & set(line):
        return None
    parts = tuple(part.strip() for part in _split(line))
    words = [lines.plain(part) if part else None for part in parts]
    if len(parts) < 2 or not all(words):
        return None
    if any(set(lines.names(found[0])) & _SHELL_STATE for found in words if found):
        return None
    return parts
