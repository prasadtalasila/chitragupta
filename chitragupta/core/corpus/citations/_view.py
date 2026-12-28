"""What `corpus citations` shows, as data: one of four views of the network."""

import hashlib
import os
import shlex
from collections.abc import Mapping, Sequence
from pathlib import Path

from chitragupta.core import config, results
from chitragupta.core.corpus.citations import _around, _filters, _presets, _shown_papers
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
from chitragupta.core.corpus.citations._years import estimated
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
    Option("around", "--around", kind="append"),
    Option("direction", "--direction", default="both"),
    Option("min_cited_by", "--min-cited-by", default=1),
    Option("min_cites", "--min-cites", default=1),
    Option("limit", "--limit"),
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
    around: Sequence[str] = (),
    direction: str = "both",
    min_cited_by: int = 1,
    min_cites: int = 1,
    limit: int | None = None,
) -> CitationsPayload:
    """Raises CitationNetworkError (a file that cannot be used), NotFound (a `paper` the network
    lacks), UsageRefused and UnreadableLedger. No file is the `no_network` view: a stage, not a
    fault.
    """
    if missing and influential:
        raise UsageRefused("Give --missing or --influential, not both.")
    ask = _around.asked(
        around,
        direction=direction,
        min_cited_by=min_cited_by,
        min_cites=min_cites,
        limit=limit,
        others={
            "--paper": paper is not None,
            "--fields": fields,
            "--missing": missing,
            "--influential": influential,
        },
    )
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
    words = " ".join((find or "").split()) or None
    if ask is None:
        shown = _shown_papers.whole(network.edges, papers, declared, query, words)
    else:
        shown = _shown_papers.surrounding(network.edges, papers, declared, query, words, ask)
    return _network(network, len(papers), declared, query, words, shown)


def _query(
    declared: Mapping[str, Field],
    filters: Sequence[str],
    preset: _presets.PresetName | None,
    sort: str | None,
    desc: bool,
) -> _shown_papers.Query:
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
    order = default if sort is None else (sort, desc)
    return _shown_papers.Query(tuple(once.values()), *order, sorted=sort is not None)


def _network(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    network: Network,
    total: int,
    declared: Mapping[str, Field],
    query: _shown_papers.Query,
    find: str | None,
    shown: _shown_papers.Shown,
) -> CitationsNetwork:
    return {
        "view": "network",
        "papers": shown.papers,
        "edges": [{"citing": citing, "cited": cited} for citing, cited in shown.edges],
        "around": shown.around,
        "total": total,
        "hidden_unknown": shown.hidden,
        "hidden_unknown_total": shown.hidden_total,
        "fields": shown.fields,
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
        "estimated_year": estimated(papers, network.edges, name),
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
