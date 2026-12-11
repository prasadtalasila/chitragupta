"""`dossier discover`'s parser."""

from chitragupta.cli.draft._dossier_outline_parsers import JSON_HELP
from chitragupta.core.draft.dossier._discover_filters import GROUPS, VERDICTS


def add_discover_parser(sub) -> None:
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
        "$ python -m chitragupta.draft dossier discover --topics\n"
        "$ python -m chitragupta.draft dossier discover --verdict rejected --group-by draft\n"
        "$ python -m chitragupta.draft dossier discover --paper sample_dt_sync_2023 "
        "--group-by topic",
    )
    p_discover.add_argument("query", nargs="?", help="Text to search for in the dossiers")
    p_discover.add_argument(
        "--paper",
        help="A citekey or words of its title: every draft that judged or cited it",
    )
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
        help="Every topic label with how many members are used (kept or cited), rejected or unused",
    )
    p_discover.add_argument(
        "--verdict",
        choices=VERDICTS,
        help="Only pairs a dossier judged this way, or a draft cites; omit for all",
    )
    p_discover.add_argument(
        "--group-by",
        choices=GROUPS,
        help="One row per paper, per draft or per topic; omit for per paper",
    )
    p_discover.add_argument(
        "--limit",
        type=int,
        default=20,
        help="At most this many rows (default 20); --topic and --topics ignore it. "
        "Contested, draft-reason and text layouts clip long text; paper rows do not",
    )
    p_discover.add_argument("--json", action="store_true", help=JSON_HELP)
