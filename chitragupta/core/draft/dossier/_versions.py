"""Numbered snapshots of a draft, kept in its dossier, for `draft diff`.

`content/` is outside git on purpose, so nothing else holds a draft's
earlier text. A snapshot mirrors the draft's directory (text plus both
forms of each figure) so the render path reads it like the live draft.
Directories are a three-digit number plus an optional label slug;
all-digit labels are refused so `--against 3` means the number. Each is
written to a hidden `.tmp-*` sibling and renamed, so a crash never
leaves a half version.
"""

import json
import re
import shutil
import tempfile
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier import RETRIEVAL_MD, dossier_dir
from chitragupta.core.draft.render_output._figures import (
    _FIGURE_MARKER_MD_RE,
    _FIGURE_MARKER_TEX_RE,
    _INPUT_WITH_MARKER_RE,
    _resolve_sibling,
)
from chitragupta.core.draft.render_output._paths import _MARKDOWN_SUFFIXES
from chitragupta.core.refusals import Refusal

VERSIONS_DIR = "versions"

SNAPSHOT_JSON = "snapshot.json"

# A snapshot's copy of the dossier; `draft diff` never opens it.
DOSSIER_COPY = "dossier"

MARK_REVISION = "mark-revision"
MANUAL = "manual"
TRIGGERS = (MARK_REVISION, MANUAL)

_FIGURE_FORMS = (".tex", ".txt")

# Three digits or more, so the thousandth snapshot is still a version.
_VERSION_DIR_RE = re.compile(r"^(\d{3,})(?:-|$)")


class VersionError(Refusal, ValueError):
    """A snapshot that cannot be taken or found; `str()` is the user-facing message."""


@dataclass(frozen=True)
class Snapshot:
    number: int
    label: str
    taken_at: str
    trigger: str
    revision_label: str
    fingerprint: str
    draft_name: str
    # Not written into the manifest: an absolute path would not survive
    # `dossier export` to another machine.
    path: Path = field(compare=False)

    @property
    def source(self) -> Path:
        return self.path / self.draft_name

    @property
    def ref(self) -> str:
        """The number as a directory name spells it, and as `--against` accepts it."""
        return f"{self.number:03d}"


def label_slug(label: str) -> str:
    """`label` as a directory-name suffix: ASCII, lowercase, hyphen-separated."""
    folded = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def figure_names(text: str, suffix: str) -> list[str]:
    """Every figure `text` names, as its marker spells it (`figures/<base>`).

    A `.tex` fragment names it twice (TikZ input and ASCII comment); both
    are read, since a fragment with only one still has that figure.
    """
    if suffix in _MARKDOWN_SUFFIXES:
        names = _FIGURE_MARKER_MD_RE.findall(text)
    else:
        inputs = [ref.removesuffix(".tex") for ref, _ in _INPUT_WITH_MARKER_RE.findall(text)]
        names = inputs + _FIGURE_MARKER_TEX_RE.findall(text)
    return list(dict.fromkeys(names))


def figure_files(draft: Path, text: str) -> list[tuple[str, Path]]:
    """(marker reference with its form, file) for each drawn figure `text` names."""
    found = []
    for name in figure_names(text, draft.suffix):
        for form in _FIGURE_FORMS:
            ref = f"{name}{form}"
            figure = _resolve_sibling(draft.parent, ref)
            if figure is not None:
                found.append((ref, figure))
    return found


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
            f"The label {label!r} is all digits, which `--against` would read as a "
            "version number. Give it a word."
        )
    for snap in versions:
        if snap.label and label_slug(snap.label) == slug:
            raise VersionError(f"{snap.path.name} already has the label {snap.label!r}.")
    return slug


