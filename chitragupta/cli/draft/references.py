"""`draft references`: append or replace a draft's References section."""

import argparse

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.config import OutsideContentDir
from chitragupta.core.corpus.ledger import NoLedger
from chitragupta.core.draft.references import LISTED_ONLY, ReferencesPayload, build_references
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused

BUILD = build_references  # pylint: disable=invalid-name

CATCH = (NotFound, OutsideContentDir, NoLedger, UsageRefused)
REFUSALS = {Refusal: ("[error] ", "stderr")}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} references",
        description="Append/replace a References section built from a "
        "Markdown draft's own cited citekeys.",
    )
    parser.add_argument("input", help="Path to the draft file (Markdown)")
    parser.add_argument(
        "--heading",
        default="References",
        help='Heading text, e.g. "6. References" to match a draft\'s own '
        'numbered headings (default: "References")',
    )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft references",
        lambda: build_references(args.input, args.heading),
        render_text,
        as_json=args.json,
        refusals=REFUSALS,
        catch=CATCH,
    )


def render_text(payload: ReferencesPayload) -> str:
    if not payload["citekeys"]:
        where = " outside its reference section" if LISTED_ONLY in payload["said"] else ""
        return f"{payload['path']}: no citekeys cited{where} -- nothing to do\n"
    count = len(payload["citekeys"])
    return f"{payload['path']}: wrote References section with {count} citekey(s)\n"
