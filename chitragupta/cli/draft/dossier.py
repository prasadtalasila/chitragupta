"""`python -m chitragupta.draft dossier`'s argparse tree. No `__main__.py` here: it would quietly
open a second front door (docs/ARCHITECTURE.md).
"""

import argparse

from chitragupta.cli.draft._dossier_outline_parsers import (
    DRAFT_PATH_HELP as _DRAFT_PATH_HELP,
    JSON_HELP as _JSON_HELP,
    add_brief_parser,
    add_outline_parser,
    add_skeleton_parser,
)
from chitragupta.cli.draft._dossier_backup_parsers import add_backup_parsers
from chitragupta.cli.draft._dossier_declare_author_parser import add_declare_author_parser
from chitragupta.cli.draft._dossier_discover_parser import add_discover_parser
from chitragupta.cli.draft._dossier_init_parser import add_init_parser
from chitragupta.cli.draft._dossier_outline_edits import add_outline_edit_parsers
from chitragupta.cli.draft._dossier_run import BUILDS, RENDERS, run
from chitragupta.cli.draft._dossier_stage import add_skeleton_draft_parsers
from chitragupta.cli.draft._dossier_upkeep import add_upkeep_parser
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for

__all__ = ["BUILDS", "RENDERS", "build_parser", "main"]


def _add_status_parser(sub) -> None:
    p_status = sub.add_parser("status", help="What a dossier holds, and corpus drift since")
    p_status.add_argument("draft", nargs="?", help="Draft path, or the dossier directory itself")
    p_status.add_argument(
        "--all", action="store_true", help="One drift report over every dossier instead"
    )
    p_status.add_argument(
        "--steps",
        action="store_true",
        help="The draft's genre steps as a checklist, each task done, pending or not used",
    )
    p_status.add_argument(
        "--json", action="store_true", help="Machine-readable drift report (for draft-reviser)"
    )


def _add_mark_revision_parser(sub) -> None:
    p_mark_revision = sub.add_parser(
        "mark-revision",
        help="Record a revision-session boundary, so retrieval cost totals per revision",
    )
    p_mark_revision.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_mark_revision.add_argument(
        "--label", default="", help="Short name for this revision (the date is already recorded)"
    )
    p_mark_revision.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_apply_renames_parser(sub) -> None:
    p_apply = sub.add_parser(
        "apply-renames",
        help="Swap citekeys sync recorded as renamed, in the draft and its dossier",
    )
    p_apply.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_apply.add_argument("--json", action="store_true", help="Machine-readable list of swaps")


def _add_snapshot_parser(sub) -> None:
    p_snapshot = sub.add_parser(
        "snapshot",
        help="Keep the draft as it is now as a named version, for `draft diff --against`",
    )
    p_snapshot.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_snapshot.add_argument(
        "--label",
        required=True,
        help="The milestone's name, as the author gave it (not all digits)",
    )
    p_snapshot.add_argument(
        "--new-revision",
        action="store_true",
        help="Also start a new revision pass in the retrieval log, as mark-revision does",
    )
    p_snapshot.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_versions_parser(sub) -> None:
    p_versions = sub.add_parser(
        "versions",
        help="Every snapshot of the draft the dossier holds, newest first",
    )
    p_versions.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_versions.add_argument(
        "--json", action="store_true", help="Machine-readable list, every snapshot included"
    )


