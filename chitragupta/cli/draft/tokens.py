"""`draft tokens`: what a harness session's tokens were spent on."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for
from chitragupta.core.tokens._mark import MarkPayload, build_tokens_mark, render_mark

BUILDS = {"mark": build_tokens_mark}  # pylint: disable=invalid-name
RENDERS = {"mark": render_mark}  # pylint: disable=invalid-name


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} tokens",
        description="Per-draft token accounting from each harness session's own log.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_mark = sub.add_parser(
        "mark", help="Record this session's running total against a draft, as a skill's last step"
    )
    p_mark.add_argument("draft", help="Path to the draft")
    p_mark.add_argument("--skill", help="Name of the skill that worked on the draft")
    p_mark.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        f"draft tokens {args.command}",
        partial(_build, args),
        RENDERS[args.command],
        as_json=args.json,
    )


def _build(args: argparse.Namespace) -> MarkPayload:
    return build_tokens_mark(args.draft, args.skill)
