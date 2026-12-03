"""How a BibTeX author field divides into names, and a name into given
and family name.

The one copy of a grammar `bib_reader`, `references_ieee` and the
ledger's `authors` each read (#234): extending one copy alone would make
the ledger and the rendered bibliography disagree about an author,
silently.

Stdlib-only and import-free: the references path is tier 1 under bare
python3, while `bib_reader` needs bibtexparser.
`tests/cli/draft/test_references.py::test_runs_with_bare_system_python3` enforces
it.
"""


def split_name(name: str) -> tuple[str, str]:
    """`name` as `(given, family)`.

    "Doe, Jane" -> ("Jane", "Doe"); "Jane Doe" -> ("Jane", "Doe");
    "Cher" -> ("", "Cher").

    `name` is expected already stripped (both callers strip it). `von`
    particles, `Jr.` suffixes and the three-part form are not handled; a
    change to that belongs here, once.
    """
    if "," in name:
        last, first = (p.strip() for p in name.split(",", 1))
    else:
        parts = name.rsplit(" ", 1)
        first, last = (parts[0], parts[1]) if len(parts) == 2 else ("", parts[0])
    return first, last


def split_authors(field: str) -> tuple[list[str], bool]:
    """`field`'s names, and whether it ended in BibTeX's "and others",
    which is dropped. The split is on an "and" between whitespace outside
    braces: bibtexparser keeps line wraps, and a braced corporate name is
    one unit."""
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
    end = at + 3
    return (
        field.startswith("and", at)
        and 0 < at
        and end < len(field)
        and field[at - 1].isspace()
        and field[end].isspace()
    )


def full_name(name: str) -> str:
    """One name as "Given Family", a braced corporate name without its braces."""
    name = name.strip()
    if name.startswith("{") and name.endswith("}"):
        return name[1:-1].strip()
    return " ".join(part for part in split_name(name) if part)
