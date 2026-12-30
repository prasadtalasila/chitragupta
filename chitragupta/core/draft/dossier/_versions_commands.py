"""`dossier snapshot` and `versions`' builders: `_versions` keeps the snapshots."""

import re
import shlex
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, failures, results
from chitragupta.core.journal import refuse_in_flight
from chitragupta.core.draft.authorship._store import open_path
from chitragupta.core.draft.dossier_files import RETRIEVAL_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._retrieval import append_revision
from chitragupta.core.draft.dossier._versions import DOSSIER_COPY, _checked_slug, take_or_held
from chitragupta.core.draft.snapshots import MANUAL, Snapshot, latest_kept, list_versions
from chitragupta.core.draft.dossier._versions_figures import figure_files
from chitragupta.core.failures import as_read_text
from chitragupta.core.draft.dossier._versions_same import holds
from chitragupta.core.text_digest import digest
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import EnvironmentRefused, NotFound


class DossierSnapshotPayload(Envelope, results.Noted):
    draft: str
    snapshot: str
    number: int
    label: str
    taken: bool  # false when nothing changed: the version named is the one that holds the text
    said: str  # the result as sentences


SNAPSHOT = Invocation(
    "draft dossier snapshot",
    Positional("draft", kind="path"),
    Option("label", "--label"),
    Flag("new_revision", "--new-revision"),
)


# A snapshot taken by hand ends an agent's run, so it is never skipped during one. The file alone
# tells: one that cannot be read may stand for a run.
def _run_may_be_open(draft: Path) -> bool:
    return open_path(draft).exists()


def unchanged_since(draft: Path) -> Snapshot | None:
    """The version `dossier snapshot` would name instead of taking one."""
    snap = latest_kept(list_versions(draft))
    if snap is None or not named_by_hand(snap) or _run_may_be_open(draft) or not draft.is_file():
        return None
    raw = draft.read_bytes()
    same = holds(snap, draft, raw, digest(as_read_text(raw, draft)), with_dossier=True)
    return snap if same else None


def compared_files(draft: Path) -> list[Path]:
    """What decides that, beside the draft and its dossier's files."""
    text = as_read_text(draft.read_bytes(), draft) if draft.is_file() else ""
    snap = latest_kept(list_versions(draft))
    figures = [path for _, path in figure_files(draft, text)]
    return [*figures, open_path(draft), *([snap.manifest] if snap else [])]


def check_label(draft: str, label: str) -> None:
    _checked_slug(label, list_versions(Path(draft)))


@results.command(SNAPSHOT)
def build_dossier_snapshot(
    draft: str, label: str, *, new_revision: bool = False
) -> DossierSnapshotPayload:
    """`new_revision` also marks a revision, but starts no agent run, which `mark-revision` can."""
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    if new_revision:
        refuse_in_flight("The snapshot", [dossier_dir(path) / RETRIEVAL_MD])
    snap, taken = take_or_held(
        path,
        trigger=MANUAL,
        label=label,
        with_dossier=True,
        skips_after=None if _run_may_be_open(path) else named_by_hand,
    )
    named = draft_relpath(path)
    said = f"Snapshot {snap.path.name} of {named}" if taken else _none_taken(snap)
    if new_revision:
        _mark_revision(path, snap, taken, label)
        said += f"{'.' if taken else ''} A new revision pass was started: {label}."
    return DossierSnapshotPayload(
        draft=named,
        snapshot=snap.path.name,
        number=snap.number,
        label=snap.label,
        taken=taken,
        said=said,
    )


# A picture a draft shows is in no version, so its change goes unseen and the words claim nothing of
# it. The retrieval log is kept but never compared: it is no note.
def unchanged_words(snap: Snapshot) -> str:
    return f"No text, TikZ figure or dossier note has changed since {snap.ref}, {snap.label}"


def _none_taken(snap: Snapshot) -> str:
    return f"{unchanged_words(snap)}. No new version was taken."


def _mark_revision(draft: Path, snap: Snapshot, taken: bool, label: str) -> None:
    try:
        append_revision(draft, label)
    except OSError as error:
        # The cause alone: its fix says to run this again, which the label just used refuses.
        cause = str(failures.explained(error) or error).partition("\n")[0]
        words = shlex.join(["draft", "dossier", "mark-revision", str(draft), "--label", label])
        left = (
            f"The version was kept, as {snap.path.name}, but its revision row is missing. "
            f"Once this is fixed, `{words}` adds the row."
            if taken
            else f"{_none_taken(snap)} The new revision pass was not started. "
            f"Once this is fixed, `{words}` starts it."
        )
        raise EnvironmentRefused(f"{cause}\n{left}") from error


# A label the webapp or a rollback made: `<kind>-<YYYYMMDD>-<HHMMSS>-<hex4>`.
_MADE_LABEL = re.compile(r"^(.+?)-\d{8}-\d{6}-[0-9a-f]{4}$")


def taken_by(snap: Snapshot) -> str:
    made = _MADE_LABEL.match(snap.label) if snap.trigger == MANUAL else None
    return made.group(1) if made else snap.trigger


def named_by_hand(snap: Snapshot) -> bool:
    return taken_by(snap) == MANUAL


class VersionEntry(TypedDict):
    number: int
    label: str
    taken_at: str
    trigger: str
    revision_label: str
    fingerprint: str
    draft_name: str
    path: str
    has_dossier: bool
    taken_by: str
    phase: str | None
    skill: str | None
    harness: str | None
    session: str | None


class DossierVersionsPayload(Envelope, results.Noted):
    draft_name: str
    dossier_versions: list[VersionEntry]


# The name is the text's.
NOT_YET_PRINTED = ("draft_name",)

VERSIONS = Invocation("draft dossier versions", Positional("draft", kind="path"))


@results.command(VERSIONS)
def build_dossier_versions(draft: str, *, as_json: bool = False) -> DossierVersionsPayload:
    """With `as_json` a version directory resolving outside `content/` raises; the text never reads
    that path.
    """
    path = Path(draft)
    entries = [_version_entry(snap, strict=as_json) for snap in list_versions(path)]
    return DossierVersionsPayload(draft_name=path.name, dossier_versions=entries)


def _version_entry(snap: Snapshot, *, strict: bool) -> VersionEntry:
    entry = asdict(snap)
    entry["has_dossier"] = (snap.path / DOSSIER_COPY).is_dir()
    entry["taken_by"] = taken_by(snap)
    try:
        entry["path"] = snap.path.resolve().relative_to(config.CONTENT_DIR.resolve()).as_posix()
    except ValueError:
        if strict:
            raise
        entry["path"] = snap.path.as_posix()
    return entry
