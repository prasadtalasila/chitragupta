"""The shipped catalogue with the author's own techniques, and what a shape holds."""

import os
import tomllib
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import config
from chitragupta.core.profile._fields import Fault
from chitragupta.core.profile._mistake import Mistake, mistakes
from chitragupta.core.profile._shape import Shape, shapes
from chitragupta.core.profile._technique import Alias, Strain, Technique, rules, techniques
from chitragupta.core.refusals import EnvironmentRefused

__all__ = [
    "Alias",
    "Catalogue",
    "CatalogueError",
    "Fault",
    "Mistake",
    "Shape",
    "Strain",
    "Technique",
    "load",
    "steps",
    "technique",
    "unsuited",
    "with_own",
]

SHAPES = "shapes"
MISTAKES = "mistakes"
RULES = "rules"


class CatalogueError(EnvironmentRefused):
    """The shipped files are broken, which only a damaged install or an edit of them can do."""


class Catalogue(NamedTuple):
    """`pages` maps a file's stem to the ids it holds, in order. `rules` has the text of each rule
    that a shipped technique strains.
    """

    techniques: dict[str, Technique]
    aliases: dict[str, Alias]
    shapes: dict[str, Shape]
    mistakes: dict[str, Mistake]
    pages: dict[str, tuple[str, ...]]
    rules: dict[str, str]


def _raw(path: Path) -> dict[str, object]:
    try:
        return tomllib.loads(path.read_bytes().decode("utf-8-sig"))
    except UnicodeDecodeError as exc:
        raise CatalogueError(f"{path} is not UTF-8 text; save it as UTF-8.") from exc
    # tomllib lets a plain ValueError or a RecursionError out of a freak value.
    except (ValueError, RecursionError, OSError) as exc:
        raise CatalogueError(f"{path} could not be read as TOML: {exc}") from exc


def _sound[Entry](path: Path, found: dict[str, Entry], faults: list[Fault]) -> dict[str, Entry]:
    if faults:
        raise CatalogueError(f"{path}: " + " ".join(each.text for each in faults))
    return found


def load(directory: Path | None = None) -> Catalogue:
    root = config.CATALOGUE_DIR if directory is None else directory
    entries: dict[str, Technique | Alias] = {}
    pages: dict[str, tuple[str, ...]] = {}
    held = mistakes(_raw(root / f"{MISTAKES}.toml"))
    wrong = _sound(root / f"{MISTAKES}.toml", *held)
    for path in sorted(root.glob("*.toml")):
        if path.stem in (SHAPES, MISTAKES, RULES):
            continue
        found = _sound(path, *techniques(_raw(path)))
        for key in found:
            if key in entries or key in wrong:
                raise CatalogueError(f"{path}: [{key}] is in two files.")
        entries.update(found)
        pages[path.stem] = tuple(found)
    path = root / f"{SHAPES}.toml"
    loaded = Catalogue(
        techniques={key: each for key, each in entries.items() if isinstance(each, Technique)},
        aliases={key: each for key, each in entries.items() if isinstance(each, Alias)},
        shapes=_sound(path, *shapes(_raw(path))),
        mistakes=wrong,
        pages=pages,
        rules=_sound(root / f"{RULES}.toml", *rules(_raw(root / f"{RULES}.toml"))),
    )
    _joined(loaded, root)
    return loaded


def _joined(loaded: Catalogue, root: Path) -> None:
    for alias in loaded.aliases.values():
        if alias.target not in loaded.techniques:
            raise CatalogueError(f"{root}: [{alias.id}] points to {alias.target}, no technique.")
    for shape in loaded.shapes.values():
        for step in shape.steps:
            if step not in loaded.shapes and technique(loaded, step) is None:
                raise CatalogueError(f"{root}: [{shape.id}] has a step {step}, which is nowhere.")
    for key in loaded.shapes:
        _refuse_a_loop(loaded, key, (), root)


def _refuse_a_loop(loaded: Catalogue, key: str, above: tuple[str, ...], root: Path) -> None:
    if key in above:
        raise CatalogueError(f"{root}: [{key}] reaches itself through its steps.")
    for step in loaded.shapes[key].steps:
        if step in loaded.shapes:
            _refuse_a_loop(loaded, step, (*above, key), root)


def _own(path: Path) -> Mapping[str, object]:
    if path.is_symlink():
        raise CatalogueError(f"{path} is a symlink; it is read only as a real file.")
    if not config.resolves_inside(path, config.CONTENT_DIR):
        raise CatalogueError(f"{path} lies outside the content folder, and is not read.")
    return _raw(path)


def with_own(catalogue: Catalogue, path: Path | None = None) -> tuple[Catalogue, list[Fault]]:
    """A broken file or entry is a fault and never a refusal: the shipped techniques still serve."""
    place = config.OWN_TECHNIQUES_PATH if path is None else path
    if not os.path.lexists(place):
        return catalogue, []
    try:
        found, faults = techniques(_own(place), own=True)
    except CatalogueError as exc:
        return catalogue, [Fault("", str(exc))]
    mine = {key: each for key, each in found.items() if isinstance(each, Technique)}
    return catalogue._replace(techniques=catalogue.techniques | mine), faults


def _target(catalogue: Catalogue, key: str) -> str:
    alias = catalogue.aliases.get(key)
    return key if alias is None else alias.target


def technique(catalogue: Catalogue, key: str) -> Technique | None:
    return catalogue.techniques.get(_target(catalogue, key))


def _opened(catalogue: Catalogue, shape_id: str) -> Iterator[Technique | Shape]:
    """Every technique in order, and each inner shape after its own steps."""
    for step in catalogue.shapes[shape_id].steps:
        if step in catalogue.shapes:
            yield from _opened(catalogue, step)
        else:
            yield catalogue.techniques[_target(catalogue, step)]
    yield catalogue.shapes[shape_id]


def steps(catalogue: Catalogue, shape_id: str) -> tuple[Technique, ...]:
    return tuple(each for each in _opened(catalogue, shape_id) if isinstance(each, Technique))


def _reason(each: Technique | Shape, genre: str) -> str | None:
    if isinstance(each, Shape):
        return each.unsuited.get(genre)
    return each.because if each.fit[genre] == "must not" else None


def unsuited(catalogue: Catalogue, shape_id: str, genre: str) -> tuple[str, ...]:
    """Why the shape does not suit the genre; empty when it does."""
    said = (
        f"{each.id} {each.name}: {reason}"
        for each in _opened(catalogue, shape_id)
        if (reason := _reason(each, genre)) is not None
    )
    return tuple(dict.fromkeys(said))
