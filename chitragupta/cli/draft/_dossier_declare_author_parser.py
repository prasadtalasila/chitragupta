"""`dossier declare-author`'s parser."""

from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP


def add_declare_author_parser(sub) -> None:
    p_declare = sub.add_parser(
        "declare-author",
        help="Say who wrote the text of a draft that nothing recorded",
    )
    p_declare.add_argument("draft", help=DRAFT_PATH_HELP)
    p_declare.add_argument(
        "--author",
        required=True,
        help="`agents`, or the name of the person who wrote it, such as `ana`: "
        "lowercase letters, digits and hyphens",
    )
    p_declare.add_argument(
        "--at", help="Only up to this snapshot: its number, label or folder name"
    )
    p_declare.add_argument(
        "--unrecorded",
        action="store_true",
        help="Only the change that is not recorded yet",
    )
    p_declare.add_argument("--json", action="store_true", help=JSON_HELP)
