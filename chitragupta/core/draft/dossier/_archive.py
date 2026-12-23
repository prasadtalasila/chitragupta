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
from chitragupta.core.draft.dossier import (
    FEEDBACK_JSON,
    DossierError,
    _archive_authorship,
    _archive_tokens,
    draft_relpath,
)
from chitragupta.core.draft.dossier._archive_checks import checked_members
from chitragupta.core.draft.dossier._versions_figures import _as_read_text, figure_files
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound
from chitragupta.core.tokens import _log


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
        if not path.is_file() or journal_debris(path) or _archive_authorship.of_this_machine(path):
            continue
        if label == "dossiers" and path.name == FEEDBACK_JSON:
            continue
        if label == "review" and not with_rendered and path.suffix.lower() not in (".md", ".json"):
            continue
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if _matches(_match_target(label, relative), names):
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


def export(names: list[str], out: Path, with_rendered: bool = False) -> tuple[Path, int]:
    """Write a gzipped tar of the named drafts, their dossiers and their
    review reports (`.md`; the renders need `--with-rendered`)."""
    _archive_authorship.record_authors(bundle_members(names, False))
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


@dataclass
class RestorePlan:
    archive: Path
    new: list[Path] = field(default_factory=list)
    overwrite: list[Path] = field(default_factory=list)
    joined: list[Path] = field(default_factory=list)
    performed: bool = False
    tokens: _archive_tokens.TokenPlan = field(default_factory=_archive_tokens.TokenPlan)


def restore(archive: Path, force: bool = False) -> RestorePlan:
    """Unpack a bundle under `content/`. A dry run unless `force`.

    Restoring is this module's one destructive act, and its use case is
    where the working copy may be worth keeping.
    """
    plan = RestorePlan(archive=archive)
    with tarfile.open(archive, "r:gz") as tar:
        checked = checked_members(tar)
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
            held = plan.joined if _archive_authorship.is_journal(member.name) else plan.overwrite
            (held if target.exists() else plan.new).append(target)
        if force:
            refuse_in_flight("The restore", plan.new + plan.overwrite + plan.joined)
            _archive_authorship.unpack(tar, members, plan.joined)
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
