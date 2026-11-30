"""`draft style`: a draft's prose against docs/WRITING-STANDARDS.md."""

import argparse
from pathlib import Path

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.style_check import StylePayload, build_style
from chitragupta.core.draft.style_report import report
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import UsageRefused

BUILD = build_style  # pylint: disable=invalid-name


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} style",
        description="Check a draft's prose against docs/WRITING-STANDARDS.md. "
        "A review aid: it exits 0 whatever it finds.",
    )
    parser.add_argument("draft", nargs="+", help="draft(s) under content/")
    parser.add_argument(
        "--language",
        metavar="TAG",
        help="check against this dialect for this run only, "
        "ahead of scope.md and config.toml; writes nothing",
    )
    parser.add_argument(
        "--json", action="store_true", help="machine-readable findings, for a hook or an agenda"
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        "draft style",
        lambda: build_style(args.draft, args.language),
        render_text,
        as_json=args.json,
        catch=(UsageRefused,),
    )


def render_text(payload: StylePayload) -> str:
    drafts = "".join(
        "\n".join(report(Path(checked["draft"]), checked)) + "\n" for checked in payload["drafts"]
    )
    return drafts + "".join(f"WARNING: {warning}\n" for warning in payload["warnings"])
