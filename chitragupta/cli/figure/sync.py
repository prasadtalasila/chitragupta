"""`figure sync`'s parser, and the report `sync` and `new` print."""

from collections import Counter
from pathlib import Path

from chitragupta.core.figure._sync import Outcome


def add_parser(verbs) -> None:
    sync = verbs.add_parser("sync", help="stamp, refresh and report the block in figure files")
    sync.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="files or directories (default: content/drafts/**/figures/*.tex)",
    )
    sync.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 if any file is not current"
    )


def _print(outcomes: list[Outcome]) -> None:
    """One line per file that is not current, its detail indented under
    it, then a count of each action."""
    for outcome in outcomes:
        if outcome.action != "current":
            print(f"{outcome.action:<10} {outcome.path}")
            for line in outcome.detail.splitlines():
                print(f"    {line}")
    counts = Counter(o.action for o in outcomes)
    print("figure sync: " + ", ".join(f"{n} {a}" for a, n in sorted(counts.items())))
