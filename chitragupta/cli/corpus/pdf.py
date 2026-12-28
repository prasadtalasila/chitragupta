"""`corpus pdf`: where one synced paper's PDF is."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.corpus.paper_pdf import PdfPayload, build_pdf
from chitragupta.core.progname import prog_for

BUILD = build_pdf  # pylint: disable=invalid-name

DESCRIPTION = (
    "Print the path of one synced paper's PDF, so another program can open it, or say why "
    "there is none. Takes no lock."
)
CHANGED = "The PDF changed since the last sync, so its pages may not match the parsed text."


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('corpus')} pdf", description=DESCRIPTION)
    parser.add_argument("citekey")
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: "list[str] | None" = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run("corpus pdf", lambda: build_pdf(args.citekey), render_text, as_json=args.json)


def render_text(payload: PdfPayload) -> str:
    lines = [payload["path"] or payload["reason"] or ""]
    if payload["changed"]:
        lines.append(CHANGED)
    return "\n".join(lines) + "\n"
