"""`python -m chitragupta.draft carry`: copy or move a section or blocks
between two Markdown drafts. A dry run unless `--apply`."""

import argparse
from collections.abc import Iterator

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.carry import ANSWERS, Choice
from chitragupta.core.draft.carry.book import BookPanel
from chitragupta.core.draft.carry.command import CarryPayload, build_carry
from chitragupta.core.events import Notice
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import Refusal

BUILD = build_carry  # pylint: disable=invalid-name
REFUSALS = {Refusal: ("[error] ", "stderr")}

_CHOICES = {
    "on_clash": "A figure or image file the target holds with other bytes",
    "on_ref": "A figure, table or equation the selection cites from outside it",
    "on_left_ref": "On a move, a selected block text staying in the source cites",
    "on_duplicate_figure": "A figure the target already shows",
    "on_math_conflict": "A math.md span the target maps differently",
}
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
    parser.add_argument(
        "--add-to-spec",
        action="store_true",
        help="Also declare the carried sections in the target chapter's outline "
        "(the outline then needs its sign-off again)",
    )
    parser.add_argument("--apply", action="store_true", help="Actually carry; snapshots first")
    for name, help_text in _CHOICES.items():
        answers = ANSWERS[name]
        parser.add_argument(
            "--" + name.replace("_", "-"),
            choices=answers,
            default=answers[0],
            help=f"{help_text} (default: {answers[0]})",
        )
    parser.add_argument(
        "--ref",
        action="append",
        metavar="BLOCK=ANSWER",
        help="One brought block's own answer, as the plan names it: "
        "'table strategies=leave' (bring, cut or leave; repeatable)",
    )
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


def _choice(choice: Choice) -> str:
    said = f"{choice['choice']} {choice['subject']}: {choice['taken']}"
    others = "|".join(choice["others"])
    if choice["default"]:
        return f"{said} (the default; {choice['flag']} {others} changes it)"
    return f"{said} ({choice['flag']} {choice['taken']})"


def _book(panel: BookPanel) -> Iterator[str]:
    yield f"Book {panel['book']}:\n"
    for chapter in panel["chapters"]:
        change = f"{chapter['state']} -> {chapter['state_after']}"
        yield f"  {chapter['unit']} ({chapter['role']}): {change}\n"
    yield from (f"  [{kind}] {text}\n" for kind, text in panel["registry"])
    yield from (f"  [align] {found['unit']}: {found['finding']}\n" for found in panel["align"])
    if panel["spec"]:
        said = "declared in the outline" if panel["spec_added"] else "not in the outline"
        yield f"  Sections {said}: {', '.join(panel['spec'])}\n"
        if not panel["spec_added"]:
            yield "  --add-to-spec declares them; the outline then needs its sign-off again.\n"
    yield from (f"  Left for you: {left['text']}\n" for left in panel["left"])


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
    yield from _listed("Brought along (cited from outside the selection)", payload["brought"])
    yield from _listed("Glossary terms", payload["glossary"])
    yield from _listed("math.md rows", [f"`{row}`" for row in payload["math"]])
    yield from _listed("Outline entries", payload["outline"])
    yield from _listed("Choices", [_choice(c) for c in payload["choices"]])
    yield from _listed("Warnings", payload["warnings"])
    yield from _listed("Left for you", payload["left_for_you"])
    for panel in payload["books"]:
        yield from _book(panel)
    yield f"Gate: passes ({payload['citations']} citations checked)\n"


def render_text(payload: CarryPayload) -> str:
    tail = (
        f"Carried as {payload['carry']} ({payload['record']}); snapshots taken first: "
        f"{', '.join(payload['snapshots'])}.\nTo undo it, open the target in the webapp "
        "and use Undo on this carry; no command rolls a carry back.\n"
        if payload["applied"]
        else "Dry run: nothing written. Each draft written is snapshotted first; "
        "add --apply to carry.\n"
    )
    unfinished = "".join(
        f"Unfinished carry or Undo {carry}: the next carry or Undo on these drafts, "
        "or the next webapp start, finishes it.\n"
        for carry in payload["unfinished"]
    )
    return "".join(_lines(payload)) + tail + unfinished


def _kept(built: list[CarryPayload], payload: CarryPayload) -> CarryPayload:
    built.append(payload)
    return payload


def _warnings(payload: CarryPayload) -> Iterator[str]:
    if payload["overwritten"]:
        yield (
            "[warning] These files were changed after the carry began and were overwritten "
            f"by it: {', '.join(payload['overwritten'])}."
        )
    unplaced = [found["path"] for found in payload["unplaced"]]
    if unplaced:
        count = "1 file is" if len(unplaced) == 1 else f"{len(unplaced)} files are"
        yield (
            f"[warning] Carried, but {count} still to be placed: {', '.join(unplaced)}. "
            "The next carry or Undo on these drafts, or the next webapp start, places them."
        )


def _warn(payload: CarryPayload) -> None:
    from chitragupta.cli._run import render_event

    for text in _warnings(payload):
        render_event(Notice(kind="notice", channel="note", text=text))


def main(argv: list[str] | None = None) -> int:
    """Exit 0 when planned or carried, 3 when carried with a file still to
    be placed, 1 on a refusal, 2 for bad usage."""
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    built: list[CarryPayload] = []
    code = run(
        "draft carry",
        lambda: _kept(
            built,
            build_carry(
                args.source,
                args.target,
                args.section,
                args.blocks,
                args.after,
                args.before,
                end=args.end,
                move=args.move,
                add_to_spec=args.add_to_spec,
                apply=args.apply,
                on_clash=args.on_clash,
                on_ref=args.on_ref,
                on_left_ref=args.on_left_ref,
                on_duplicate_figure=args.on_duplicate_figure,
                on_math_conflict=args.on_math_conflict,
                refs=args.ref,
            ),
        ),
        render_text,
        as_json=args.json,
        refusals=REFUSALS,
    )
    for payload in built:
        _warn(payload)
    return code
