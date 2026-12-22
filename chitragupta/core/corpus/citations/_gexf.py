"""`citation-network.gexf` to a checked `Network`."""

import math
import re
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from xml.etree import ElementTree

from chitragupta.core.refusals import Refusal

FORMAT = "cg-citation-network"
VERSION = "1"
MAX_MB = 64
KINDS = ("corpus", "external")

# Unicode category Cc and the bidirectional controls: they can rewrite a terminal
# line. Zero-width joiners are left out, since some scripts need them.
UNPRINTABLE = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")

Value = str | int | float | bool

# One entry. The lock is held across the parse: webapp reads run in threads.
_CACHE: "dict[tuple[Path, int, int], Network]" = {}
_LOCK = threading.Lock()


class CitationNetworkError(Refusal, RuntimeError):
    """The file exists but cannot be used. A missing file is not an error."""


class _Unusable(Exception):
    """What is wrong with the file; `read_network` puts the path in front."""


@dataclass(frozen=True)
class Network:
    """Cached and shared between threads, so every mapping is read-only."""

    attributes: Mapping[str, str]  # title -> GEXF type, in file order
    labels: Mapping[str, str]
    nodes: Mapping[str, Mapping[str, Value]]  # an unknown value is absent
    edges: tuple[tuple[str, str], ...]  # (citing, cited)
    built: str | None
    record: Mapping[str, str]


@dataclass(frozen=True)
class _Attribute:
    title: str
    type: str
    default: str


def read_network(path: Path) -> Network | None:
    """None when there is no such file; CitationNetworkError when it is unusable."""
    with _LOCK:
        try:
            found = path.stat()
            key = (path, found.st_mtime_ns, found.st_size)
            if key not in _CACHE:
                network = _parse(_text(path, found.st_size))
                _CACHE.clear()
                _CACHE[key] = network
            return _CACHE[key]
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise CitationNetworkError(f"{path} could not be read: {exc.strerror}") from exc
        except _Unusable as exc:
            # A reason can quote the file, and it is printed as it is.
            raise CitationNetworkError(f"{path} {UNPRINTABLE.sub(' ', str(exc))}") from exc


def _text(path: Path, size: int) -> str:
    if size > MAX_MB * 1024 * 1024:
        raise _Unusable(f"is larger than {MAX_MB} MB")
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _Unusable(f"is not UTF-8: {exc}") from exc
    # Search all of it, and parse this same string rather than the bytes: a
    # comment or a declared encoding could otherwise hide an entity bomb.
    if "<!DOCTYPE" in text:
        raise _Unusable("has a DOCTYPE, which chitragupta does not read")
    return text


def _parse(text: str) -> Network:
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise _Unusable(f"is not valid XML: {exc}") from exc
    record = _record(root)
    declared = _attributes(root)
    labels: dict[str, str] = {}
    nodes: dict[str, Mapping[str, Value]] = {}
    for node in root.iterfind("{*}graph/{*}nodes/{*}node"):
        name = node.get("id")
        if not name:
            raise _Unusable("has a paper with no ID")
        if name in nodes:
            raise _Unusable(f"lists {name} twice")
        labels[name] = node.get("label") or name
        nodes[name] = MappingProxyType(_values(name, node, declared))
    return Network(
        attributes=MappingProxyType({each.title: each.type for each in declared.values()}),
        labels=MappingProxyType(labels),
        nodes=MappingProxyType(nodes),
        edges=_edges(root, nodes),
        built=root.find("{*}meta").get("lastmodifieddate"),
        record=MappingProxyType(record),
    )


def _record(root: ElementTree.Element) -> dict[str, str]:
    lines = root.findtext("{*}meta/{*}description", "").splitlines()
    pairs = (line.partition("=") for line in lines)
    record = {key.strip(): value.strip() for key, _, value in pairs}
    if record.get("format") != FORMAT:
        raise _Unusable("was not written by chitragupta-importer")
    version = record.get("version", "unknown")
    if version != VERSION:
        raise _Unusable(f"is format version {version}; this chitragupta reads version {VERSION}")
    return record


def _attributes(root: ElementTree.Element) -> dict[str, _Attribute]:
    declared: dict[str, _Attribute] = {}
    titles: set[str] = set()
    for element in root.iterfind("{*}graph/{*}attributes[@class='node']/{*}attribute"):
        number, title = element.get("id"), element.get("title")
        if not title:
            raise _Unusable("declares an attribute with no title")
        if UNPRINTABLE.search(title):
            raise _Unusable("declares an attribute with an unprintable title")
        if not number:
            raise _Unusable(f"declares {title} with no ID")
        if title in titles:
            raise _Unusable(f"declares {title} twice")
        if number in declared:
            raise _Unusable(f"declares attribute ID {number} twice")
        titles.add(title)
        declared[number] = _Attribute(
            title, element.get("type", "string"), element.findtext("{*}default", "").strip()
        )
    return declared


def _values(
    name: str, node: ElementTree.Element, declared: Mapping[str, _Attribute]
) -> dict[str, Value]:
    elements = node.findall("{*}attvalues/{*}attvalue")
    given = {each.get("for", ""): each.get("value", "").strip() for each in elements}
    if len(given) < len(elements):
        raise _Unusable(f"gives {name} one attribute twice")
    if not given.keys() <= declared.keys():
        raise _Unusable("has a value for an attribute it does not declare")
    values = {
        attribute.title: _typed(attribute, raw)
        for number, attribute in declared.items()
        if (raw := given.get(number) or attribute.default)
    }
    if "kind" not in values:
        raise _Unusable("has a paper with no kind")
    if values["kind"] not in KINDS:
        raise _Unusable(f"has a paper of kind {values['kind']}")
    return values


def _edges(root: ElementTree.Element, nodes: Mapping[str, object]) -> tuple[tuple[str, str], ...]:
    edges = tuple(
        (edge.get("source", ""), edge.get("target", ""))
        for edge in root.iterfind("{*}graph/{*}edges/{*}edge")
    )
    if any(end not in nodes for edge in edges for end in edge):
        raise _Unusable("has a link to a paper it does not list")
    return edges


def _finite(raw: str) -> float:
    number = float(raw)
    if not math.isfinite(number):
        raise ValueError(raw)
    return number


def _boolean(raw: str) -> bool:
    if raw not in ("true", "false", "1", "0"):
        raise ValueError(raw)
    return raw in ("true", "1")


_PARSERS: "dict[str, Callable[[str], Value]]" = {
    "integer": int,
    "long": int,
    "float": _finite,
    "double": _finite,
    "boolean": _boolean,
}
TYPED = frozenset(_PARSERS)  # every other GEXF type is text


def _typed(attribute: _Attribute, raw: str) -> Value:
    try:
        return _PARSERS.get(attribute.type, str)(raw)
    except ValueError as exc:
        raise _Unusable(f"has a bad value for {attribute.title}") from exc
