"""`python -m chitragupta.draft unit`'s three commands and their argparse tree.

The builders are in `chitragupta/core/draft/unit/_commands.py`. No
`__main__.py`: `python -m chitragupta.draft unit` is the one front door
(docs/ARCHITECTURE.md's one-entry-point-per-layer invariant).
"""

import argparse
from collections.abc import Iterator, Mapping
from typing import Any

from chitragupta.cli.draft._book_run import Mode, run
from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.citation_gate import CHECKED
from chitragupta.core.draft.citation_gate_report import format_file
from chitragupta.core.draft.spec import SpecError
from chitragupta.core.draft.unit import UnitError
from chitragupta.core.draft.unit._accept_many import (
    UnitAcceptManyPayload,
    build_unit_accept_many,
)
from chitragupta.core.draft.unit._commands import (
    UnitAcceptPayload,
    UnitContractPayload,
    UnitStatusPayload,
    build_unit_accept,
    build_unit_contract,
    build_unit_status,
)
from chitragupta.core.progname import prog_for

_BOOK_HELP = "The book's directory under content/drafts/"

_SOURCE_HELP = (
    "A citekey this unit is grounded in -- repeatable. Part of the "
    "input digest, so re-running with a different set is a different "
    "unit to generate"
)


def contract_lines(payload: UnitContractPayload) -> Iterator[Line]:
    yield out(f"# {payload['title']}\n")
    yield out(f"- unit: {payload['unit']}\n")
    yield out(f"- in: {' > '.join(payload['ancestor_titles'])}\n")
    yield out(f"- draft: {payload['draft']}\n")
    yield out(f"- sources: {', '.join(payload['sources']) or 'none'}\n")
    yield out(f"- input digest: {payload['input_digest']}\n")
    yield out(f"- outline: {'signed off' if payload['signed_off'] else 'not signed off'}\n")
    yield out("\n")
    yield out(f"{payload['brief']}\n")


def render_contract(payload: UnitContractPayload) -> str:
    return stdout_of(contract_lines(payload))


def _gated(event: Mapping[str, Any]) -> Iterator[Line]:
    yield out(format_file(event["file"]))


def accepted_lines(payload: UnitAcceptPayload) -> Iterator[Line]:
    yield out(f"Accepted {payload['unit']} at input digest {payload['input_digest']}.\n")
    yield out(f"Wrote {payload['path']}.\n")


def render_accept(payload: UnitAcceptPayload) -> str:
    return format_file(payload["gate"]) + stdout_of(accepted_lines(payload))


def accepted_many_lines(payload: UnitAcceptManyPayload) -> Iterator[Line]:
    for row in payload["units"]:
        if row["accepted"]:
            yield out(f"Accepted {row['unit']} at input digest {row['input_digest']}.\n")
        else:
            yield out(f"Refused {row['unit']}: {row['reason']}\n")
    yield out(f"\n  {payload['accepted']} of {len(payload['units'])} unit(s) accepted.\n")


def status_lines(payload: UnitStatusPayload) -> Iterator[Line]:
    for row in payload["units"]:
        yield out(f"  {row['id']:<24} {row['state']:<38} dossier: {row['fingerprint']}\n")
    yield out(
        f"\n  {payload['accepted']} of {len(payload['units'])} unit(s) accepted and current.\n"
    )
    if payload["orphaned"]:
        yield out(
            f"  accepted, but no longer in the outline: {', '.join(payload['orphaned'])} "
            "(records and prose are left on disk)\n"
        )


def render_accept_many(payload: UnitAcceptManyPayload) -> str:
    return stdout_of(accepted_many_lines(payload))


def render_status(payload: UnitStatusPayload) -> str:
    return stdout_of(status_lines(payload))


BUILDS = {  # pylint: disable=invalid-name
    "contract": build_unit_contract,
    "accept": build_unit_accept,
    "accept-many": build_unit_accept_many,
    "status": build_unit_status,
}

RENDERS = {  # pylint: disable=invalid-name
    "contract": render_contract,
    "accept": render_accept,
    "accept-many": render_accept_many,
    "status": render_status,
}

# Not `NoLedger`: the draft dispatcher prints that one after `[error]`.
_REFUSALS = {UnitError: ("[error] ", "stderr"), SpecError: ("[error] ", "stderr")}

MODES = {
    "contract": Mode(
        build=lambda a: build_unit_contract(a.book, a.unit, sources=a.source),
        lines=contract_lines,
        refusals=_REFUSALS,
        sort_keys=True,
    ),
    "accept": Mode(
        build=lambda a: build_unit_accept(a.book, a.unit, sources=a.source),
        lines=accepted_lines,
        refusals=_REFUSALS,
        progress={CHECKED: _gated},
    ),
    "accept-many": Mode(
        build=lambda a: build_unit_accept_many(a.book, a.units),
        lines=accepted_many_lines,
        refusals=_REFUSALS,
    ),
    "status": Mode(
        build=lambda a: build_unit_status(a.book),
        lines=status_lines,
        refusals=_REFUSALS,
        sort_keys=True,
    ),
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} unit",
        description="One section's generation contract, and the record of its "
        "acceptance. Writes only under content/specs/.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_contract = sub.add_parser(
        "contract", help="The inputs one unit is generated from, and their digest"
    )
    p_contract.add_argument("book", help=_BOOK_HELP)
    p_contract.add_argument("unit", help="The section's `{#id}` from the outline")
    p_contract.add_argument("--source", action="append", default=[], help=_SOURCE_HELP)
    p_contract.add_argument(
        "--json", action="store_true", help="Machine-readable, for a genre skill to read"
    )

    p_accept = sub.add_parser(
        "accept", help="Record a generated unit as accepted, once the gate passes"
    )
    p_accept.add_argument("book", help=_BOOK_HELP)
    p_accept.add_argument("unit", help="The section's `{#id}` from the outline")
    p_accept.add_argument("--source", action="append", default=[], help=_SOURCE_HELP)
    p_accept.add_argument(
        "--json", action="store_true", help="Machine-readable, for a skill to read"
    )

    p_many = sub.add_parser(
        "accept-many",
        help="Accept several units, each on its own record, with the grounding recorded before",
    )
    p_many.add_argument("book", help=_BOOK_HELP)
    p_many.add_argument("units", nargs="+", help="The sections' `{#id}`s from the outline")
    p_many.add_argument("--json", action="store_true", help="Machine-readable, for a skill to read")

    p_status = sub.add_parser("status", help="Where every unit in the book stands")
    p_status.add_argument("book", help=_BOOK_HELP)
    p_status.add_argument(
        "--json", action="store_true", help="Machine-readable, for a skill to read"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run(f"draft unit {args.command}", MODES[args.command], args)