def _add_stamp_parser(sub) -> None:
    p_stamp = sub.add_parser(
        "stamp",
        help="Record the draft's current text digest in scope.md, so `status` can "
        "tell a later hand edit from an unchanged draft",
    )
    p_stamp.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_stamp.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_sections_parser(sub) -> None:
    p_sections = sub.add_parser(
        "sections", help="Heading -> line range, for reading and editing one section"
    )
    p_sections.add_argument("draft", help="Path to the draft")
    p_sections.add_argument(
        "--citekeys",
        action="store_true",
        help="Print the dossier's sections.md table -- heading -> the citekeys "
        "cited under it -- derived from the draft instead of by hand",
    )
    p_sections.add_argument(
        "--write",
        action="store_true",
        help="With --citekeys: write the table to the dossier's sections.md",
    )
    p_sections.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_prune_parser(sub) -> None:
    p_prune = sub.add_parser(
        "prune",
        help="Remove an evidence.md block for a citekey the draft no longer cites "
        "(dry run unless --apply)",
    )
    p_prune.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_prune.add_argument(
        "--citekey",
        action="append",
        help="Prune only this citekey (repeatable). Default: every "
        "recorded-but-uncited evidence.md block",
    )
    p_prune.add_argument(
        "--apply",
        action="store_true",
        help="Actually write. Off by default because a recorded-but-uncited "
        "block may be a candidate that was never cited rather than a "
        "citation you deleted, and only you can tell which",
    )
    p_prune.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_set_language_parser(sub) -> None:
    p_set_language = sub.add_parser(
        "set-language",
        help="Record the draft's dialect, so `chitragupta.draft style` can check it",
    )
    p_set_language.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_set_language.add_argument("language", help="a BCP-47 tag: en-GB, en-US, en-IN")
    p_set_language.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_set_card_parser(sub) -> None:
    p_set_card = sub.add_parser(
        "set-card", help="Record the reader card the draft is written for, or that it has none"
    )
    p_set_card.add_argument("draft", help=_DRAFT_PATH_HELP)
    chosen = p_set_card.add_mutually_exclusive_group(required=True)
    chosen.add_argument(
        "name", nargs="?", help="a card's name, as `chitragupta.profile card list` shows it"
    )
    chosen.add_argument("--none", action="store_true", help="Take the card off")
    p_set_card.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_style_parser(sub) -> None:
    p_style = sub.add_parser(
        "style",
        help="Measure example papers' writing style into the dossier's style.md",
    )
    p_style.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_style.add_argument(
        "--from",
        dest="from_spec",
        action="append",
        help='The example papers: collection "<name>" or a comma-separated citekey list '
        "(repeatable; a paper named twice counts once)",
    )
    p_style.add_argument(
        "--check",
        action="store_true",
        help="Instead, scan style.md for wording copied from the listed papers and "
        "report each paper's style note as fresh, stale or missing",
    )
    p_style.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_acronyms_suggest_parser(sub) -> None:
    p_suggest = sub.add_parser(
        "acronyms-suggest",
        help="Acronyms this draft's glossary or prose defines that aren't in your vocabulary yet",
    )
    p_suggest.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_suggest.add_argument(
        "--apply",
        action="store_true",
        help="write the suggestions to your [style].acronyms file (fails if "
        "that key is unset -- see docs/CONFIG.md)",
    )
    p_suggest.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_check_evidence_parser(sub) -> None:
    p_check_evidence = sub.add_parser(
        "check-evidence",
        help="Advisory: does any claim: read like its own quote: with the words moved",
    )
    p_check_evidence.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_check_evidence.add_argument(
        "--score",
        action="store_true",
        help="Also print the overlap score -- off by default so there is nothing "
        "to reword against until it drops (see _evidence_check.py)",
    )
    p_check_evidence.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_list_parser(sub) -> None:
    p_list = sub.add_parser("list", help="Every dossier on this machine")
    p_list.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_look_parsers(sub) -> None:
    _add_check_evidence_parser(sub)
    add_upkeep_parser(sub)
    add_discover_parser(sub)
    _add_list_parser(sub)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} dossier",
        description="The working state behind a draft: create it, inspect it, "
        "back it up, restore it. Stdlib only; never writes to the "
        "corpus layer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add_init_parser(sub)
    _add_status_parser(sub)
    _add_mark_revision_parser(sub)
    _add_apply_renames_parser(sub)
    _add_snapshot_parser(sub)
    _add_versions_parser(sub)
    _add_stamp_parser(sub)
    _add_sections_parser(sub)
    _add_prune_parser(sub)
    add_outline_parser(sub)
    add_brief_parser(sub)
    add_skeleton_parser(sub)
    add_skeleton_draft_parsers(sub)
    add_declare_author_parser(sub)
    add_outline_edit_parsers(sub)
    _add_set_language_parser(sub)
    _add_set_card_parser(sub)
    _add_acronyms_suggest_parser(sub)
    _add_look_parsers(sub)
    add_backup_parsers(sub)
    _add_style_parser(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))
