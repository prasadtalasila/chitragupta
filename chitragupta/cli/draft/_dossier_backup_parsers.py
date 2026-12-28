"""`dossier export`, `backups`, `restore` and `rollback`'s parsers: the backup verbs."""

from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP


def add_backup_parsers(sub) -> None:
    _add_export_parser(sub)
    _add_backups_parser(sub)
    _add_restore_parser(sub)
    _add_rollback_parser(sub)


def _add_export_parser(sub) -> None:
    p_export = sub.add_parser("export", help="Back up drafts and dossiers to a tar.gz")
    p_export.add_argument("names", nargs="*", help="Draft names to include (default: everything)")
    p_export.add_argument(
        "--out",
        help="Archive path (default: drafts-<name>-<date>.tar.gz, with -v001 after the name for "
        "--at, and -2 before .tar.gz if that name is taken)",
    )
    p_export.add_argument(
        "--at",
        metavar="REF",
        help="Back up only this version of the one draft named: its number, label or directory "
        "name (see `versions`). Not with --with-rendered",
    )
    p_export.add_argument(
        "--with-rendered",
        action="store_true",
        help="Include content/rendered/, and the .tex/.pdf renders "
        "of content/review/'s reports (large: PDFs)",
    )
    p_export.add_argument("--json", action="store_true", help=JSON_HELP)


def _add_backups_parser(sub) -> None:
    p_backups = sub.add_parser(
        "backups", help="The backup files in the project folder, and what each holds"
    )
    p_backups.add_argument(
        "draft", nargs="?", help=f"Only the backups that hold this draft. {DRAFT_PATH_HELP}"
    )
    p_backups.add_argument("--json", action="store_true", help=JSON_HELP)


def _add_restore_parser(sub) -> None:
    p_restore = sub.add_parser("restore", help="Unpack a bundle (dry run unless --force)")
    p_restore.add_argument("archive", help="Path to a tar.gz written by `export`")
    p_restore.add_argument(
        "--force", action="store_true", help="Actually write, overwriting what is already there"
    )
    p_restore.add_argument("--json", action="store_true", help=JSON_HELP)


def _add_rollback_parser(sub) -> None:
    p_rollback = sub.add_parser(
        "rollback",
        help="Roll a draft and its dossier back to a version (dry run unless --force)",
    )
    p_rollback.add_argument("draft", help=DRAFT_PATH_HELP)
    p_rollback.add_argument(
        "version", help="The version: its number, label or directory name (see `versions`)"
    )
    p_rollback.add_argument(
        "--force",
        action="store_true",
        help="Actually write, after snapshotting the present state as before-rollback",
    )
    p_rollback.add_argument("--json", action="store_true", help=JSON_HELP)