def _as_read_text(raw: bytes) -> str:
    """`raw` as `Path.read_text(encoding="utf-8")` returns it, newlines and all.

    Universal newlines, so the fingerprint matches `dossier stamp`'s.
    From the bytes already read, so copy and fingerprint agree even if
    the draft is saved in between.
    """
    return raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _copy_dossier(draft: Path, staging: Path) -> None:
    """The dossier's top-level regular files: never `versions/`, and never a
    symlink, which a rollback would write back as the file it points at."""
    target = staging / DOSSIER_COPY
    target.mkdir()
    for child in sorted(dossier_dir(draft).iterdir()):
        if child.is_file() and not child.is_symlink():
            shutil.copyfile(child, target / child.name)


def _dossier_files(folder: Path) -> dict[str, bytes]:
    # `mark-revision` appends to the retrieval log after each snapshot, so it never matches.
    return {
        child.name: child.read_bytes()
        for child in folder.iterdir()
        if child.is_file() and not child.is_symlink() and child.name != RETRIEVAL_MD
    }


def _same_dossier(snap: Snapshot, draft: Path) -> bool:
    copied = snap.path / DOSSIER_COPY
    return copied.is_dir() and _dossier_files(copied) == _dossier_files(dossier_dir(draft))


def _write(draft: Path, raw: bytes, snap: Snapshot, staging: Path, with_dossier: bool) -> None:
    if with_dossier:
        _copy_dossier(draft, staging)
    (staging / snap.draft_name).write_bytes(raw)
    for ref, figure in figure_files(draft, _as_read_text(raw)):
        (staging / ref).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(figure, staging / ref)
    manifest = {key: value for key, value in asdict(snap).items() if key != "path"}
    (staging / SNAPSHOT_JSON).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def take(
    draft: Path,
    *,
    trigger: str,
    label: str = "",
    revision_label: str = "",
    with_dossier: bool = False,
) -> Snapshot | None:
    """Snapshot `draft` as its next numbered version.

    `trigger="mark-revision"` is automatic, unlabelled, and skipped
    (None) when unchanged since the latest. `trigger="manual"` is a named
    milestone, always taken. `with_dossier` also keeps the dossier's
    files under `DOSSIER_COPY`, for a rollback.
    """
    # Deferred for `_draft_fingerprint.stamp`'s reason: `chitragupta.core.draft.spec`
    # imports from this package, which re-exports this module.
    from chitragupta.core.draft.spec import digest

    if trigger not in TRIGGERS:
        raise VersionError(f"Unknown snapshot trigger {trigger!r}; expected one of {TRIGGERS}.")
    if trigger == MARK_REVISION and label:
        raise VersionError(
            "An automatic snapshot is numbered only; pass the label as revision_label."
        )
    raw = draft.read_bytes()
    fingerprint = digest(_as_read_text(raw))
    versions = list_versions(draft)
    slug = _checked_slug(label, versions) if trigger == MANUAL else ""
    if (
        trigger == MARK_REVISION
        and versions
        and versions[-1].fingerprint == fingerprint
        and (not with_dossier or _same_dossier(versions[-1], draft))
    ):
        return None
    numbered = _numbered_dirs(draft)
    number = numbered[-1][0] + 1 if numbered else 1
    name = f"{number:03d}-{slug}" if slug else f"{number:03d}"
    root = dossier_dir(draft) / VERSIONS_DIR
    snap = Snapshot(
        number=number,
        label=label,
        taken_at=datetime.now().isoformat(timespec="seconds"),
        trigger=trigger,
        revision_label=revision_label,
        fingerprint=fingerprint,
        draft_name=draft.name,
        path=root / name,
    )
    root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".tmp-", dir=root))
    try:
        _write(draft, raw, snap, staging, with_dossier)
        staging.rename(snap.path)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return snap


def _no_versions(draft: Path) -> VersionError:
    return VersionError(
        f"{draft.name} has no snapshots yet. One is taken by every `dossier mark-revision`; "
        "until then, compare against a file with `--against <file>`."
    )


def resolve(draft: Path, ref: str | None) -> Snapshot:
    """The snapshot `ref` names: a number (`2`, `002`), a label, its directory
    name (which the refusal below lists), or None for the latest."""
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
