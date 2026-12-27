"""`dossier export`/`restore`: bundling a set of dossiers into one tar.gz, and unpacking one
back.
"""

import os
import tarfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from chitragupta.core import config, events, results
from chitragupta.core._journal_steps import journal_debris, refuse_in_flight
from chitragupta.core.draft.dossier import (
    FEEDBACK_JSON,
    DossierError,
    _archive_authorship,
    _archive_portable,
    _archive_saved,
    _archive_times,
    _archive_tokens,
    _archive_version,
    _archive_write,
    draft_relpath,
)
from chitragupta.core.draft.dossier._archive_checks import checked_archive
from chitragupta.core.draft.dossier._archive_match import match_target, matches
from chitragupta.core.draft.dossier._archive_name import free_archive_name
from chitragupta.core.draft.dossier._archive_targets import refuse_blocked
from chitragupta.core.draft.dossier._versions_figures import _as_read_text, figure_files
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.printable import printable
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.tokens import _log


def bundle_members(names: list[str], with_rendered: bool) -> list[tuple[Path, str]]:
    """(file on disk, name inside the archive). Names are relative to `content/`, so a bundle
    restores into a differently configured `[content].dir`. Review reports are included by default;
    only heavy renders need `--with-rendered`.
    """
    roots = [
        ("drafts", config.DRAFTS_DIR),
        ("dossiers", config.DOSSIERS_DIR),
        ("review", config.REVIEW_DIR),
    ]
    if with_rendered:
        roots.append(("rendered", config.RENDERED_DIR))

    members: list[tuple[Path, str]] = []
    for label, root in roots:
        if root.is_dir():
            members.extend(_root_members(label, root, names, with_rendered))
    return members


