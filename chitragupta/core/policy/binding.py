"""Where each of the draft scope's write rows writes, by argument, so the guard holds it to the
bound draft's paths after argparse. A table, since some path arguments are only read (`--baseline`).
"""

import re
from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal

from chitragupta.core.policy import lines
from chitragupta.core.policy.draft_paths import DraftPaths, real

# `draft`: the draft or its dossier directory; `draft_if_set`: that, or
# unset; `mirror`: unset, or the rendered mirror; `read`: never written;
# `own_file`: unset, a name that is no file (a snapshot), or a file among the draft's own paths,
# since the command copies it into the draft's review folder.
Role = Literal[
    "draft", "draft_if_set", "figures_dir", "figure", "figure_paths", "mirror", "read", "own_file"
]

_UNSET_ALLOWED = frozenset({"draft_if_set", "mirror", "read", "own_file"})
_UNWRITTEN = frozenset({"read", "own_file"})


def _roles(**roles: Role) -> Mapping[str, Role]:
    return MappingProxyType(roles)


_DRAFT = _roles(draft="draft")
_LOG = _roles(log="draft")
_BASELINE = _roles(draft="draft", baseline="read")
_DIFF = _roles(draft="draft", against="own_file")
_LOOK = _roles(figure="figure", draft="draft_if_set", output_dir="mirror")

ROLES: Mapping[int, Mapping[str, Role]] = MappingProxyType(
    {
        **dict.fromkeys(
            (11, 12, 14, 15, 16, 18, 20, 22, 37, 100, 109, 115, 116, 117, 136, 154, 155, 156, 172),
            _DRAFT,
        ),
        59: _DIFF,
        60: _DIFF,
        34: _LOG,
        36: _LOG,
        38: _roles(draft="draft", output_dir="mirror"),
        39: _roles(input_path="draft", output_dir="mirror", csl="read", index_terms="read"),
        **dict.fromkeys((61, 64, 68, 70, 72, 74, 76, 78), _DRAFT),
        **dict.fromkeys((81, 82, 84, 85), _BASELINE),
        91: _roles(paths="figure_paths"),
        93: _roles(figures_dir="figures_dir"),
        94: _LOOK,
        95: _LOOK,
    }
)


def _single(role: Role, value: object, paths: DraftPaths) -> bool:
    found = real(str(value))
    if role in ("draft", "draft_if_set"):
        return found in (paths.draft, paths.dossier)
    if role == "figures_dir":
        return found == paths.figures
    if role == "figure":
        return found.parent == paths.figures
    if role == "figure_paths":
        return found.is_relative_to(paths.figures)
    if role == "own_file":
        return not found.is_file() or _inside(paths, found)
    return found == paths.rendered


def unbound(
    number: int, arguments: Mapping[str, object], paths: DraftPaths
) -> tuple[str, object] | None:
    """`(name, value)` of the first argument that leaves the draft's paths, `value` None when unset;
    None when all keep to them.
    """
    for name, role in ROLES[number].items():
        value = arguments.get(name)
        if role == "read" or (not value and role in _UNSET_ALLOWED):
            continue
        if not value:
            return name, None
        items = value if role == "figure_paths" else [value]
        for item in items:
            if not _single(role, item, paths):
                return name, item
    return None


# An option name alone: a value attached any other way (`-o../x`) is a path.
_OPTION = re.compile(r"-[A-Za-z]|--[A-Za-z][A-Za-z0-9-]*")
_PATHLIKE = re.compile(r"[/\\~$]|^\.")
WRITE_OPTIONS = frozenset(
    "--" + name.replace("_", "-")
    for roles in ROLES.values()
    for name, role in roles.items()
    if role not in _UNWRITTEN
)


def _inside(paths: DraftPaths, found) -> bool:
    kept = (paths.dossier, paths.figures, paths.rendered, paths.review)
    return found == paths.draft or any(found.is_relative_to(d) for d in kept)


# No write argument has a short form; one would be read as a write.
def _writes(option: str) -> bool:
    return len(option) == 2 or any(lines.abbreviates(option, name) for name in WRITE_OPTIONS)


# Fails closed: argparse is not imported here, so a word is held to the
# draft's paths unless it is an option's name, or a value with no path
# character after an option that names no write.
def words_kept(paths: DraftPaths, root, words: tuple[str, ...]) -> bool:
    after = ""
    for word in words:
        name, equals, value = word.partition("=")
        option = _OPTION.fullmatch(name)
        if option and not equals:
            after = name
            continue
        held, after = (value, name) if option else (word, after)
        loose = after and not _writes(after) and not _PATHLIKE.search(held)
        if not loose and not _inside(paths, real(root / held)):
            return False
        after = ""
    return True
