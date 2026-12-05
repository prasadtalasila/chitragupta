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

DESCRIPTION = (
    "One synced paper's passages, in reading order: each line's index and the first "
    f"{DIGITS} digits of its digest are what `draft dossier pick` names a passage by."
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('draft')} paper", description=DESCRIPTION)
    parser.add_argument("citekey")
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: "list[str] | None" = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft paper",
        lambda: build_paper(args.citekey),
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
    if not payload["passages"]:
        return head + f"{payload['reason'] or 'no passages'}\n"
    lines = [head]
    for index, passage in enumerate(payload["passages"]):
        page = "?" if passage["page"] is None else str(passage["page"])
        label = passage["label"] or "-"
        mark = passage_digest(passage["text"])[:DIGITS] if passage["quotable"] else "not quotable"
        lines.append(f"[{index}]  p.{page}  {label}  {mark}  {_opening(passage['text'])}\n")
    return "".join(lines)
