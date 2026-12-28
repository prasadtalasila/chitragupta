"""`corpus citations`: the optional citation network, filtered and sorted."""

import argparse
from collections.abc import Sequence
from typing import get_args

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.corpus.citations import CitationsPayload, build_citations
from chitragupta.core.corpus.citations._around import Around, Direction
from chitragupta.core.corpus.citations._fields import Choice, Field
from chitragupta.core.corpus.citations._gexf import UNPRINTABLE
from chitragupta.core.corpus.citations._papers import SEPARATOR, Paper, Scalar, items
from chitragupta.core.corpus.citations._payload import (
    CitationsNetwork,
    CitationsPaper,
)
from chitragupta.core.corpus.citations._years import YEAR, YearRange
from chitragupta.core.progname import prog_for

DESCRIPTION = (
    "Show the papers that cite, and are cited by, your corpus, from the optional network "
    "chitragupta-importer writes. Each line gives a paper's ID, name, kind and number of "
    "links to corpus papers, then the attribute it is sorted by. A paper of kind external "
    "is outside your corpus, so a draft cannot cite it. Takes no lock."
)

EPILOG = (
    "A filter is NAME:VALUE. The names come from the network file, so these are only "
    "examples; --fields lists the names and values yours has:\n"
    "$ %(prog)s --filter cited_by_count:10..\n"
    "$ %(prog)s --filter work_type:review --filter work_type:article\n"
    "$ %(prog)s --filter retracted:no\n"
    "$ %(prog)s --filter doi:unknown\n"
    "Repeating a name means OR; different names mean AND. A range is 10.., ..20, 10..20 "
    "or 10, and any name takes known or unknown.\n\n"
    "--around shows one paper and what it is linked to, or several and everything linked "
    "to any of them: the papers you chose first, then the most linked. A filter never hides "
    "a paper you chose."
)

BUILD = build_citations  # pylint: disable=invalid-name

# Each has its own column in every row.
ALWAYS_SHOWN = ("name", "kind", "corpus_links")

MOST_CHOICES = 8


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('corpus')} citations", description=DESCRIPTION, epilog=EPILOG
    )
    parser.add_argument(
        "--filter",
        action="append",
        dest="filters",
        metavar="NAME:VALUE",
        help="show only papers whose attribute has this value (repeatable; see below)",
    )
    parser.add_argument(
        "--find", metavar="TEXT", help="show only papers with every word of TEXT in their text"
    )
    parser.add_argument(
        "--missing",
        action="store_true",
        help="papers outside your corpus, most linked to it first",
    )
    parser.add_argument(
        "--influential", action="store_true", help="your corpus papers, most cited first"
    )
    parser.add_argument(
        "--fields",
        action="store_true",
        help="list what this network can be filtered and sorted by, and stop",
    )
    parser.add_argument(
        "--paper", metavar="ID", help="show one paper in full, by its citekey or OpenAlex ID"
    )
    parser.add_argument(
        "--sort",
        metavar="NAME",
        help="order by name or by any attribute --fields lists (default: most corpus links first)",
    )
    parser.add_argument("--desc", action="store_true", help="with --sort: highest first")
    _add_around(parser)
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _add_around(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--around",
        action="append",
        metavar="ID",
        help="show only this paper and the papers linked to it (repeatable)",
    )
    parser.add_argument(
        "--direction",
        choices=get_args(Direction),
        default="both",
        help="with --around: papers that cite it, papers it cites, or both (default: both)",
    )
    parser.add_argument(
        "--min-cited-by",
        type=int,
        default=1,
        metavar="N",
        help="with --around: of the papers citing it, those with N links or more (default: 1)",
    )
    parser.add_argument(
        "--min-cites",
        type=int,
        default=1,
        metavar="N",
        help="with --around: of the papers it cites, those with N links or more (default: 1)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        metavar="N",
        help="with --around: show N papers, counting the ones you chose (default: all)",
    )


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    from chitragupta.cli._run import run

    return run(
        "corpus citations",
        lambda: build_citations(
            filters=args.filters or (),
            find=args.find,
            missing=args.missing,
            influential=args.influential,
            paper=args.paper,
            fields=args.fields,
            sort=args.sort,
            desc=args.desc,
            around=args.around or (),
            direction=args.direction,
            min_cited_by=args.min_cited_by,
            min_cites=args.min_cites,
            limit=args.limit,
        ),
        render_text,
        as_json=args.json,
    )


def render_text(payload: CitationsPayload) -> str:
    if payload["view"] == "no_network":
        return payload["message"] + "\n"
    if payload["view"] == "network":
        lines = _network(payload)
    elif payload["view"] == "fields":
        lines = [_field(field, payload["total"]) for field in payload["fields"]]
    else:
        lines = _paper(payload)
    return "\n".join(lines) + "\n"


