"""A draft's numbered snapshots, read from its dossier; `dossier/_versions.py` takes them. Below
`dossier/` and `authorship/`, which both read them.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.dossier_files import dossier_dir
from chitragupta.core.refusals import Refusal


VERSIONS_DIR = "versions"
SNAPSHOT_JSON = "snapshot.json"

MARK_REVISION = "mark-revision"
MANUAL = "manual"
# `dossier stage`'s own. A baseline is found by these and never by its label, which a person may
# give to a snapshot too.
SKELETON = "skeleton"
SKELETON_EDITED = "skeleton-edited"
LABELLED = (MANUAL, SKELETON, SKELETON_EDITED)
TRIGGERS = (MARK_REVISION, *LABELLED)
# No longer taken; one an older release took is still read.
AGENT_RUN = "agent-run"

# Three digits or more, so the thousandth snapshot is still a version.
_VERSION_DIR_RE = re.compile(r"^(\d{3,})(?:-|$)")


class VersionError(Refusal, ValueError):
    pass


@dataclass(frozen=True)
class Snapshot:
    number: int
    label: str
    taken_at: str
    trigger: str
    revision_label: str
    fingerprint: str
    draft_name: str
    # Not written into the manifest: an absolute path would not survive `dossier export` to another
    # machine.
    path: Path = field(compare=False)
    # Only in a manifest an older release wrote.
    phase: str | None = None
    skill: str | None = None
    harness: str | None = None
    session: str | None = None

    @property
    def source(self) -> Path:
        return self.path / self.draft_name

    @property
    def manifest(self) -> Path:
        return self.path / SNAPSHOT_JSON

    @property
    def ref(self) -> str:
        """As `--against` accepts it."""
        return f"{self.number:03d}"


def label_slug(label: str) -> str:
    """ASCII, lowercase, hyphen-separated."""
    folded = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def _read(version_dir: Path) -> Snapshot:
    try:
        data = json.loads((version_dir / SNAPSHOT_JSON).read_text(encoding="utf-8"))
        return Snapshot(**data, path=version_dir)
    except (ValueError, TypeError) as error:
        raise VersionError(
            f"{version_dir / SNAPSHOT_JSON} is not a snapshot manifest: {error}"
        ) from error


def numbered_dirs(draft: Path) -> list[tuple[int, Path]]:
    root = dossier_dir(draft) / VERSIONS_DIR
    if not root.is_dir():
        return []
    found = []
    for child in root.iterdir():
        match = _VERSION_DIR_RE.match(child.name)
        if match and child.is_dir():
            found.append((int(match.group(1)), child))
    return sorted(found)


def list_versions(draft: Path) -> list[Snapshot]:
    return [_read(path) for _, path in numbered_dirs(draft) if (path / SNAPSHOT_JSON).is_file()]


def latest(draft: Path) -> Snapshot | None:
    versions = list_versions(draft)
    return versions[-1] if versions else None


def latest_kept(versions: list[Snapshot]) -> Snapshot | None:
    # An `agent-run` snapshot is deleted later, so it cannot stand in for one that is skipped.
    kept = [snap for snap in versions if snap.trigger != AGENT_RUN]
    return kept[-1] if kept else None


def _no_versions(draft: Path) -> VersionError:
    return VersionError(
        f"{draft.name} has no snapshots yet. One is taken by every `dossier mark-revision`; "
        "until then, compare against a file with `--against <file>`."
    )


def resolve(draft: Path, ref: str | None) -> Snapshot:
    """A number (`2`, `002`), a label, a directory name, or None for the latest."""
    versions = list_versions(draft)
    if not versions:
        raise _no_versions(draft)
    if ref is None:
        return versions[-1]
    wanted = ref.strip()
    is_number = wanted.isascii() and wanted.isdigit()
    for snap in versions:
        if is_number and int(wanted) == snap.number:
            return snap
        if not is_number and snap.label and label_slug(snap.label) == label_slug(wanted):
            return snap
    # After labels, so a directory name never takes a label's existing meaning.
    for snap in versions:
        if wanted == snap.path.name:
            return snap
    held = ", ".join(snap.path.name for snap in versions)
    raise VersionError(f"{draft.name} has no version {ref!r}. It has: {held}.")
