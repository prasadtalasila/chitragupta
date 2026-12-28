"""`draft paper`: one parsed paper's passages, as the webapp's reader shows them."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.paper_passages import PaperDocument, build_paper, passage_digest
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, UsageRefused

BUILD = build_paper  # pylint: disable=invalid-name

REFUSALS = {NotFound: ("[error] ", "stderr"), UsageRefused: ("[error] ", "stderr")}

DIGITS = 8
OPENING = 70

NO_ONE_PASSAGE = {
    "several": "The selection covers several passages.",
    "none": "No passage holds that place.",
}

DESCRIPTION = (
    "One synced paper's passages, in reading order: each line's index and the first "
    f"{DIGITS} digits of its digest are what `draft dossier pick` names a passage by."
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('draft')} paper", description=DESCRIPTION)
    parser.add_argument("citekey")
    parser.add_argument(
        "--passage",
        metavar="DIGEST",
        help="Show only the passage whose digest starts with this (8 to 64 hex digits), "
        "printed in full; refused when the paper was re-parsed and no longer has it",
    )
    parser.add_argument(
        "--context",
        type=int,
        default=0,
        metavar="N",
        help="With --passage, also show N passages either side (default: 0)",
    )
    parser.add_argument(
        "--page",
        type=int,
        metavar="N",
        help="Show only the passages of page N, printed in full; not with --passage, and "
        "refused when the paper has no passage on that page",
    )
    parser.add_argument(
        "--at",
        action="append",
        metavar="X,Y",
        help="With --page, show only the passage at this place on the PDF's page, in points from "
        "its bottom-left corner. Repeatable: every place given must be in the same passage",
    )
    parser.add_argument(
        "--words",
        metavar="TEXT",
        help="With --at, the words at that place, which find the passage when its place does not",
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: "list[str] | None" = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft paper",
        lambda: build_paper(
            args.citekey,
            passage=args.passage,
            context=args.context,
            page=args.page,
            at=args.at or (),
            words=args.words,
        ),
        render_text,
        as_json=args.json,
        refusals=REFUSALS,
        catch=(NotFound, UsageRefused),
    )


def _opening(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= OPENING else flat[: OPENING - 3] + "..."


def render_text(payload: PaperDocument) -> str:
    head = f"{payload['citekey']}: {payload['title'] or '(no title)'} ({payload['status']})\n"
    selection = payload.get("selection", "one")
    if selection != "one":
        return head + NO_ONE_PASSAGE[selection] + "\n"
    if not payload["passages"]:
        return head + f"{payload['reason'] or 'no passages'}\n"
    lines = [head]
    focus = payload.get("focus")
    whole = "first" not in payload
    for index, passage in enumerate(payload["passages"], start=payload.get("first", 0)):
        page = "?" if passage["page"] is None else str(passage["page"])
        label = passage["label"] or "-"
        mark = passage_digest(passage["text"])[:DIGITS] if passage["quotable"] else "not quotable"
        text = _opening(passage["text"]) if whole else " ".join(passage["text"].split())
        star = "*" if index == focus else " "
        lines.append(f"[{index}]{star} p.{page}  {label}  {mark}  {text}\n")
    return "".join(lines)
