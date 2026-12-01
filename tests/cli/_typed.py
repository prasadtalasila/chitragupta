import types
import typing
from typing import (
    Annotated,
    Literal,
    NotRequired,
    Required,
    get_args,
    get_origin,
    get_type_hints,
    is_typeddict,
)

SCALARS = {str: (str,), int: (int,), float: (int, float), bool: (bool,), type(None): (type(None),)}
UNIONS = (typing.Union, types.UnionType)


def _bare(hint):
    while get_origin(hint) in (Annotated, NotRequired, Required):
        hint = get_args(hint)[0]
    return hint


def _fields(typed_dict) -> dict:
    return get_type_hints(typed_dict, include_extras=True)


def untyped_regions(hint, path: str = "$") -> list[str]:
    hint = _bare(hint)
    origin, args = get_origin(hint), get_args(hint)
    if hint in SCALARS or origin is Literal:
        return []
    if is_typeddict(hint):
        return [
            found
            for key, field in _fields(hint).items()
            for found in untyped_regions(field, f"{path}.{key}")
        ]
    if origin in UNIONS:
        return [found for arg in args for found in untyped_regions(arg, path)]
    if origin is list and len(args) == 1:
        return untyped_regions(args[0], f"{path}[]")
    if origin is dict and len(args) == 2 and args[0] is str:
        return untyped_regions(args[1], f"{path}{{}}")
    return [f"{path}: {hint!r}"]


def _typed_dict_mismatches(value, hint, path: str) -> list[str]:
    if not isinstance(value, dict):
        return [f"{path}: {type(value).__name__}, not an object"]
    fields = _fields(hint)
    found = [f"{path}.{key}: missing" for key in sorted(hint.__required_keys__ - set(value))]
    found += [f"{path}.{key}: undeclared" for key in sorted(set(value) - set(fields))]
    for key in fields.keys() & value.keys():
        found += mismatches(value[key], fields[key], f"{path}.{key}")
    return found


def _container_mismatches(value, origin, args, path: str) -> list[str]:
    kind = list if origin is list else dict
    if not isinstance(value, kind):
        return [f"{path}: {type(value).__name__}, not a {kind.__name__}"]
    if origin is list:
        return [
            found
            for index, item in enumerate(value)
            for found in mismatches(item, args[0], f"{path}[{index}]")
        ]
    found = [f"{path}: key {key!r} is not a str" for key in value if not isinstance(key, str)]
    for key, item in value.items():
        found += mismatches(item, args[1], f"{path}{{{key}}}")
    return found


def mismatches(value, hint, path: str = "$") -> list[str]:
    hint = _bare(hint)
    origin, args = get_origin(hint), get_args(hint)
    if hint in SCALARS:
        exact = isinstance(value, SCALARS[hint]) and (hint is bool or not isinstance(value, bool))
        return [] if exact else [f"{path}: {value!r} is not {hint.__name__}"]
    if origin is Literal:
        return [] if value in args else [f"{path}: {value!r} is not one of {args}"]
    if is_typeddict(hint):
        return _typed_dict_mismatches(value, hint, path)
    if origin in UNIONS:
        if any(not mismatches(value, arg, path) for arg in args):
            return []
        return [f"{path}: {value!r} matches no member of {hint!r}"]
    if origin in (list, dict):
        return _container_mismatches(value, origin, args, path)
    return [f"{path}: {hint!r} is untyped"]


def keys_seen(value, hint, path: str = "$") -> set[str]:
    hint = _bare(hint)
    origin, args = get_origin(hint), get_args(hint)
    if is_typeddict(hint) and isinstance(value, dict):
        fields = _fields(hint)
        seen = {f"{path}.{key}" for key in value if key in fields}
        for key in fields.keys() & value.keys():
            seen |= keys_seen(value[key], fields[key], f"{path}.{key}")
        return seen
    if origin in UNIONS:
        matching = [arg for arg in args if not mismatches(value, arg)]
        return keys_seen(value, matching[0], path) if matching else set()
    if origin is list and isinstance(value, list):
        return {found for item in value for found in keys_seen(item, args[0], f"{path}[]")}
    if origin is dict and isinstance(value, dict):
        return {
            found for item in value.values() for found in keys_seen(item, args[1], f"{path}{{}}")
        }
    return set()


def keys_declared(hint, path: str = "$") -> set[str]:
    hint = _bare(hint)
    origin, args = get_origin(hint), get_args(hint)
    if is_typeddict(hint):
        declared = set()
        for key, field in _fields(hint).items():
            declared |= {f"{path}.{key}"} | keys_declared(field, f"{path}.{key}")
        return declared
    if origin in UNIONS:
        return {found for arg in args for found in keys_declared(arg, path)}
    if origin is list:
        return keys_declared(args[0], f"{path}[]")
    if origin is dict:
        return keys_declared(args[1], f"{path}{{}}")
    return set()
