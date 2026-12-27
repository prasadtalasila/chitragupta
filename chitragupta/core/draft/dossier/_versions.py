"""Numbered snapshots of a draft, kept in its dossier."""

# `content/` is outside git on purpose, so nothing else holds a draft's earlier text. A snapshot
# mirrors the draft's directory so the render path reads it like the live draft. All-digit labels
# are refused so `--against 3` means the number. Each is written to a hidden `.tmp-<number>`
# sibling and renamed, so a crash never leaves a half version.

import json
import re
import shutil
import time
import unicodedata
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path

from chitragupta.core._journal_steps import journal_debris
from chitragupta.core.draft.dossier import FEEDBACK_JSON, RETRIEVAL_MD, dossier_dir
from chitragupta.core.draft.dossier._versions_figures import _as_read_text, figure_files
from chitragupta.core.refusals import Refusal

VERSIONS_DIR = "versions"

SNAPSHOT_JSON = "snapshot.json"

# `draft diff` never opens it.
DOSSIER_COPY = "dossier"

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

_RUN_FIELDS = ("phase", "skill", "harness", "session")

# Three digits or more, so the thousandth snapshot is still a version.
_VERSION_DIR_RE = re.compile(r"^(\d{3,})(?:-|$)")

# A staging folder is named for the number it claims, so two snapshots at once never share one.
_STAGING = ".tmp-"
# Far beyond any snapshot's write, so only a killed one's folder is this old.
STALE_SECONDS = 3600
_TRIES = 20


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


def _numbered_dirs(draft: Path) -> list[tuple[int, Path]]:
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
    return [_read(path) for _, path in _numbered_dirs(draft) if (path / SNAPSHOT_JSON).is_file()]


def latest(draft: Path) -> Snapshot | None:
    versions = list_versions(draft)
    return versions[-1] if versions else None


def _checked_slug(label: str, versions: list[Snapshot]) -> str:
    slug = label_slug(label)
    if not slug:
        raise VersionError(
            f"A named snapshot needs a label with letters or digits in it; {label!r} has none."
        )
    if slug.isdigit():
        raise VersionError(
            f"The label {label!r} is all digits, which would be read as a version "
            "number. Give it a word."
        )
    for snap in versions:
        if snap.label and label_slug(snap.label) == slug:
            raise VersionError(f"{snap.path.name} already has the label {snap.label!r}.")
    return slug


# Never `versions/`, never a symlink, which a rollback would write back as the file it points
# at, and never a carry's staged temp.
def dossier_files(folder: Path) -> list[Path]:
    return sorted(
        child
        for child in folder.iterdir()
        if child.is_file() and not child.is_symlink() and not journal_debris(child)
        if child.name != FEEDBACK_JSON
    )


def _copy_dossier(draft: Path, staging: Path) -> None:
    target = staging / DOSSIER_COPY
    target.mkdir()
    for child in dossier_files(dossier_dir(draft)):
        shutil.copyfile(child, target / child.name)


def _dossier_files(folder: Path) -> dict[str, bytes]:
    # `mark-revision` appends to the retrieval log after each snapshot, so it never matches.
    return {
        child.name: child.read_bytes()
        for child in dossier_files(folder)
        if child.name != RETRIEVAL_MD
    }


def _same_dossier(snap: Snapshot, draft: Path) -> bool:
    copied = snap.path / DOSSIER_COPY
    return copied.is_dir() and _dossier_files(copied) == _dossier_files(dossier_dir(draft))


def _write(draft: Path, raw: bytes, snap: Snapshot, staging: Path, with_dossier: bool) -> None:
    if with_dossier:
        _copy_dossier(draft, staging)
    (staging / snap.draft_name).write_bytes(raw)
    for ref, figure in figure_files(draft, _as_read_text(raw, draft)):
        (staging / ref).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(figure, staging / ref)
    manifest = {
        key: value
        for key, value in asdict(snap).items()
        if key != "path" and not (key in _RUN_FIELDS and value is None)
    }
    (staging / SNAPSHOT_JSON).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _sweep(root: Path) -> None:
    # `.tmp-gone-*` is a version `_runs` is deleting, and its own to finish.
    for child in root.glob(f"{_STAGING}*"):
        try:
            stale = time.time() - child.stat().st_mtime > STALE_SECONDS
        except OSError:
            # Another snapshot placed or removed it since the listing.
            continue
        if stale and child.is_dir() and not child.name.startswith(f"{_STAGING}gone-"):
            shutil.rmtree(child, ignore_errors=True)


