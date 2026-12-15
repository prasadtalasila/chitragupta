"""Figure, table and equation ids: which a text declares, which it cites,
and the renames that keep a carried table's or equation's id unique in its
target. Every pattern is the renderer's own, so each reads the text as
the renderer does, line by line with no `\r`."""

from pathlib import PurePosixPath

from chitragupta.core.draft.carry.refs import _swap
from chitragupta.core.draft.carry.selection import by_line, lf
from chitragupta.core.draft.render_output import _equation_captions, _tables
from chitragupta.core.draft.render_output._figure_captions import _FIGUREREF_RE
from chitragupta.core.draft.render_output._figures import _FIGURE_MARKER_MD_RE

Ref = tuple[str, str]

_DECLARES = {"table": _tables._MARKER_RE, "equation": _equation_captions._MARKER_RE}
_CITES = {
    "figure": _FIGUREREF_RE,
    "table": _tables._REF_RE,
    "equation": _equation_captions._REF_RE,
}


def declared(text: str) -> list[Ref]:
    text = lf(text)
    found = [("figure", PurePosixPath(ref).name) for ref in _FIGURE_MARKER_MD_RE.findall(text)]
    for kind, pattern in _DECLARES.items():
        found += [(kind, match.group("id")) for match in pattern.finditer(text)]
    return list(dict.fromkeys(found))


def cited(text: str) -> list[Ref]:
    return list(
        dict.fromkeys(
            (kind, match.group("id"))
            for kind, pattern in _CITES.items()
            for match in pattern.finditer(lf(text))
        )
    )


def named(ref: Ref) -> str:
    return f"{ref[0]} {ref[1]}"


def without_refs(text: str, ref: Ref) -> str:
    kind, ident = ref
    return _CITES[kind].sub(lambda m: "" if m.group("id") == ident else m.group(0), text)


def _renamed(text: str, kind: str, old: str, new: str) -> str:
    text = by_line(_swap(_DECLARES[kind], "id", old, new))(text)
    return _swap(_CITES[kind], "id", old, new)(text)


def unique(text: str, target_text: str) -> tuple[str, list[str]]:
    """`text` with each table and equation id the target already declares
    given the first free `-N`, and the references inside `text` following."""
    taken = set(declared(target_text))
    carried = declared(text)
    renames = []
    for kind, ident in carried:
        if kind == "figure" or (kind, ident) not in taken:
            continue
        number = 2
        while (kind, f"{ident}-{number}") in taken or (kind, f"{ident}-{number}") in carried:
            number += 1
        new = f"{ident}-{number}"
        text = _renamed(text, kind, ident, new)
        taken.add((kind, new))
        renames.append(f"The carried {kind} {ident} is {new}: the target declares {ident} already.")
    return text, renames
