"""How a BibTeX author field divides into names, and a name into given and family name. The one copy
of this grammar: a second would let the ledger and the rendered bibliography disagree about an
author. Stdlib-only and import-free, since the references path runs under bare python3.
"""


def split_name(name: str) -> tuple[str, str]:
    """`name` as `(given, family)`; "Cher" is ("", "Cher"). Expects a stripped name. `von`
    particles, `Jr.` suffixes and the three-part form are not handled.
    """
    if "," in name:
        last, first = (p.strip() for p in name.split(",", 1))
    else:
        parts = name.rsplit(" ", 1)
        first, last = (parts[0], parts[1]) if len(parts) == 2 else ("", parts[0])
    return first, last


def split_authors(field: str) -> tuple[list[str], bool]:
    """`field`'s names, and whether it ended in BibTeX's "and others", which is dropped. The split
    is on an "and" outside braces, across line wraps: a braced corporate name is one unit.
    """
    names, depth, start = [], 0, 0
    for at, char in enumerate(field):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if depth == 0 and _is_and(field, at):
            names.append(field[start:at])
            start = at + 3
    names.append(field[start:])
    names = [name.strip() for name in names if name.strip()]
    truncated = bool(names) and names[-1].lower() == "others"
    return (names[:-1] if truncated else names), truncated


def _is_and(field: str, at: int) -> bool:
    """In any case, as BibTeX reads it."""
    end = at + 3
    return (
        field[at:end].lower() == "and"
        and 0 < at
        and end < len(field)
        and field[at - 1].isspace()
        and field[end].isspace()
    )


def is_braced(name: str) -> bool:
    """Wholly one braced group, as a corporate author is: `{\\'E}mile {Zola}` is not."""
    depth = 0
    for at, char in enumerate(name):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if depth == 0:
            return at > 0 and at == len(name) - 1
    return False


def full_name(name: str) -> str:
    name = name.strip()
    if name.startswith("{") and name.endswith("}"):
        return name[1:-1].strip()
    return " ".join(part for part in split_name(name) if part)
