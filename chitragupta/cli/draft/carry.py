"""`python -m chitragupta.draft carry`: copy or move a section or blocks
between two Markdown drafts. A dry run unless `--apply`."""

import argparse
from collections.abc import Iterator

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.carry.command import CarryPayload, build_carry
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import Refusal

BUILD = build_carry  # pylint: disable=invalid-name
REFUSALS = {Refusal: ("[error] ", "stderr")}

_EVIDENCE = {"copied": "evidence copied", "target's": "target's evidence", "none": "no evidence"}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} carry",
        description=(
            "Copy or move a section or a run of blocks from one Markdown draft to another, "
            "with its citekeys' evidence, figures and images. A dry run unless --apply."
        ),
    )
    parser.add_argument("source", help="The draft to carry from, under content/drafts/")
    parser.add_argument("target", help="The draft to carry into, under content/drafts/")
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument("--section", metavar="HEADING", help="A heading, with its subsections")
    chosen.add_argument("--blocks", metavar="A-B", help="Lines A-B, widened to whole blocks")
    place = parser.add_mutually_exclusive_group()
    place.add_argument("--after", metavar="HEADING", help="After this target section")
    place.add_argument("--before", metavar="HEADING", help="Before this target heading")
    place.add_argument("--end", action="store_true", help="At the end of the target (default)")
    parser.add_argument("--move", action="store_true", help="Also remove it from the source")
    parser.add_argument("--apply", action="store_true", help="Actually carry; snapshots first")
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _where(payload: CarryPayload) -> str:
    position = payload["position"]
    if position["kind"] == "end":
        return f"at the end of the target (line {position['line']}; the default)"
    return f"{position['kind']} {position['heading']!r} (line {position['line']})"


def _listed(title: str, items: list[str]) -> Iterator[str]:
    if items:
        yield f"{title}:\n"
        yield from (f"  {item}\n" for item in items)


def _lines(payload: CarryPayload) -> Iterator[str]:
    selection = payload["selection"]
    mode = "applied" if payload["applied"] else "dry run"
    yield f"Carry ({payload['kind']}, {mode}): {payload['source']} -> {payload['target']}\n"
    yield f"Selection: {selection['kind']} {selection['value']!r}, lines "
    yield f"{selection['start']}-{selection['end']}\n"
    yield f"Goes: {_where(payload)}\n"
    keys = [f"{key['citekey']} ({_EVIDENCE[key['evidence']]})" for key in payload["citekeys"]]
    yield from _listed("Citekeys", keys)
    yield from _listed(
        "Reopened (taken out of the target's rejected.md)",
        [f"{paper['citekey']}: {'; '.join(paper['reasons'])}" for paper in payload["reopened"]],
    )
    files = payload["files"]
    yield from _listed(
        "Figures and images", [f"{f['ref']}: {f['action']} as {f['target']}" for f in files]
    )
    yield from _listed("Writes", [f"{w['action']} {w['path']}" for w in payload["writes"]])
    taken = [f"{c['choice']} {c['subject']}: {c['taken']}" for c in payload["choices"]]
    yield from _listed("Defaults taken", taken)
    yield from _listed("Warnings", payload["warnings"])
    yield from _listed("Left for you", payload["left_for_you"])
    yield f"Gate: passes ({payload['citations']} citations checked)\n"


def render_text(payload: CarryPayload) -> str:
    tail = (
        f"Carried as {payload['carry']} ({payload['record']}); snapshots taken first: "
        f"{', '.join(payload['snapshots'])}.\n"
        if payload["applied"]
        else "Dry run: nothing written. Each draft written is snapshotted first; "
        "add --apply to carry.\n"
    )
    return "".join(_lines(payload)) + tail


def main(argv: list[str] | None = None) -> int:
    """Exit 0 when planned or carried, 1 on a refusal, 2 for bad usage."""
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft carry",
        lambda: build_carry(
            args.source,
            args.target,
            args.section,
            args.blocks,
            args.after,
            args.before,
            end=args.end,
            move=args.move,
            apply=args.apply,
        ),
        render_text,
        as_json=args.json,
        refusals=REFUSALS,
    )
