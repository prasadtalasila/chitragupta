"""`draft style` and its verbs. A verb is told from a draft by the first word:
no draft path under `content/` is one.
"""

import argparse
import sys
from collections.abc import Mapping
from functools import partial
from pathlib import Path
from typing import Any

from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.style.actions import (
    StyleDismissPayload,
    StyleFixPayload,
    StyleRestorePayload,
    build_style_dismiss,
    build_style_fix,
    build_style_restore,
)
from chitragupta.core.draft.style.check import StylePayload, build_style
from chitragupta.core.draft.style.report import report
from chitragupta.cli.draft import _style_words
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, ToolMissing, UsageRefused

BUILD = build_style  # pylint: disable=invalid-name
BUILDS = {  # pylint: disable=invalid-name
    "fix": build_style_fix,
    "dismiss": build_style_dismiss,
    "restore": build_style_restore,
    **_style_words.BUILDS,
}

VERB_HELP = {
    "fix": "Apply the fix a finding offers: a group id fixes each live occurrence, "
    "after a snapshot, then gates the draft",
    "dismiss": "Set one occurrence aside in the dossier, so the listing leaves it out",
    "restore": "Bring a dismissed occurrence back",
    **_style_words.VERB_HELP,
}


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} style",
        description="Check a draft's prose against docs/WRITING-STANDARDS.md. "
        "A review aid: it exits 0 whatever it finds. "
        "`fix`, `dismiss` and `restore` act on one finding by its id; "
        "`suggest`, `words`, `add-word` and `remove-word` serve the spelling check.",
    )
    parser.add_argument("draft", nargs="+", help="draft(s) under content/")
    parser.add_argument(
        "--language",
        metavar="TAG",
        help="check against this dialect for this run only, "
        "ahead of scope.md and config.toml; writes nothing",
    )
    parser.add_argument(
        "--dismissed",
        action="store_true",
        help="list only the dismissed occurrences, with their reason and date",
    )
    parser.add_argument(
        "--json", action="store_true", help="machine-readable findings, for a hook or an agenda"
    )
    parser.first_words = tuple(BUILDS)  # type: ignore[attr-defined]
    return parser


def build_verb_parser(verb: str) -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} style {verb}", description=VERB_HELP[verb] + "."
    )
    if verb in _style_words.BUILDS:
        _style_words.add_arguments(parser, verb)
        parser.add_argument("--json", action="store_true", help="Machine-readable output")
        return parser
    parser.add_argument("draft", help="the draft under content/")
    what = "a group id or an occurrence id" if verb == "fix" else "an occurrence id"
    parser.add_argument("id", help=f"{what}, as `draft style` prints it")
    if verb == "fix":
        parser.add_argument(
            "--with", dest="with_", metavar="TEXT", help="the replacement to use, of those offered"
        )
    if verb == "dismiss":
        parser.add_argument("--reason", metavar="TEXT", help="why, kept beside the dismissal")
        parser.add_argument(
            "--language",
            metavar="TAG",
            help="find the id in this dialect, as `draft style --language` listed it",
        )
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv=None) -> int:
    from chitragupta.cli._run import run

    words = sys.argv[1:] if argv is None else list(argv)
    if words and words[0] in BUILDS:
        verb = words[0]
        args = build_verb_parser(verb).parse_args(words[1:])
        return run(
            f"draft style {verb}",
            partial(_build, verb, args),
            RENDERS[verb],
            as_json=args.json,
            catch=(UsageRefused, ToolMissing),
            progress={"gate_checked": lambda _event: None},
        )
    args = build_parser().parse_args(words)
    return run(
        "draft style",
        lambda: build_style(args.draft, args.language, args.dismissed),
        render_text,
        as_json=args.json,
        catch=(UsageRefused, NotFound),
    )


def _build(verb: str, args: argparse.Namespace) -> Mapping[str, Any]:
    if verb in _style_words.BUILDS:
        return _style_words.build(verb, args)
    if verb == "fix":
        return build_style_fix(args.draft, args.id, args.with_)
    if verb == "dismiss":
        return build_style_dismiss(args.draft, args.id, args.reason, args.language)
    return build_style_restore(args.draft, args.id)


def render_text(payload: StylePayload) -> str:
    drafts = "".join(
        "\n".join(report(Path(checked["draft"]), checked, payload["view"])) + "\n"
        for checked in payload["drafts"]
    )
    return drafts + "".join(f"WARNING: {warning}\n" for warning in payload["warnings"])


def _uncounted(by: str | None) -> str:
    if by != "agent":
        return ""
    return "Recorded as an agent's choice, so it does not count towards a preference.\n"


def render_fix(payload: StyleFixPayload) -> str:
    lines = [f"{payload['draft']}"]
    for change in payload["changed"]:
        lines += [
            f"  line {change['line']}  {change['id']}",
            f"    - {change['before']}",
            f"    + {change['after']}",
        ]
    lines += [f"  skipped {s['id']}: {s['reason']}" for s in payload["skipped"]]
    if payload["snapshot"]:
        lines.append(f"  snapshot: {payload['snapshot']}")
    gate = payload["gate"]
    failed = [f["path"] for f in gate["files"] if not f["ok"]]
    verdict = f"FAIL -- run `{prog_for('draft')} gate {payload['draft']}`" if failed else "PASS"
    return "\n".join([*lines, f"  gate: {verdict}"]) + "\n" + _uncounted(payload["by"])


def render_dismiss(payload: StyleDismissPayload) -> str:
    row = payload["dismissed"]
    said = f"dismissed {row['id']} ({row['rule']} '{row['match']}') in {payload['draft']}\n"
    return said + _uncounted(row["by"])


def render_restore(payload: StyleRestorePayload) -> str:
    row = payload["restored"]
    return f"restored {row['id']} ({row['rule']} '{row['match']}') in {payload['draft']}\n"


RENDERS = {  # pylint: disable=invalid-name
    "fix": render_fix,
    "dismiss": render_dismiss,
    "restore": render_restore,
    **_style_words.RENDERS,
}
