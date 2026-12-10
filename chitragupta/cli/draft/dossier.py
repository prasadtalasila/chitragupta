"""`python -m chitragupta.draft dossier`'s argparse tree; every
subcommand builds in the core and prints through `_dossier_run`.

No `__main__.py`: `python -m chitragupta.draft dossier`
is the layer's one front door (`docs/ARCHITECTURE.md`), and a package
`__main__.py` would quietly open a second.
"""

import argparse

from chitragupta.core.draft.dossier import GENRES
from chitragupta.cli.draft._dossier_outline_parsers import (
    DRAFT_PATH_HELP as _DRAFT_PATH_HELP,
    JSON_HELP as _JSON_HELP,
    add_brief_parser,
    add_outline_parser,
    add_skeleton_parser,
)
from chitragupta.cli.draft._dossier_pick import add_pick_parser
from chitragupta.cli.draft._dossier_run import BUILDS, RENDERS, run
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.progname import prog_for

# BUILDS and RENDERS are the help-tree census's view of the split commands.
__all__ = ["BUILDS", "RENDERS", "build_parser", "main"]


def _add_init_parser(sub) -> None:
    p_init = sub.add_parser("init", help="Create a dossier skeleton for a draft")
    p_init.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_init.add_argument("--genre", required=True, help=", ".join(GENRES))
    p_init.add_argument(
        "--outline",
        action="store_true",
        help="Also create outline.md, for a human to declare per-section "
        "brief/claim/queries before drafting (#455)",
    )
    p_init.add_argument(
        "--style-from",
        dest="style_from",
        help='Learn the writing style from example papers: `collection "<name>"` or a '
        "comma-separated citekey list. Writes style.md, records the source in scope.md, "
        "and fills an unset language from the papers' dialect",
    )
    p_init.add_argument(
        "--figure-conventions",
        dest="figure_conventions",
        action="store_true",
        help="Opt in to figure conventions learnt from the source figures the kept "
        "evidence references: writes figure-conventions.md and a scope.md line. "
        "Survey, thesis and textbook chapters only; safe on an existing dossier",
    )
    p_init.add_argument("--json", action="store_true", help=_JSON_HELP)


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
    p_snapshot.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_versions_parser(sub) -> None:
    p_versions = sub.add_parser(
        "versions", help="Every snapshot of the draft the dossier holds, oldest first"
    )
    p_versions.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_versions.add_argument("--json", action="store_true", help="Machine-readable list")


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


def _add_style_parser(sub) -> None:
    p_style = sub.add_parser(
        "style",
        help="Measure example papers' writing style into the dossier's style.md",
    )
    p_style.add_argument("draft", help=_DRAFT_PATH_HELP)
    p_style.add_argument(
        "--from",
        dest="from_spec",
        help='The example papers: collection "<name>" or a comma-separated citekey list',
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


def _add_discover_parser(sub) -> None:
    p_discover = sub.add_parser(
        "discover",
        help="Ask the dossiers across drafts: which drafts kept, rejected or cited a paper",
        epilog="Examples:\n"
        '$ python -m chitragupta.draft dossier discover "staleness"\n'
        "$ python -m chitragupta.draft dossier discover --paper sample_dt_sync_2023\n"
        '$ python -m chitragupta.draft dossier discover --title "state synchronisation"\n'
        "$ python -m chitragupta.draft dossier discover --draft survey\n"
        "$ python -m chitragupta.draft dossier discover --contested\n"
        '$ python -m chitragupta.draft dossier discover --topic "digital twin"\n'
        "$ python -m chitragupta.draft dossier discover --topics",
    )
    p_discover.add_argument("query", nargs="?", help="Text to search for in the dossiers")
    p_discover.add_argument("--paper", help="A citekey: every draft that judged or cited it")
    p_discover.add_argument("--title", help="Words of a paper's title, in place of its citekey")
    p_discover.add_argument("--draft", help="A draft's dossier path, or part of it")
    p_discover.add_argument(
        "--contested",
        action="store_true",
        help="Citekeys kept in one place and rejected in another",
    )
    p_discover.add_argument(
        "--topic",
        help="A topic label: each member paper, with the drafts that kept or rejected it",
    )
    p_discover.add_argument(
        "--topics",
        action="store_true",
        help="Every topic label with how many members are kept or cited, rejected or unused",
    )
    p_discover.add_argument(
        "--limit", type=int, default=20, help="At most this many rows (default 20)"
    )
    p_discover.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_list_parser(sub) -> None:
    p_list = sub.add_parser("list", help="Every dossier on this machine")
    p_list.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_export_parser(sub) -> None:
    p_export = sub.add_parser("export", help="Back up drafts and dossiers to a tar.gz")
    p_export.add_argument("names", nargs="*", help="Draft names to include (default: everything)")
    p_export.add_argument("--out", help="Archive path (default: drafts-<name>-<date>.tar.gz)")
    p_export.add_argument(
        "--with-rendered",
        action="store_true",
        help="Include content/rendered/, and the .tex/.pdf renders "
        "of content/review/'s reports (large: PDFs)",
    )
    p_export.add_argument("--json", action="store_true", help=_JSON_HELP)


def _add_restore_parser(sub) -> None:
    p_restore = sub.add_parser("restore", help="Unpack a bundle (dry run unless --force)")
    p_restore.add_argument("archive", help="Path to a tar.gz written by `export`")
    p_restore.add_argument(
        "--force", action="store_true", help="Actually write, overwriting what is already there"
    )
    p_restore.add_argument("--json", action="store_true", help=_JSON_HELP)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} dossier",
        description="The working state behind a draft: create it, inspect it, "
        "back it up, restore it. Stdlib only; never writes to the "
        "corpus layer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    _add_init_parser(sub)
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
    add_pick_parser(sub)
    _add_set_language_parser(sub)
    _add_acronyms_suggest_parser(sub)
    _add_check_evidence_parser(sub)
    _add_discover_parser(sub)
    _add_list_parser(sub)
    _add_export_parser(sub)
    _add_restore_parser(sub)
    _add_style_parser(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))
