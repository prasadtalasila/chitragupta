"""`dossier export`/`restore`: bundling a set of dossiers (and
optionally their renders) into one tar.gz, and unpacking one back.
"""

import tarfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path, PurePosixPath

from chitragupta.core import config, results
from chitragupta.core._journal_steps import journal_debris, refuse_in_flight
from chitragupta.core import review
from chitragupta.core.draft.dossier import DossierError, _archive_tokens, draft_relpath
from chitragupta.core.draft.dossier._versions_figures import _as_read_text, figure_files
from chitragupta.core.policy.scope import DRAFT_SUFFIXES
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound
from chitragupta.core.tokens import _log

# The only top-level directories `restore` unpacks: a whitelist, so a
# hostile tarball cannot write elsewhere. Every root `bundle_members`
# emits must be here, or the whole archive is refused on restore.
ARCHIVE_ROOTS = ("drafts", "dossiers", "rendered", "review")


def _matches(relative: PurePosixPath, names: list[str]) -> bool:
    if not names:
        return True
    text = relative.as_posix()
    stem = relative.with_suffix("").as_posix()
    return any(text == name or stem == name or text.startswith(f"{name}/") for name in names)


def _strip_aid_suffix(relative: PurePosixPath) -> PurePosixPath:
    """`survey.provenance.md` -> `survey`, for matching a review report
    against the draft it belongs to.

    Strips the aid suffix only if it is in `review.AIDS`, so a draft
    named `survey.v2.md` keeps its `.v2`.
    """
    stem = relative.with_suffix("")
    if stem.suffix.lstrip(".") in review.AIDS:
        return stem.with_suffix("")
    return stem


def _strip_sidecar_suffix(relative: PurePosixPath) -> PurePosixPath:
    """`survey.evidence.pdf` -> `survey`, for matching a draft's evidence
    sidecar against the draft it belongs to.

    Without it an export silently left out the draft's evidence. Exactly
    `.evidence`, for the `survey.v2` reason `_strip_aid_suffix` gives.
    """
    # Deferred: `chitragupta/core/evidence_appendix.py` imports this package,
    # so a module-level import is circular. Spelling "evidence" here
    # instead would let the writer, this matcher and .gitignore drift.
    from chitragupta.core import evidence_appendix

    stem = relative.with_suffix("")
    if stem.suffix.lstrip(".") == evidence_appendix.SUFFIX:
        return stem.with_suffix("")
    return relative


