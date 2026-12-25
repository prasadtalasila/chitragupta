"""Path identity, the corpus fingerprint, and the constants every other submodule in this package
needs. Every submodule imports from here and this imports none of them before its last lines, which
keeps the package a DAG.
"""

import hashlib
import re
import sqlite3
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.ledger_citable import PARSED
from chitragupta.core.refusals import Conflict, Refusal

# One constant per dossier filename.
SCOPE_MD = "scope.md"


# One per genre skill. Not validated: a refusal would block a draft over a label.
# `core/review/_units.py`'s genre-to-unit table is checked against it; otherwise a new genre is
# silently measured at the fallback.
GENRES = (
    "survey",
    "thesis-chapter",
    "textbook-chapter",
    "tutorial",
    "deep-research",
    "digest",
    "research-paper",
)


EVIDENCE_MD = "evidence.md"


REJECTED_MD = "rejected.md"


SECTIONS_MD = "sections.md"


STEERING_MD = "steering.md"


REVISIONS_MD = "revisions.md"


RETRIEVAL_MD = "retrieval.md"


# A `retrieval.md` `mode` that can't collide with a real logged call.
_REVISION_MARKER_MODE = "revision"


# Opt-in. Outside `FILES`, or `status` would report it as a gap in every dossier.
OUTLINE_MD = "outline.md"

# Written only for a research paper; outside `FILES` for the reason above.
PAPER_MD = "paper.md"

# Outside `FILES`, as `paper.md` is.
STYLE_MD = "style.md"

# Outside `FILES`, as `style.md` is.
STYLE_DISMISSED_MD = "style-dismissed.md"
STYLE_FIXED_MD = "style-fixed.md"
# `review feedback` deletes it: never in a snapshot or an export, since a comment is kept nowhere.
FEEDBACK_JSON = "feedback.json"

FIGURE_CONVENTIONS_MD = "figure-conventions.md"


# In `status` order; the value is how `status` counts entries.
FILES: dict[str, str] = {
    SCOPE_MD: "prose",
    EVIDENCE_MD: "blocks",
    REJECTED_MD: "rows",
    SECTIONS_MD: "rows",
    STEERING_MD: "prose",
    REVISIONS_MD: "prose",
    RETRIEVAL_MD: "rows",
}


class DossierError(Refusal):
    pass


def dossier_dir(draft: Path) -> Path:
    """Raises for a draft outside `content/drafts/`: an unmirrored dossier would be found by nothing
    later. One directory per *draft* (name appended), so two drafts in a topic keep separate
    dossiers.
    """
    mirrored = config.mirrored_dir(draft, config.DRAFTS_DIR, config.DOSSIERS_DIR)
    if mirrored is None:
        raise DossierError(
            f"{draft} is not under {config.DRAFTS_DIR}. A dossier mirrors its "
            "draft's path, so the draft has to live where the genre skills "
            "save it."
        )
    target = mirrored / Path(draft).stem
    # `mirrored_dir` keeps the draft side in; the target side can still escape via a symlinked
    # topic directory.
    if not config.resolves_inside(target, config.DOSSIERS_DIR):
        raise DossierError(
            f"{target} resolves to {target.resolve()}, outside "
            f"{config.DOSSIERS_DIR.resolve()}. A dossier is only useful where "
            "the rest of the pipeline looks for it, and a copy of content/ is "
            "meant to be the whole record of the work -- remove the symlink on "
            "the topic directory, or point [content].dir (config.toml) at the "
            "tree you are really working in."
        )
    return target


def draft_name(draft: Path) -> str:
    resolved = Path(draft).resolve()
    try:
        relative = resolved.relative_to(config.DRAFTS_DIR.resolve())
    except ValueError:
        return Path(draft).stem
    return relative.with_suffix("").as_posix()


def find_draft(dossier: Path) -> Path | None:
    """None when it is no longer on disk. Tries every suffix a genre skill emits."""
    try:
        relative = dossier.resolve().relative_to(config.DOSSIERS_DIR.resolve())
    except ValueError:
        return None
    for suffix in (".md", ".tex"):
        candidate = config.DRAFTS_DIR / f"{relative}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def all_dossiers() -> list[Path]:
    """Nearest-first by name."""
    if not config.DOSSIERS_DIR.is_dir():
        return []
    found = {path.parent for path in config.DOSSIERS_DIR.rglob("*.md") if path.name in FILES}
    # A snapshot's copy, `<dossier>/versions/<snapshot>/dossier` (_versions.py), is no dossier.
    return sorted(d for d in found if (d.name, d.parent.parent.name) != ("dossier", "versions"))


