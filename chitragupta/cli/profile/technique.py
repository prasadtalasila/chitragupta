"""`profile technique`: the catalogue that an author profile chooses from."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.profile.techniques_view import (
    MistakeDetail,
    ShapeDetail,
    TechniqueDetail,
    TechniqueListPayload,
    TechniqueShowPayload,
    build_technique_list,
    build_technique_show,
)
from chitragupta.core.progname import prog_for


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('profile')} technique",
        description="The catalogue of writing techniques and the shapes they form, which an "
        "author profile chooses from.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    listed = sub.add_parser("list", help="The techniques and shapes a profile can choose")
    listed.add_argument("--family", help="Only one family, such as WE; X is your own")
    listed.add_argument("--genre", help="Leave out what this genre forbids, such as survey")
    shown = sub.add_parser("show", help="One technique, shape or mistake in full")
    shown.add_argument("key", metavar="id", help="Its id, as `list` prints it, such as WE1")
    for each in (listed, shown):
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _list(payload: TechniqueListPayload) -> str:
    return "".join(f"{row['id']}  {row['name']}\n" for row in payload["techniques"])


def _technique(key: str, found: TechniqueDetail) -> list[str]:
    decided = [f"{genre} {fit}" for genre, fit in found["fit"].items() if fit != "may"]
    strains = [
        f"Strains: {each['rule']}{' if ' + each['when'] if each['when'] else ''}"
        for each in found["strains"]
    ]
    return [
        f"{key}  {found['name']}",
        f"{found['does']}.",
        f"Check: {found['check']}.",
        f"Does most for: {found['reader']}",
        f"Needs the author: {found['needs']}",
        *([f"Standards: {', '.join(found['rules'])}"] if found["rules"] else []),
        *strains,
        *([f"Genres: {', '.join(decided)}", f"Why: {found['because']}"] if decided else []),
    ]


def _shape(key: str, found: ShapeDetail) -> list[str]:
    steps = " > ".join(f"{each['id']} {each['name']}" for each in found["steps"])
    return [
        f"{key}  {found['name']}",
        found["says"],
        f"Steps: {steps}",
        f"Use it when {found['when']}.",
        f"It costs: {found['costs']}",
        f"Does not suit: {', '.join(found['unsuited'])}",
    ]


def _mistake(key: str, found: MistakeDetail) -> list[str]:
    return [
        f"{key}  {found['name']}",
        "A mistake to look for in a draft; no profile can choose it.",
        f"Compare: {found['compared']}.",
        f"Unmet: {found['unmet']}.",
    ]


def _show(payload: TechniqueShowPayload) -> str:
    alias = payload["stands_for"]
    lines = [f"{payload['id']} stands for {alias}.", ""] if alias else []
    if payload["technique"]:
        lines += _technique(alias or payload["id"], payload["technique"])
    if payload["shape"]:
        lines += _shape(payload["id"], payload["shape"])
    if payload["mistake"]:
        lines += _mistake(payload["id"], payload["mistake"])
    return "\n".join(lines) + "\n"


BUILDS = {"list": build_technique_list, "show": build_technique_show}  # pylint: disable=invalid-name
RENDERS = {"list": _list, "show": _show}  # pylint: disable=invalid-name


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    if args.command == "list":
        build = partial(build_technique_list, family=args.family, genre=args.genre)
    else:
        build = partial(build_technique_show, args.key)
    return run(f"profile technique {args.command}", build, RENDERS[args.command], as_json=args.json)
