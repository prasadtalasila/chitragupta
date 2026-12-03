"""Where each of the draft scope's write rows writes, by argument, so the
guard holds it to the bound draft's paths after argparse. A table and not
every path argument, since some path arguments are read (`--baseline`)."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal

from chitragupta.core.policy.draft_paths import DraftPaths, real

# `draft`: the draft or its dossier directory; `draft_if_set`: that, or
# unset; `mirror`: unset, or the rendered mirror; `read`: never written.
Role = Literal["draft", "draft_if_set", "figures_dir", "figure", "figure_paths", "mirror", "read"]

_UNSET_ALLOWED = frozenset({"draft_if_set", "mirror", "read"})


def _roles(**roles: Role) -> Mapping[str, Role]:
    return MappingProxyType(roles)


_DRAFT = _roles(draft="draft")
_LOG = _roles(log="draft")
_BASELINE = _roles(draft="draft", baseline="read")
_LOOK = _roles(figure="figure", draft="draft_if_set", output_dir="mirror")

ROLES: Mapping[int, Mapping[str, Role]] = MappingProxyType(
    {
        **dict.fromkeys((11, 12, 14, 15, 16, 18, 20, 22, 37, 59, 60), _DRAFT),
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
    return found == paths.rendered


def unbound(
    number: int, arguments: Mapping[str, object], paths: DraftPaths
) -> tuple[str, object] | None:
    """The first argument of row `number` that leaves the draft's paths, as
    `(name, value)` with `value` the offending item or None for unset; or
    None when every argument keeps to them."""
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