def bundle_members(names: list[str], with_rendered: bool) -> list[tuple[Path, str]]:
    """(file on disk, name inside the archive) for everything to back up.

    Names are relative to `content/`, so a bundle restores into a
    differently configured `[content].dir`. Review `.md` reports and
    `.json` payloads are included by default: a draft's evidence must be
    findable from it, by people and tools (#127); only heavy renders
    need `--with-rendered`.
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
        if not path.is_file() or journal_debris(path) or _of_this_machine(path):
            continue
        if label == "review" and not with_rendered and path.suffix.lower() not in (".md", ".json"):
            continue
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if _matches(_match_target(label, relative), names):
            members[path] = f"{label}/{relative.as_posix()}"
            if label == "drafts" and names and _a_draft(relative):
                for figure in _figures_of(path):
                    members[figure] = f"{label}/{figure.relative_to(root).as_posix()}"
    return sorted(members.items(), key=lambda member: member[1])


def _a_draft(relative: PurePosixPath) -> bool:
    return relative.suffix in DRAFT_SUFFIXES and "figures" not in relative.parts


def _figures_of(draft: Path) -> list[Path]:
    """A file that is not UTF-8 is bundled as it is, with no figures looked up."""
    try:
        text = _as_read_text(draft.read_bytes())
    except UnicodeDecodeError:
        return []
    return [figure for _, figure in figure_files(draft, text)]


def _match_target(label: str, relative: PurePosixPath) -> PurePosixPath:
    """What one archive member's path is matched against a draft name as.

    A dossier is one directory deeper than its draft, so match its
    parent. Reports and the evidence sidecar carry an extra suffix, so
    strip exactly that one (not "two suffixes", which breaks
    `survey.v2.md`). Other renders need no adjustment.
    """
    if label == "dossiers":
        return relative.parent
    if label == "review":
        return _strip_aid_suffix(relative)
    if label == "rendered":
        return _strip_sidecar_suffix(relative)
    return relative


def _of_this_machine(path: Path) -> bool:
    from chitragupta.core.draft import authorship

    held = path.parent.name == authorship.AUTHORSHIP_DIR
    return held and path.name in authorship.MACHINE_FILES


def _record_authors(members: list[tuple[Path, str]]) -> None:
    """What is on disk and not yet recorded, before it leaves this machine:
    elsewhere it would be credited to whoever records next."""
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft import authorship
    from chitragupta.core.draft.dossier import _checkpoints

    for path, name in members:
        root, _, relative = name.partition("/")
        if root != "drafts" or not _a_draft(PurePosixPath(relative)):
            continue
        if authorship.journal_files(path):
            authorship.at_snapshot(path, _checkpoints.run_session(), ends_run=False)


def export(names: list[str], out: Path, with_rendered: bool = False) -> tuple[Path, int]:
    """Write a gzipped tar of the named drafts, their dossiers and their
    review reports (`.md`; the renders need `--with-rendered`)."""
    _record_authors(bundle_members(names, False))
    members = bundle_members(names, with_rendered)
    if not members:
        raise DossierError(
            "Nothing to export"
            + (f" matching {', '.join(names)}" if names else f" under {config.CONTENT_DIR}")
            + "."
        )
    # `restore` refuses a link member, so an archive holding one could never come back.
    for path, name in members:
        if path.is_symlink():
            raise DossierError(
                f"{draft_relpath(config.CONTENT_DIR)}/{name} is a symlink, and a backup holds "
                "only files. "
                "Replace it with the file it points to, then export again."
            )
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, "w:gz") as archive:
        for path, name in members:
            archive.add(path, arcname=name)
        carried = _archive_tokens.add_member(archive, [name for _, name in members])
    return out, len(members) + bool(carried)


def _checked_members(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    """Every member, having refused the whole archive if any is unsafe.

    Wholesale: a partially extracted backup looks like it worked.
    `extractall(filter="data")` repeats the traversal checks; this layer
    names *which* member was wrong and limits writes to our directories.
    """
    checked: list[tarfile.TarInfo] = []
    for member in archive.getmembers():
        if not (member.isfile() or member.isdir()):
            raise DossierError(
                f"{member.name!r} is not a regular file or directory "
                "(a link or device node). Refusing the whole archive."
            )
        name = PurePosixPath(member.name)
        if member.name == _archive_tokens.MEMBER and member.isfile():
            checked.append(member)
            continue
        if name.is_absolute() or ".." in name.parts:
            raise DossierError(
                f"{member.name!r} escapes the extraction directory. Refusing the whole archive."
            )
        if not name.parts or name.parts[0] not in ARCHIVE_ROOTS:
            raise DossierError(
                f"{member.name!r} is not under {'/, '.join(ARCHIVE_ROOTS)}/. "
                "Refusing the whole archive."
            )
        checked.append(member)
    return checked


@dataclass
class RestorePlan:
    archive: Path
    new: list[Path] = field(default_factory=list)
    overwrite: list[Path] = field(default_factory=list)
    joined: list[Path] = field(default_factory=list)
    performed: bool = False
    tokens: _archive_tokens.TokenPlan = field(default_factory=_archive_tokens.TokenPlan)


def _is_journal(name: str) -> bool:
    from chitragupta.core.draft import authorship

    parts = PurePosixPath(name).parts
    inside = parts[-3:-1] == (authorship.AUTHORSHIP_DIR, "journal")
    return parts[0] == "dossiers" and inside and name.endswith(".jsonl")


def _unpack(tar: tarfile.TarFile, members: list[tarfile.TarInfo], joined: list[Path]) -> None:
    from chitragupta.core.draft import authorship

    config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    whole = [member for member in members if config.CONTENT_DIR / member.name not in joined]
    tar.extractall(config.CONTENT_DIR, members=whole, filter="data")
    for member in members:
        target = config.CONTENT_DIR / member.name
        if target in joined:
            authorship.join_lines(target, tar.extractfile(member).read())


def restore(archive: Path, force: bool = False) -> RestorePlan:
    """Unpack a bundle under `content/`. A dry run unless `force`.

    Restoring is this module's one destructive act, and its use case is
    where the working copy may be worth keeping.
    """
    plan = RestorePlan(archive=archive)
    with tarfile.open(archive, "r:gz") as tar:
        checked = _checked_members(tar)
        logs = [member for member in checked if member.name == _archive_tokens.MEMBER]
        if len(logs) > 1:
            raise DossierError(
                f"The archive holds {_archive_tokens.MEMBER} {len(logs)} times. "
                "Refusing the whole archive."
            )
        log = logs[0] if logs else None
        members = [member for member in checked if member.name != _archive_tokens.MEMBER]
        plan.tokens = _archive_tokens.plan(tar, log)
        for member in members:
            if not member.isfile():
                continue
            target = config.CONTENT_DIR / member.name
            held = plan.joined if _is_journal(member.name) else plan.overwrite
            (held if target.exists() else plan.new).append(target)
        if force:
            refuse_in_flight("The restore", plan.new + plan.overwrite + plan.joined)
            _unpack(tar, members, plan.joined)
            if plan.tokens.add:
                _log.append_rows(plan.tokens.add)
            plan.performed = True
    return plan


class DossierExportPayload(Envelope, results.Noted):
    archive: str
    count: int
    size: int
    tokens_lines: int


def default_archive_name(names: list[str]) -> Path:
    label = "-".join(name.replace("/", "-") for name in names) or "all"
    return Path(f"drafts-{label}-{date.today().isoformat()}.tar.gz")


EXPORT = Invocation(
    "draft dossier export",
    Positional("names"),
    Option("out", "--out", kind="path"),
    Flag("with_rendered", "--with-rendered"),
)


@results.command(EXPORT)
def build_dossier_export(
    names: list[str], *, out: "str | None" = None, with_rendered: bool = False
) -> DossierExportPayload:
    written, count = export(names, Path(out) if out else default_archive_name(names), with_rendered)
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
    new: list[str]
    overwrite: list[str]
    joined: list[str]
    tokens_add: int
    tokens_present: int


RESTORE = Invocation(
    "draft dossier restore", Positional("archive", kind="path"), Flag("force", "--force")
)


@results.command(RESTORE)
def build_dossier_restore(archive: str, *, force: bool = False) -> DossierRestorePayload:
    path = Path(archive)
    if not path.is_file():
        raise NotFound(f"No such archive: {path}")
    try:
        plan = restore(path, force)
    except tarfile.TarError as exc:
        raise DossierError(str(exc)) from exc
    return DossierRestorePayload(
        archive=str(path),
        content_dir=draft_relpath(config.CONTENT_DIR),
        performed=plan.performed,
        new=[draft_relpath(target) for target in plan.new],
        overwrite=[draft_relpath(target) for target in plan.overwrite],
        joined=[draft_relpath(target) for target in plan.joined],
        tokens_add=len(plan.tokens.add),
        tokens_present=plan.tokens.present,
    )
