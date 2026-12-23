"""What `dossier status` says of a draft's snapshots."""

from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier._versions import VersionError, list_versions


class VersionsSummary(TypedDict):
    count: int
    latest: str | None
    taken_on: str | None
    unreadable: str | None


def versions_summary(draft: Path) -> VersionsSummary:
    try:
        versions = list_versions(draft)
    except VersionError as error:
        # `status` reports a broken manifest rather than failing on it.
        return VersionsSummary(count=0, latest=None, taken_on=None, unreadable=str(error))
    newest = versions[-1] if versions else None
    return VersionsSummary(
        count=len(versions),
        latest=newest.ref if newest else None,
        taken_on=newest.taken_at[:10] if newest else None,
        unreadable=None,
    )
