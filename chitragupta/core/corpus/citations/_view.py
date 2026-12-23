"""What `corpus citations` shows, as data: one of four views of the network."""

import hashlib
import os
import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config, results
from chitragupta.core.corpus.citations import _filters, _presets
from chitragupta.core.corpus.citations._advice import advice_for
from chitragupta.core.corpus.citations._fields import Field, fields_of
from chitragupta.core.corpus.citations._gexf import Network, read_network
from chitragupta.core.corpus.citations._papers import Paper, papers_of
from chitragupta.core.corpus.citations._payload import (
    CitationsAbsent,
    CitationsNetwork,
    CitationsPaper,
    CitationsPayload,
)
from chitragupta.core.invocation import Flag, Invocation, Option
from chitragupta.core.refusals import NotFound, UsageRefused

DEFAULT_SORT = "corpus_links"

MESSAGE = """\
No citation network yet.
This view is optional. It reads {path}, and this project
does not have that file. Everything else works without it.

To build it, run this in your project folder:
    {build}

It needs chitragupta-importer 0.4.0 or later and a free OpenAlex key in
OPENALEX_API_KEY. A first build takes about 25 minutes for 600 papers."""

INVOCATION = Invocation(
    "corpus citations",
    Option("filters", "--filter", kind="append"),
    Option("find", "--find"),
    Flag("missing", "--missing"),
    Flag("influential", "--influential"),
    Flag("fields", "--fields"),
    Option("paper", "--paper"),
    Option("sort", "--sort"),
    Flag("desc", "--desc"),
)


@results.command(INVOCATION)
def build_citations(  # pylint: disable=too-many-arguments
    *,
    filters: Sequence[str] = (),
    find: str | None = None,
    missing: bool = False,
    influential: bool = False,
    paper: str | None = None,
    fields: bool = False,
    sort: str | None = None,
    desc: bool = False,
) -> CitationsPayload:
    """Raises CitationNetworkError (a file that cannot be used), NotFound (a `paper` the network
    lacks), UsageRefused and UnreadableLedger. No file is the `no_network` view: a stage, not a
    fault.
    """
    if missing and influential:
        raise UsageRefused("Give --missing or --influential, not both.")
    network = read_network(config.CITATION_NETWORK_PATH)
    if network is None:
        return _absent()
    papers = papers_of(network)
    declared = {f["name"]: f for f in fields_of(network.attributes, papers.values())}
    if paper is not None:
        return _paper(network, papers, declared, paper)
    if fields:
        presets = _presets.offered(declared)
        listed = list(declared.values())
        return {"view": "fields", "total": len(papers), "fields": listed, "presets": presets}
    preset: _presets.PresetName | None = (
        "missing" if missing else "influential" if influential else None
    )
    query = _query(declared, filters, preset, sort, desc)
    return _network(network, papers, declared, query, " ".join((find or "").split()) or None)


@dataclass(frozen=True)
class _Query:
    filters: tuple[_filters.Filter, ...]
    sort: str
    desc: bool


def _query(
    declared: Mapping[str, Field],
    filters: Sequence[str],
    preset: _presets.PresetName | None,
    sort: str | None,
    desc: bool,
) -> _Query:
    asked = [_filters.parse(each, declared) for each in filters]
    default = (DEFAULT_SORT, True)
    if preset is not None:
        found = _presets.chosen(preset, declared)
        _presets.refuse_contradiction(found, asked)
        asked = [*(_filters.parse(each, declared) for each in found["filters"]), *asked]
        default = (found["sort"], found["desc"])
    if sort is not None and sort != _filters.NAME and sort not in declared:
        raise _filters.no_attribute(sort, [_filters.NAME, *declared])
    once: dict[tuple[str, str], _filters.Filter] = {}
    for each in asked:
        once.setdefault(each.key, each)
    return _Query(tuple(once.values()), *(default if sort is None else (sort, desc)))


def _network(
    network: Network,
    papers: Mapping[str, Paper],
    declared: Mapping[str, Field],
    query: _Query,
    find: str | None,
) -> CitationsNetwork:
    passed, hidden, hidden_total = _filters.kept(papers.values(), query.filters, find)
    shown = {paper["id"] for paper in passed}
    return {
        "view": "network",
        "papers": _filters.ordered(passed, query.sort, query.desc),
        "edges": [
            {"citing": citing, "cited": cited}
            for citing, cited in dict.fromkeys(network.edges)
            if citing in shown and cited in shown
        ],
        "total": len(papers),
        "hidden_unknown": hidden,
        "hidden_unknown_total": hidden_total,
        "fields": list(declared.values()),
        "filters": [each.expression for each in query.filters],
        "find": find,
        "sort": query.sort,
        "desc": query.desc,
        "presets": _presets.offered(declared),
        "built": network.built,
        "stale": _stale(network),
        "build": _build(),
    }


def _paper(
    network: Network, papers: Mapping[str, Paper], declared: Mapping[str, Field], name: str
) -> CitationsPaper:
    if name not in papers:
        raise NotFound(f"{name} is not in the citation network.")
    cites = {cited for citing, cited in network.edges if citing == name}
    cited_by = {citing for citing, cited in network.edges if cited == name}
    lock = _shown(config.CITATION_NETWORK_PATH.with_name("openalex.lock"))
    return {
        "view": "paper",
        "paper": papers[name],
        "cites": _filters.ordered([papers[each] for each in cites], DEFAULT_SORT, True),
        "cited_by": _filters.ordered([papers[each] for each in cited_by], DEFAULT_SORT, True),
        "fields": list(declared.values()),
        "advice": advice_for(papers[name], lock, _build()),
    }


def _absent() -> CitationsAbsent:
    path, build = _shown(config.CITATION_NETWORK_PATH), _build()
    message = MESSAGE.format(path=path, build=build)
    return {"view": "no_network", "path": path, "build": build, "message": message}


def _build() -> str:
    directory = _shown(config.CITATION_NETWORK_PATH.parent)
    return shlex.join(["chitragupta-importer", "network", "--out", directory])


def _shown(path: Path) -> str:
    full, project = Path(os.path.abspath(path)), Path(os.path.abspath(config.PROJECT_ROOT))
    return full.relative_to(project).as_posix() if full.is_relative_to(project) else str(full)


def _stale(network: Network) -> bool:
    # The importer hashes the text it read, so line ends must be normalised here too.
    try:
        text = config.BIB_FILE_PATH.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return True
    now = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return network.record.get("bibliography_sha256") != now