# The staging folder that claims `number`, or None when another snapshot holds it.
def _claimed(draft: Path, root: Path, number: int) -> Path | None:
    staging = root / f"{_STAGING}{number:03d}"
    try:
        staging.mkdir()
    except FileExistsError:
        return None
    if any(found == number for found, _ in _numbered_dirs(draft)):
        staging.rmdir()
        return None
    return staging


def _place(draft: Path, raw: bytes, snap: Snapshot, slug: str, with_dossier: bool) -> Snapshot:
    root = dossier_dir(draft) / VERSIONS_DIR
    root.mkdir(parents=True, exist_ok=True)
    _sweep(root)
    numbered = _numbered_dirs(draft)
    first = numbered[-1][0] + 1 if numbered else 1
    for number in range(first, first + _TRIES):
        staging = _claimed(draft, root, number)
        if staging is None:
            continue
        name = f"{number:03d}-{slug}" if slug else f"{number:03d}"
        snap = replace(snap, number=number, path=root / name)
        try:
            _write(draft, raw, snap, staging, with_dossier)
            staging.rename(snap.path)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return snap
    raise VersionError(f"No free snapshot number for {draft.name} after {_TRIES} tries.")


def _checked(trigger: str, label: str) -> None:
    if trigger not in TRIGGERS:
        raise VersionError(f"Unknown snapshot trigger {trigger!r}; expected one of {TRIGGERS}.")
    if trigger not in LABELLED and label:
        raise VersionError(
            "An automatic snapshot is numbered only; pass the label as revision_label."
        )


def _unchanged(draft: Path, versions: list[Snapshot], fingerprint: str, with_dossier: bool) -> bool:
    # An `agent-run` snapshot is deleted later, so it cannot stand in for the one skipped here.
    kept = [snap for snap in versions if snap.trigger != AGENT_RUN]
    return (
        bool(kept)
        and kept[-1].fingerprint == fingerprint
        and (not with_dossier or _same_dossier(kept[-1], draft))
    )


def take(
    draft: Path,
    *,
    trigger: str,
    label: str = "",
    revision_label: str = "",
    with_dossier: bool = False,
    ends_run: bool = True,
    in_session: bool = True,
    records: bool = True,
    skips_unchanged: bool = False,
) -> Snapshot | None:
    """`mark-revision` is skipped (None) when unchanged since the latest, and `manual` only with
    `skips_unchanged`. `with_dossier` also keeps the dossier's files, for a rollback.
    The draft's authorship is recorded first; a caller that records it itself passes
    `records=False`. `in_session` is false for the webapp, whatever session it was started from.
    """
    # Deferred for `_draft_fingerprint.stamp`'s reason: `chitragupta.core.draft.spec`
    # imports from this package, which re-exports this module.
    from chitragupta.core.draft import authorship
    from chitragupta.core.draft.dossier import _runs
    from chitragupta.core.draft.spec import digest

    _checked(trigger, label)
    if records:
        where = _runs.run_session() if in_session else None
        authorship.at_snapshot(draft, where, ends_run=ends_run)
    raw = draft.read_bytes()
    fingerprint = digest(_as_read_text(raw, draft))
    versions = list_versions(draft)
    slug = _checked_slug(label, versions) if trigger in LABELLED else ""
    skippable = skips_unchanged or trigger == MARK_REVISION
    if skippable and _unchanged(draft, versions, fingerprint, with_dossier):
        return None
    unplaced = Snapshot(
        number=0,
        label=label,
        # With its offset, or a backup read in another time zone would take it for another moment.
        taken_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        trigger=trigger,
        revision_label=revision_label,
        fingerprint=fingerprint,
        draft_name=draft.name,
        path=dossier_dir(draft) / VERSIONS_DIR,
    )
    return _place(draft, raw, unplaced, slug, with_dossier)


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
