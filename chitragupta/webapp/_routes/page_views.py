"""The two lists the page draws its forms from, each entry built from its route's own record.
scripts/gen_schemas.py writes them to `read-views.json` and `write-views.json`.
"""

from collections.abc import Collection

from chitragupta.webapp import _routes, corpus, drafts
from chitragupta.webapp._routes._reads import ReadRoute
from chitragupta.webapp._routes._writes import WriteRoute
from chitragupta.webapp._routes.hand_reads import HandRoute

HAND = (corpus, drafts)


def _fields(route: ReadRoute | HandRoute | WriteRoute, names: Collection[str]) -> dict[str, str]:
    renamed = route.renamed or {}
    unknown = sorted(set(renamed) - set(names))
    if unknown:
        raise ValueError(f"{route.path} renames `{unknown[0]}`, which it does not take.")
    return {name: renamed.get(name, name) for name in names}


def read_view(route: ReadRoute | HandRoute) -> dict:
    only = getattr(route, "only", None) or {}
    return {
        "path": route.path,
        "leaf": route.leaf,
        "fields": _fields(route, [name for name in route.names if name not in only]),
        "only": dict(only),
        "single": list(getattr(route, "single", ())),
        "optional": list(getattr(route, "optional", ())),
    }


def read_routes() -> tuple[ReadRoute | HandRoute, ...]:
    found = [route for module in (*_routes.READS, *HAND) for route in module.ROUTES]
    return tuple(sorted(found, key=lambda route: route.path))


def reads() -> list[dict]:
    return [read_view(route) for route in read_routes()]


def write_view(route: WriteRoute) -> dict:
    order = route.order or route.names
    if sorted(order) != sorted(route.names):
        raise ValueError(f"{route.path} orders other fields than it takes.")
    return {
        "path": route.path,
        "leaf": route.leaf,
        "label": route.label,
        "fields": _fields(route, order),
        "only": {},
        "single": [],
        "optional": [],
        "files": list(route.files),
        "unprinted": list(route.unprinted),
        "beside": route.beside,
        # A tier-4 route: the page posts it only through its confirmation.
        "confirm": route.mode == "authored",
    }


def write_routes() -> tuple[WriteRoute, ...]:
    modules = (*_routes.WRITES, *_routes.AUTHORED)
    found = [route for module in modules for route in module.ROUTES]
    return tuple(sorted(found, key=lambda route: route.path))


def writes() -> list[dict]:
    return [write_view(route) for route in write_routes() if route.label is not None]