def _root_members(
    label: str, root: Path, names: list[str], with_rendered: bool
) -> list[tuple[Path, str]]:
    members: dict[Path, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or journal_debris(path):
            continue
        if label == "dossiers" and path.name == FEEDBACK_JSON:
            continue
        if label == "review" and not with_rendered and path.suffix.lower() not in (".md", ".json"):
            continue
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if _archive_authorship.of_this_machine(f"{label}/{relative}"):
            continue
        if matches(match_target(label, relative), names):
            members[path] = f"{label}/{relative.as_posix()}"
            if label == "drafts" and names and _archive_authorship.a_draft(relative):
                for figure in _figures_of(path):
                    members[figure] = f"{label}/{figure.relative_to(root).as_posix()}"
    return sorted(members.items(), key=lambda member: member[1])


def _figures_of(draft: Path) -> list[Path]:
    """A file that is not UTF-8 is bundled as it is, with no figures looked up."""
    try:
        text = _as_read_text(draft.read_bytes())
    except UnicodeDecodeError:
        return []
    return [figure for _, figure in figure_files(draft, text)]


def _version_bundle(
    names: list[str], with_rendered: bool, at: str
) -> tuple[list[tuple[Path, str]], dict[str, bytes], dict[str, str]]:
    if with_rendered:
        raise UsageRefused("--at does not go with --with-rendered: a version holds no renders.")
    name = _archive_version.one_name(names)
    snap, members = _archive_version.version_members(name, at)
    authors = _archive_version.version_authors(name, snap)
    return members, authors, {_archive_version.VERSION_HEADER: snap.ref}


def export(
    names: list[str],
    out: Path,
    with_rendered: bool = False,
    at: str | None = None,
) -> tuple[Path, int]:
    """The renders need `with_rendered`. `at` bundles one version, and nothing written after it."""
    header: dict[str, str] = {}
    authors: dict[str, bytes] = {}
    if at is None:
        _archive_authorship.record_authors(bundle_members(names, False))
        members = bundle_members(names, with_rendered)
    else:
        members, authors, header = _version_bundle(names, with_rendered, at)
    if not members:
        raise DossierError(
            "Nothing to export"
            + (
                f" matching {_archive_saved.listed(names)}"
                if names
                else f" under {config.CONTENT_DIR}"
            )
            + "."
        )
    # `restore` refuses a link member, so an archive holding one could never come back.
    for path, name in members:
        if path.is_symlink():
            raise DossierError(
                f"{draft_relpath(config.CONTENT_DIR)}/{printable(name)} is a symlink, and "
                "a backup holds only files. "
                "Replace it with the file it points to, then export again."
            )
    out.parent.mkdir(parents=True, exist_ok=True)
    with _archive_write.held_for(out) as held:
        with _archive_write.packed(held, members, header) as archive:
            for name, lines in authors.items():
                _archive_tokens.add_bytes(archive, name, lines)
            named = [name for _, name in members]
            carried = at is None and _archive_tokens.add_member(archive, named)
        os.replace(held, out)
    _note_names(named)
    return out, len(members) + len(authors) + bool(carried)


def _note_names(names: list[str]) -> None:
    """Never a refusal: the name may be inside a version, where nobody can rename it."""
    odd = [name for name in names if _archive_portable.unfit(name, windows=True)]
    control = [name for name in odd if _archive_portable.has_control(name)]
    if control:
        events.note(
            "This backup cannot be restored until each file with a control character in its name "
            f"is renamed: {_archive_saved.listed(control)}."
        )
    windows = [name for name in odd if not _archive_portable.has_control(name)]
    if windows:
        events.note(
            "This backup cannot be restored on Windows as it is, since no file there can have the "
            f"name of {_archive_saved.listed(windows)}."
        )


@dataclass
class RestorePlan:
    archive: Path
    new: list[Path] = field(default_factory=list)
    overwrite: list[Path] = field(default_factory=list)
    joined: list[Path] = field(default_factory=list)
    performed: bool = False
    # The files saved first, by their names in a backup, and the backup file that then holds them.
    save: list[str] = field(default_factory=list)
    saved: str | None = None
    tokens: _archive_tokens.TokenPlan = field(default_factory=_archive_tokens.TokenPlan)


def _restored(checked: list[tarfile.TarInfo]) -> list[tarfile.TarInfo]:
    """But for the token log. An older release's archive may hold files of its own machine, and no
    backup may bring or replace what `review feedback` is about to delete.
    """
    return [
        member
        for member in checked
        if member.name != _archive_tokens.MEMBER
        and not _archive_authorship.of_this_machine(member.name)
        and not (member.name.startswith("dossiers/") and member.name.endswith(f"/{FEEDBACK_JSON}"))
    ]


def restore_targets(archive: Path) -> list[Path]:
    """The files a restore would write, by the names alone: the token log is not read."""
    with checked_archive(archive) as (_, checked):
        members = _restored(checked)
        refuse_blocked(members)
        return [config.CONTENT_DIR / each.name for each in members if each.isfile()]


def restore(archive: Path, force: bool = False, snapshots: bool = False) -> RestorePlan:
    """A dry run unless `force`: restoring overwrites the working copy. `snapshots`: see
    `_archive_saved.to_save`.
    """
    plan = RestorePlan(archive=archive)
    with checked_archive(archive) as (tar, checked):
        log = next((member for member in checked if member.name == _archive_tokens.MEMBER), None)
        members = _restored(checked)
        plan.tokens = _archive_tokens.plan(tar, log)
        refuse_blocked(members)
        for member in members:
            if not member.isfile():
                continue
            target = config.CONTENT_DIR / member.name
            held = plan.joined if _archive_authorship.is_journal(member.name) else plan.overwrite
            (held if target.exists() else plan.new).append(target)
        differing = _archive_saved.changed(tar, members, plan.overwrite)
        plan.save = _archive_saved.to_save(
            differing, plan.overwrite, snapshots=snapshots, taken=force
        )
        if force:
            refuse_in_flight("The restore", plan.new + plan.overwrite + plan.joined)
            plan.saved = _archive_saved.save(plan.save) if plan.save else None
            kept = _archive_times.renew(members, set(differing))
            with _archive_saved.told_if_stopped(plan.saved, snapshots):
                _archive_authorship.unpack(tar, members, plan.joined, kept)
                if plan.tokens.add:
                    _log.append_rows(plan.tokens.add)
            plan.performed = True
    return plan


class DossierExportPayload(Envelope, results.Noted):
    archive: str
    count: int
    size: int
    tokens_lines: int


EXPORT = Invocation(
    "draft dossier export",
    Positional("names"),
    Option("out", "--out", kind="path"),
    Option("at", "--at"),
    Flag("with_rendered", "--with-rendered"),
)


@results.command(EXPORT)
def build_dossier_export(
    names: list[str],
    *,
    out: "str | None" = None,
    with_rendered: bool = False,
    at: "str | None" = None,
) -> DossierExportPayload:
    named = Path(out) if out else free_archive_name(names, at)
    written, count = export(names, named, with_rendered, at)
    return DossierExportPayload(
        archive=str(written),
        count=count,
        size=written.stat().st_size,
        tokens_lines=_archive_tokens.lines_in(written),
    )


class DossierRestorePayload(Envelope, results.Noted):
    archive: str
    content_dir: str
    performed: bool
    saved: str | None
    new: list[str]
    overwrite: list[str]
    joined: list[str]
    tokens_add: int
    tokens_present: int


RESTORE = Invocation(
    "draft dossier restore", Positional("archive", kind="path"), Flag("force", "--force")
)


@results.command(RESTORE)
def build_dossier_restore(
    archive: str, *, force: bool = False, snapshots: bool = False
) -> DossierRestorePayload:
    path = Path(archive)
    plan = restore(path, force, snapshots)
    if plan.save and not force:
        events.note(_archive_saved.will_save(plan.save))
    return DossierRestorePayload(
        archive=str(path),
        content_dir=draft_relpath(config.CONTENT_DIR),
        performed=plan.performed,
        saved=plan.saved,
        new=[draft_relpath(target) for target in plan.new],
        overwrite=[draft_relpath(target) for target in plan.overwrite],
        joined=[draft_relpath(target) for target in plan.joined],
        tokens_add=len(plan.tokens.add),
        tokens_present=plan.tokens.present,
    )