def _text(value: Scalar | list[str] | None) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return str(value).lower()
    return " ".join(UNPRINTABLE.sub(" ", SEPARATOR.join(items(value))).split())


def _rows(papers: Sequence[Paper], sort: str | None = None) -> list[str]:
    table = [_cells(paper, sort) for paper in papers]
    widths = [max(map(len, column)) for column in zip(*table)]
    return [
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in table
    ]


def _cells(paper: Paper, sort: str | None) -> list[str]:
    values = paper["values"]
    cells = [_text(paper["id"]), _text(paper["name"]), paper["kind"], _text(values["corpus_links"])]
    if sort is not None and sort not in ALWAYS_SHOWN:
        cells.append(_text(values.get(sort)))
    return [*cells, ", ".join(_marks(paper))]


def _marks(paper: Paper) -> list[str]:
    marks = ["retracted"] if paper["values"].get("retracted") is True else []
    if paper["kind"] == "corpus" and not paper["in_ledger"]:
        marks.append("not in ledger")
    return marks


def _network(payload: CitationsNetwork) -> list[str]:
    papers, total = payload["papers"], payload["total"]
    lines = _stale(payload) if payload["stale"] else []
    if papers:
        lines += [*_rows(papers, payload["sort"]), ""]
    elif total and not payload["around"]:
        lines += ["No paper matches these filters.", ""]
    around = payload["around"]
    if around is not None:
        return [*lines, *_around(around, len(papers), _hidden(payload))]
    return [*lines, f"{len(papers)} of {total} papers.{_hidden(payload)}"]


def _around(around: Around, shown: int, hidden: str) -> list[str]:
    missing = f"Not in the network: {_text(around['missing'])}."
    asked = [f"{shown} of {around['total']} papers around {_text(around['chosen'])}.{hidden}"]
    return [*(asked if around["chosen"] else []), *([missing] if around["missing"] else [])]


def _stale(payload: CitationsNetwork) -> list[str]:
    built = f"Built {_text(payload['built'])}" if payload["built"] else "Built"
    return [
        f"{built} from an older bibliography. Papers added since are not here. "
        f"To rebuild: {payload['build']}",
        "",
    ]


def _hidden(payload: CitationsNetwork) -> str:
    unknown = payload["hidden_unknown"]
    if not unknown:
        return ""
    names = [f"{_text(each['name'])} unknown" for each in unknown]
    if len(unknown) > 1:
        names = [f"{name} ({each['count']})" for name, each in zip(names, unknown)]
    return f" {payload['hidden_unknown_total']} hidden: {', '.join(names)}."


def _field(field: Field, total: int) -> str:
    cells = [_text(field["name"]), field["kind"]]
    if field["min"] is not None:
        cells.append(f"{field['min']}..{field['max']}")
    if field["choices"]:
        cells.append(_choices(field["choices"]))
    return "  ".join([*cells, f"({field['known']} of {total} papers)"])


def _choices(choices: Sequence[Choice]) -> str:
    shown = [f"{_text(c['value'])} {c['count']}" for c in choices[:MOST_CHOICES]]
    more = len(choices) - len(shown)
    return ", ".join([*shown, *([f"and {more} more (--json lists all)"] if more else [])])


def _paper(payload: CitationsPaper) -> list[str]:
    paper = payload["paper"]
    shown = {name: _text(value) for name, value in paper["values"].items()}
    if payload["estimated_year"]:
        shown[YEAR] = _estimate(payload["estimated_year"], paper["kind"] == "corpus")
    about = (paper["name"], paper["title"], paper["authors"], paper["venue"])
    return [
        *(_text(each) for each in about if each),
        "",
        *(
            f"{_text(field['label'])}: {shown[field['name']]}"
            for field in payload["fields"]
            if field["name"] in shown
        ),
        "",
        *_linked("Cites", payload["cites"]),
        "",
        *_linked("Cited by", payload["cited_by"]),
        *(line for advice in payload["advice"] for line in ("", _text(advice))),
    ]


def _estimate(found: YearRange, in_corpus: bool) -> str:
    known = [
        *([f"cites a paper from {found['after']}"] if found["after"] is not None else []),
        *([f"first cited in {found['before']}"] if found["before"] is not None else []),
    ]
    source = "your bibliography" if in_corpus else "the network"
    return f"about {found['year']} ({', '.join(known)}; {source} gives none)"


def _linked(heading: str, papers: Sequence[Paper]) -> list[str]:
    inside = sum(paper["kind"] == "corpus" for paper in papers)
    colon = ":" if papers else ""
    return [
        f"{heading} {len(papers)} ({inside} in corpus){colon}",
        *(f"  {row}" for row in _rows(papers)),
    ]