def _corpus_rows() -> list[sqlite3.Row] | None:
    """Parsed only: an unparsed row is not citable. None if there is no readable ledger, or it stays
    busy past sqlite's default timeout, which must not be 0: a reader overlapping a commit would
    read as "no ledger". `ledger.read_connection`: an inspection must not lock or migrate.
    """
    try:
        con = ledger.read_connection()
    except (ledger.NoLedger, sqlite3.Error):
        return None
    try:
        con.row_factory = sqlite3.Row
        return con.execute(
            "SELECT citekey, title, parsed_path, status, collections FROM items WHERE status = ?",
            (PARSED,),
        ).fetchall()
    except sqlite3.DatabaseError:
        return None
    finally:
        con.close()


def known_citekeys() -> set[str] | None:
    """None distinguishes "no corpus" from "an empty corpus"."""
    rows = _corpus_rows()
    return None if rows is None else {row["citekey"] for row in rows}


def digest(citekeys: set[str]) -> str:
    """Order-independent."""
    joined = "\n".join(sorted(citekeys))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


# Absent in a hand-written dossier, which just loses the drift check.
_CORPUS_LINE = re.compile(
    r"^-\s*corpus:\s*(\d+)\s+citekeys?,\s*digest\s*`?([0-9a-f]+)`?", re.MULTILINE
)


def _recorded(dossier: Path, key: str) -> str | None:
    """None for no file, no line or no value."""
    scope = dossier / SCOPE_MD
    if not scope.is_file():
        return None
    for line in scope.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith(f"- {key}:"):
            return stripped.split(":", 1)[1].strip() or None
    return None


def recorded_genre(dossier: Path) -> str | None:
    return _recorded(dossier, "genre")


def recorded_style(dossier: Path) -> str | None:
    return _recorded(dossier, "style")


def require_own_dossier(draft: Path) -> None:
    """`a.md` and `a.tex` in one folder map to one dossier; its `- draft:` line names the file it is
    of, compared by name alone as review reports are. A dossier naming none is anyone's.
    """
    target = dossier_dir(draft)
    recorded = _recorded(target, "draft")
    owner = re.split(r"[\\/]", recorded)[-1] if recorded else None
    if owner is not None and owner != Path(draft).name:
        raise Conflict(
            f"{target} is the dossier of {owner}, and {Path(draft).name} would share it: a "
            "dossier is named by the draft's stem alone. Nothing was written. Rename one of the "
            "two drafts to give each its own dossier."
        )


def recorded_corpus(dossier: Path) -> tuple[int, str] | None:
    """(citekey count, digest) as recorded at draft time."""
    scope = dossier / SCOPE_MD
    if not scope.is_file():
        return None
    match = _CORPUS_LINE.search(scope.read_text(encoding="utf-8"))
    if not match:
        return None
    return int(match.group(1)), match.group(2)


_SECTIONS_TEMPLATE = """# Sections and their citekeys

<!-- Rebuildable from the draft, and worth keeping anyway: a revision can
     see which section owns a citation without reading the draft. -->

| section | citekeys |
|---|---|
"""


def draft_relpath(draft: Path) -> str:
    try:
        return Path(draft).resolve().relative_to(config.PROJECT_ROOT).as_posix()
    except ValueError:
        return str(draft)


_ROW_SPLIT = re.compile(r"(?<!\\)\|")


def _resolve_dossier(draft_or_dossier: Path) -> Path:
    path = Path(draft_or_dossier)
    return path if path.is_dir() else dossier_dir(path)


def dossier_name(dossier: Path) -> str:
    try:
        return dossier.resolve().relative_to(config.DOSSIERS_DIR.resolve()).as_posix()
    except ValueError:
        return dossier.name


# Re-exported. Position is load-bearing: each submodule imports the core names above from this
# module, so importing them earlier would fail.
# pylint: disable=wrong-import-position
from chitragupta.core.draft.dossier._argument import ArgumentFields, Objection, argument_fields
from chitragupta.core.draft.dossier._archive import export, restore
from chitragupta.core.draft.dossier._citekeys import citekeys_by_section
from chitragupta.core.draft.dossier._glossary import glossary_terms
from chitragupta.core.draft.dossier._create import init
from chitragupta.core.draft.dossier._drift import drift, drift_all
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._list import (
    DossierEntry,
    DossierListPayload,
    build_dossier_list,
)
from chitragupta.core.draft.dossier._retrieval import log_retrieval
from chitragupta.core.draft.dossier._sections import sections, sections_markdown
from chitragupta.core.draft.dossier._versions import (
    Snapshot,
    VersionError,
    list_versions,
    resolve,
    take,
)
