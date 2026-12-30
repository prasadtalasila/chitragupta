"""`draft tokens`: what a harness session's tokens were spent on."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for
from chitragupta.core.draft.tokens_mark import MarkPayload, build_tokens_mark, render_mark
from chitragupta.core.tokens._show import GROUPINGS, ShowPayload, build_tokens_show, render_show

BUILDS = {"mark": build_tokens_mark, "show": build_tokens_show}  # pylint: disable=invalid-name
RENDERS = {"mark": render_mark, "show": render_show}  # pylint: disable=invalid-name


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

    p_show = sub.add_parser(
        "show", help="What the logged sessions spent, per draft, skill, harness or session"
    )
    p_show.add_argument("--draft", help="Count only what was spent on this draft")
    p_show.add_argument(
        "--by", choices=GROUPINGS, default="draft", help="Grouping (default: draft)"
    )
    p_show.add_argument("--json", action="store_true", help="Machine-readable output")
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


def _build(args: argparse.Namespace) -> MarkPayload | ShowPayload:
    if args.command == "show":
        return build_tokens_show(args.draft, args.by)
    return build_tokens_mark(args.draft, args.skill)
