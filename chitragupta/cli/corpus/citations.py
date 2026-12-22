"""`corpus citations`: the optional citation network, filtered and sorted."""

import argparse
from collections.abc import Sequence

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.corpus.citations import CitationsPayload, build_citations
from chitragupta.core.corpus.citations._fields import Field
from chitragupta.core.corpus.citations._papers import SEPARATOR, Paper, Scalar, items
from chitragupta.core.corpus.citations._payload import (
    CitationsNetwork,
    CitationsPaper,
)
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
    "or 10, and any name takes known or unknown."
)

BUILD = build_citations  # pylint: disable=invalid-name

# Each has its own column in every row.
ALWAYS_SHOWN = ("name", "kind", "corpus_links")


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
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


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
    # A value may hold a line end, and each paper has one line.
    return " ".join(SEPARATOR.join(items(value)).split())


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
    return [*cells, "retracted" if values.get("retracted") is True else ""]


def _network(payload: CitationsNetwork) -> list[str]:
    papers, total = payload["papers"], payload["total"]
    lines = _stale(payload) if payload["stale"] else []
    if papers:
        lines += [*_rows(papers, payload["sort"]), ""]
    elif total:
        lines += ["No paper matches these filters.", ""]
    return [*lines, f"{len(papers)} of {total} papers.{_hidden(payload)}"]


def _stale(payload: CitationsNetwork) -> list[str]:
    built = f"Built {payload['built']}" if payload["built"] else "Built"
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
        cells.append(", ".join(f"{_text(c['value'])} {c['count']}" for c in field["choices"]))
    return "  ".join([*cells, f"({field['known']} of {total} papers)"])


def _paper(payload: CitationsPaper) -> list[str]:
    paper = payload["paper"]
    values = paper["values"]
    about = (paper["name"], paper["title"], paper["authors"], paper["venue"])
    return [
        *(_text(each) for each in about if each),
        "",
        *(
            f"{_text(field['label'])}: {_text(values[field['name']])}"
            for field in payload["fields"]
            if field["name"] in values
        ),
        "",
        *_linked("Cites", payload["cites"]),
        "",
        *_linked("Cited by", payload["cited_by"]),
        *_notes(payload),
    ]


def _linked(heading: str, papers: Sequence[Paper]) -> list[str]:
    inside = sum(paper["kind"] == "corpus" for paper in papers)
    colon = ":" if papers else ""
    return [
        f"{heading} {len(papers)} ({inside} in corpus){colon}",
        *(f"  {row}" for row in _rows(papers)),
    ]


def _notes(payload: CitationsPaper) -> list[str]:
    paper = payload["paper"]
    if paper["kind"] == "external":
        return [
            "",
            "Not in your corpus, so a draft cannot cite it. To use it, add it to your "
            "reference manager, import, then sync.",
        ]
    notes = _unmatched(payload) if paper["values"].get("matched") is False else []
    if not paper["in_ledger"]:
        notes += ["", f"Not in the ledger. `{prog_for('corpus')} sync` records it."]
    return notes


def _unmatched(payload: CitationsPaper) -> list[str]:
    values = payload["paper"]["values"]
    known = [
        f" {label}: {_text(values[name])}."
        for label, name in (
            ("Reason", "unmatched_reason"),
            ("Missing fields", "missing_fields"),
            ("Same work as", "same_work_as"),
        )
        if name in values
    ]
    return [
        "",
        f"Not matched to an OpenAlex paper.{''.join(known)}",
        "To fix it, add the DOI in your reference manager and import again, or pin its "
        f"OpenAlex ID in {payload['lock']}. Then rebuild the network.",
        f"    {payload['build']}",
    ]
