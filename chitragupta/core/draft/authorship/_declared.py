"""Who a person says wrote what nothing recorded. The declaration names earlier
entries, and only a reader's copies of those change: never the journal."""

from typing import Any

from chitragupta.core.config_author import is_author_id
from chitragupta.core.draft.authorship._diff import CARRIED, CARRIED_UNIT, Op
from chitragupta.core.draft.authorship._history import Entry

DECLARE = "declare"
AGENT = "declared"
PREFIX = "declared:"


def credited(entry: Entry) -> str:
    """The label `entry` gives to what it adds."""
    by = entry["by"]
    if "declared_by" not in entry:
        return by["agent"] if "agent" in by else by["person"]
    return AGENT if "agent" in by else PREFIX + by["person"]


def plain(who: str) -> str:
    return who.removeprefix(PREFIX)


def is_declared(who: str) -> bool:
    return who == AGENT or who.startswith(PREFIX)


def runs_in(entry: Entry) -> set[str]:
    own = {credited(entry)} if "agent" in entry["by"] else set()
    return own | set(entry.get("agents", {}))


def _renamed(op: Op, who: str, runs: set[str]) -> Op:
    def read(run: list[Any]) -> list[Any]:
        # Some run ids are also valid person ids.
        unnamed = len(run) > 2 and is_author_id(run[0]) and run[0] not in runs
        return [who, *run[1:]] if unnamed else run

    if op[0] == CARRIED:
        return [*op[:2], [read(run) for run in op[2]]]
    return [*op[:3], read(op[3])] if op[0] == CARRIED_UNIT else op


def _covered(entry: Entry, claim: Entry, runs: set[str]) -> Entry:
    named = {"by": claim["by"], "declared_by": claim["declared_by"]}
    # Correcting one step says nothing about what it brought in from another line of work.
    if "declared_by" in entry:
        return entry | named
    found = entry | (named if entry.get("inferred") and "person" in entry["by"] else {})
    if "ops" in entry:
        found["ops"] = [_renamed(op, credited(claim), runs) for op in entry["ops"]]
    return found


def overlaid(entries: list[Entry]) -> list[Entry]:
    """`entries`, in their order, as the last declaration over each one says.
    The same list when nothing is declared."""
    claims = {
        name: entry for entry in entries if entry["kind"] == DECLARE for name in entry["covers"]
    }
    if not claims:
        return entries
    runs = set().union(*(runs_in(entry) for entry in entries))
    return [
        _covered(entry, claims[entry["id"]], runs) if entry["id"] in claims else entry
        for entry in entries
    ]
