"""`dossier init`'s argparse options."""

from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP
from chitragupta.core.draft.dossier import GENRES


def add_init_parser(sub) -> None:
    p_init = sub.add_parser("init", help="Create a dossier skeleton for a draft")
    p_init.add_argument("draft", help=DRAFT_PATH_HELP)
    p_init.add_argument("--genre", required=True, help=", ".join(GENRES))
    p_init.add_argument(
        "--outline",
        action="store_true",
        help="Also create outline.md, for a human to declare per-section "
        "brief/claim/queries/picks before drafting",
    )
    p_init.add_argument(
        "--style-from",
        dest="style_from",
        action="append",
        help='Learn the writing style from example papers: `collection "<name>"` or a '
        "comma-separated citekey list (repeatable). Writes style.md, records the "
        "source in scope.md, and fills an unset language from the papers' dialect",
    )
    p_init.add_argument(
        "--figure-conventions",
        dest="figure_conventions",
        action="store_true",
        help="Opt in to figure conventions learnt from the source figures the kept "
        "evidence references: writes figure-conventions.md and a scope.md line. "
        "Survey, thesis and textbook chapters only; safe on an existing dossier",
    )
    p_init.add_argument(
        "--style-like",
        dest="style_like",
        help="Learn the writing style from another draft's dossier (needs --title)",
    )
    p_init.add_argument(
        "--title",
        help="Create the draft file too, headed by this title, and fail without "
        "writing anything if any step fails",
    )
    p_init.add_argument(
        "--topic", default="", help="The topic, recorded in steering.md (needs --title)"
    )
    p_init.add_argument(
        "--prepare",
        help='A JSON file {"scope": {...}, "sections": [...]} to fill scope.md and '
        "outline.md (needs --title)",
    )
    p_init.add_argument(
        "--skeleton",
        action="store_true",
        help="Plan a skeleton of points before the full draft. Survey, thesis and textbook "
        "chapters only; works on an existing dossier whose draft holds no text yet",
    )
    p_init.add_argument("--json", action="store_true", help=JSON_HELP)
