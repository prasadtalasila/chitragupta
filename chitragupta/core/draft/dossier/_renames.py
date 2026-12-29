"""Citekeys the corpus layer recorded as renamed, swapped in a draft and its dossier for their
replacement.

Nothing is invented: the new key is the ledger's, followed to the end of its chain, and must be
citable now. A cycle or uncitable target refuses that key alone. A rejected key whose new key the
draft keeps leaves its row instead: swapping it would list a cited paper as turned down. A rename
whose PDFs differ is named for `review quotation` to re-check.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core.corpus import ledger
from chitragupta.core import ledger_tables, results
from chitragupta.core._atomic_write import temp_sibling
from chitragupta.core._journal_steps import refuse_in_flight, unchanged
from chitragupta.core.ledger_citable import citable_citekeys
from chitragupta.core.citekey_safety import citekey_pattern
from chitragupta.core.draft.dossier_files import (
    EVIDENCE_MD,
    REJECTED_MD,
    REVISIONS_MD,
    SECTIONS_MD,
    DossierError,
    dossier_dir,
    known_citekeys,
)
from chitragupta.core.draft.dossier._citekeys import section_citekeys
from chitragupta.core.draft.dossier._rejected_rows import drop_rejected, kept
from chitragupta.core.draft.dossier._upkeep_words import renamed
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import Conflict

SWAPPED_FILES = (EVIDENCE_MD, SECTIONS_MD, REJECTED_MD)


class RenamesRefused(DossierError):
    """`applied` were made; `refused` maps each old key to why not."""

    def __init__(self, applied: Applied, refused: dict[str, str]) -> None:
        self.applied, self.refused = applied, refused
        super().__init__("; ".join(refused.values()))


@dataclass(frozen=True)
class AppliedRename:
    old: str
    new: str
    same_pdf: bool
    files: tuple[str, ...]


def final(renames: dict[str, tuple[str, str, bool]], old: str) -> tuple[str, bool] | None:
    """The last key in old's chain, and whether every step kept the same PDF. None when `old` has no
    rename or its chain is a cycle.
    """
    if old not in renames:
        return None
    seen, key, same = {old}, old, True
    while key in renames:
        key, _source, same_pdf = renames[key]
        same = same and same_pdf
        if key in seen:
            return None
        seen.add(key)
    return key, same


def cited(texts, renames) -> list[str]:
    # A text without the literal key cannot match, so most keys skip the regex scan.
    return sorted(
        old for old in renames if any(old in t and citekey_pattern(old).search(t) for t in texts)
    )


class RenamedEntry(TypedDict):
    new: str
    same_pdf: bool
    sections: list[str]


def renamed_in(
    texts, renames, citekeys: set[str], sections: dict[str, list[str]]
) -> dict[str, RenamedEntry]:
    """Each cited old key whose chain ends at a key in `citekeys`, with its sections."""
    found = {}
    for old in cited(texts, renames):
        resolved = final(renames, old)
        if resolved and resolved[0] in citekeys:
            new, same = resolved
            found[old] = RenamedEntry(new=new, same_pdf=same, sections=sections.get(old, []))
    return found


def _texts(draft: Path) -> tuple[dict[Path, str], dict[Path, bytes]]:
    if not draft.is_file():
        raise DossierError(f"no draft at {draft}")
    # Before the ledger is read or anything is written: revisions.md is the only record of a swap.
    if not dossier_dir(draft).is_dir():
        raise DossierError(f"no dossier for {draft}; run `dossier init` first; nothing was changed")
    paths = [draft, *(dossier_dir(draft) / name for name in SWAPPED_FILES)]
    texts, held = {}, {}
    for path in (p for p in paths if p.is_file()):
        held[path] = path.read_bytes()
        try:
            texts[path] = _as_read_text(held[path])
        except UnicodeDecodeError as exc:
            raise DossierError(f"{path} is not UTF-8 text; nothing was changed") from exc
    return texts, held


def _write_all(texts: dict[Path, str], held: dict[Path, bytes]) -> None:
    """Each goes to a temp sibling first, and only then are all moved into place, so a midway
    failure, or a file changed since it was read, changes nothing.
    """
    temps: dict[Path, Path] = {}
    try:
        for path, text in texts.items():
            temps[path] = temp_sibling(path)
            temps[path].write_text(text, encoding="utf-8")
    except OSError as exc:
        for temp in temps.values():
            temp.unlink(missing_ok=True)
        raise DossierError(f"could not write {path}: {exc}; nothing was changed") from exc
    try:
        unchanged({path: held[path] for path in texts})
    except Conflict:
        for temp in temps.values():
            temp.unlink(missing_ok=True)
        raise
    for path, temp in temps.items():
        os.replace(temp, path)


def planned(draft: Path) -> tuple[list[tuple[str, str, bool]], dict[str, str]]:
    """Each `(old, new, same PDF)` an apply would swap, and why it would leave the others."""
    return _plan(_texts(draft)[0])


def _plan(texts: dict[Path, str]) -> tuple[list[tuple[str, str, bool]], dict[str, str]]:
    try:
        with ledger.reading() as con:
            renames = ledger_tables.renames(con)
            citable = citable_citekeys(con)
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger) as exc:
        raise DossierError(f"{exc}; run `chitragupta corpus sync` first") from exc
    plan, refused = [], {}
    for old in cited(texts.values(), renames):
        resolved = final(renames, old)
        if resolved is None:
            refused[old] = f"the recorded renames of {old} form a cycle; {old} was not changed"
        elif resolved[0] not in citable:
            refused[old] = (
                f"{old} was renamed to {resolved[0]}, but {resolved[0]} is not citable "
                f"(no parsed ledger row); {old} was not changed"
            )
        else:
            plan.append((old, *resolved))
    return plan, refused


def _log(
    draft: Path, applied: list[AppliedRename], sections: list[str], dropped: list[str]
) -> None:
    pairs = ", ".join(f"{a.old} -> {a.new}" for a in applied)
    recheck = [a.new for a in applied if not a.same_pdf]
    lines = [
        f"## {date.today().isoformat()} -- apply-renames: {pairs}",
        "",
        "Swapped citekeys sync recorded as renamed (`dossier apply-renames`). "
        + (f"Quotes to re-check: {', '.join(recheck)}." if recheck else "Same PDFs."),
    ]
    if dropped:
        lines.append(
            "Removed from rejected.md, as the draft cites or keeps their new key: "
            + ", ".join(dropped)
        )
    if sections:
        lines.append(f"Sections: {', '.join(sections)}")
    with (dossier_dir(draft) / REVISIONS_MD).open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n\n")


class Applied(NamedTuple):
    renamed: list[AppliedRename]
    dropped: list[str]


def _swap(
    texts: dict[Path, str], draft: Path, plan: list[tuple[str, str, bool]]
) -> tuple[list[AppliedRename], set[Path], list[str]]:
    """Changes `texts` in place. `rejected.md` goes last, so its check sees the swapped draft and
    evidence.
    """
    rejected = dossier_dir(draft) / REJECTED_MD
    known = (known_citekeys() or set()) | {old for old, _, _ in plan}
    applied, changed, dropped = [], set(), []
    for old, new, same in plan:
        files = []
        for path in sorted(texts, key=lambda path: path == rejected):
            before = texts[path]
            if path == rejected and kept(texts, draft, new):
                texts[path] = drop_rejected(before, old, known=known)
                if texts[path] != before:
                    dropped.append(old)
            texts[path] = citekey_pattern(old).sub(lambda _m, new=new: new, texts[path])
            if texts[path] != before:
                files.append(str(path))
                changed.add(path)
        applied.append(AppliedRename(old, new, same, tuple(files)))
    return applied, changed, dropped


def apply_renames(draft: Path) -> Applied:
    """Raises `RenamesRefused`, after applying the rest, when any was refused."""
    draft = Path(draft)
    texts, held = _texts(draft)
    plan, refused = _plan(texts)
    if not plan:
        if refused:
            raise RenamesRefused(Applied([], []), refused)
        return Applied([], [])
    by_key = section_citekeys(dossier_dir(draft), {old for old, _new, _same in plan})
    applied, changed, dropped = _swap(texts, draft, plan)
    written = (*SWAPPED_FILES, REVISIONS_MD)
    refuse_in_flight("The rename", [draft, *(dossier_dir(draft) / name for name in written)])
    _write_all({path: texts[path] for path in changed}, held)
    sections = sorted({title for old, _n, _s in plan for title in by_key.get(old, [])})
    _log(draft, applied, sections, dropped)
    result = Applied(applied, dropped)
    if refused:
        raise RenamesRefused(result, refused)
    return result


class RenameEntry(TypedDict):
    old: str
    new: str
    same_pdf: bool
    files: list[str]


class DossierApplyRenamesPayload(Envelope, results.Noted):
    """`draft` is the argument as given, which the quote re-check line names."""

    applied: list[RenameEntry]
    refused: dict[str, str]
    dropped: list[str]
    draft: str
    said: str


NOT_YET_PRINTED = ("draft",)


APPLY_RENAMES = Invocation("draft dossier apply-renames", Positional("draft", kind="path"))


@results.command(APPLY_RENAMES)
def build_dossier_apply_renames(draft: str) -> DossierApplyRenamesPayload:
    """A refused rename is a verdict here, not a refusal: the rest were applied."""
    try:
        applied, refused = apply_renames(Path(draft)), {}
    except RenamesRefused as exc:
        applied, refused = exc.applied, exc.refused
    entries = [
        RenameEntry(old=item.old, new=item.new, same_pdf=item.same_pdf, files=list(item.files))
        for item in applied.renamed
    ]
    return DossierApplyRenamesPayload(
        applied=entries,
        refused=refused,
        dropped=applied.dropped,
        draft=draft,
        said=renamed(applied.renamed, refused),
    )


def dossier_apply_renames_verdict(payload: DossierApplyRenamesPayload) -> int:
    return 1 if payload["refused"] else 0
