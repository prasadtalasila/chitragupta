"""`profile author`: the author profiles of a project and the shipped samples."""

import argparse
from functools import partial

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.profile.authors import (
    AuthorCardPayload,
    AuthorCheckPayload,
    AuthorListPayload,
    AuthorShowPayload,
    AuthorWritten,
    build_author_card,
    build_author_check,
    build_author_copy,
    build_author_delete,
    build_author_list,
    build_author_show,
)
from chitragupta.core.progname import prog_for

HELP = {
    "list": "The profiles, the samples and yours, with their problems",
    "show": "One profile's text",
    "check": "Report each problem in one profile; exits 1 when there is one",
    "copy": "Copy a profile under a new name, so it can be edited",
    "delete": "Delete one of your profiles",
    "card": "Print what a profile asks for in one genre, as a drafting agent reads it",
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('profile')} author",
        description="Author profiles: named ways of writing, each a choice of techniques from "
        "the catalogue. The samples are read-only; copy one to make it yours.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for command, text in HELP.items():
        each = sub.add_parser(command, help=text)
        if command != "list":
            each.add_argument("name", help="A profile, as `list` prints it")
        if command == "copy":
            each.add_argument("new_name", help="Lower-case letters, digits and hyphens")
        if command == "card":
            each.add_argument("--genre", required=True, help="The draft's genre, such as survey")
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def _build(args: argparse.Namespace) -> dict:
    if args.command == "list":
        return build_author_list()
    if args.command == "show":
        return build_author_show(args.name)
    if args.command == "check":
        return build_author_check(args.name)
    if args.command == "copy":
        return build_author_copy(args.name, args.new_name)
    if args.command == "card":
        return build_author_card(args.name, genre=args.genre)
    return build_author_delete(args.name)


def _list(payload: AuthorListPayload) -> str:
    lines = []
    for row in payload["profiles"]:
        kind = "sample" if row["sample"] else "yours"
        summary = f": {row['summary']}" if row["summary"] else ""
        genres = f"  [{', '.join(row['genres'])}]" if row["genres"] else ""
        extra = f"  ({row['problems']} problem(s))" if row["problems"] else ""
        hides = "  (hides a sample)" if row["hides_sample"] else ""
        lines.append(f"{row['name']}  {kind}  {row['title']}{summary}{genres}{extra}{hides}\n")
    return "".join(lines)


def _show(payload: AuthorShowPayload) -> str:
    text = payload["text"]
    return text if text.endswith("\n") else f"{text}\n"


def _card(payload: AuthorCardPayload) -> str:
    return payload["text"]


def _check(payload: AuthorCheckPayload) -> str:
    if not payload["problems"]:
        return f"The author profile {payload['name']} has no problems.\n"
    return "".join(f"{each['text']}\n" for each in payload["problems"])


def _copied(payload: AuthorWritten) -> str:
    name = payload["name"]
    said = f"Copied to {name}: {payload['path']}\n"
    return f"{said}Edit it, then run `chitragupta profile author check {name}`.\n"


def _deleted(payload: AuthorWritten) -> str:
    return f"Deleted your author profile {payload['name']}: {payload['path']}\n"


BUILDS = {  # pylint: disable=invalid-name
    "list": build_author_list,
    "show": build_author_show,
    "check": build_author_check,
    "copy": build_author_copy,
    "delete": build_author_delete,
    "card": build_author_card,
}
RENDERS = {  # pylint: disable=invalid-name
    "list": _list,
    "show": _show,
    "check": _check,
    "copy": _copied,
    "delete": _deleted,
    "card": _card,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    return run(
        f"profile author {args.command}",
        partial(_build, args),
        RENDERS[args.command],
        as_json=args.json,
    )
