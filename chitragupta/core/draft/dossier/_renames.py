"""Citekeys the corpus layer recorded as renamed, found in a draft and
swapped for their replacement (plans/1211-cg-collections-and-renames.md).

`chitragupta/core/corpus/sync_renames.py` records `old -> new` and edits nothing;
this swaps them in the draft, `evidence.md`, `sections.md` and
`rejected.md` (so a declined paper stays declined). Then any key the
draft cites or `evidence.md` keeps leaves `rejected.md` (#1449): a
renamed duplicate's rejection would otherwise list a cited paper as
turned down. That sweep runs even when no rename applies.

**Nothing is invented.** The new key is the ledger's, followed to the
end of its chain, and must be citable now. A cycle or uncitable target
refuses that key alone. A rename whose PDFs differ is named for
`review quotation` to re-check.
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
from chitragupta.core.ledger_citable import citable_citekeys
from chitragupta.core.citekey_safety import citekey_pattern
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    REJECTED_MD,
    REVISIONS_MD,
    SECTIONS_MD,
    _ROW_SPLIT,
    DossierError,
    dossier_dir,
)
from chitragupta.core.draft.dossier._citekeys import section_citekeys
from chitragupta.core.draft.dossier._sections import _citekeys
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional

SWAPPED_FILES = (EVIDENCE_MD, SECTIONS_MD, REJECTED_MD)


class RenamesRefused(DossierError):
    """Some renames could not be applied; `applied` were, `refused` maps
    each old key to why not."""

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
    """`(the last key in old's chain, whether every step kept the same
    PDF)`, or None when `old` has no rename or its chain is a cycle."""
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
    return sorted(old for old in renames if any(citekey_pattern(old).search(t) for t in texts))


class RenamedEntry(TypedDict):
    new: str
    same_pdf: bool
    sections: list[str]


def renamed_in(
    texts, renames, citekeys: set[str], sections: dict[str, list[str]]
) -> dict[str, RenamedEntry]:
    """`dossier status`'s `renamed`: each cited old key whose chain ends
    at a key in `citekeys`, with its sections."""
    found = {}
    for old in cited(texts, renames):
        resolved = final(renames, old)
        if resolved and resolved[0] in citekeys:
            new, same = resolved
            found[old] = RenamedEntry(new=new, same_pdf=same, sections=sections.get(old, []))
    return found


def _texts(draft: Path) -> dict[Path, str]:
    if not draft.is_file():
        raise DossierError(f"no draft at {draft}")
    # Checked before the ledger is read or anything is written:
    # revisions.md is the only record of a swap.
    if not dossier_dir(draft).is_dir():
        raise DossierError(f"no dossier for {draft}; run `dossier init` first; nothing was changed")
    paths = [draft, *(dossier_dir(draft) / name for name in SWAPPED_FILES)]
    texts = {}
    for path in (p for p in paths if p.is_file()):
        try:
            texts[path] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise DossierError(f"{path} is not UTF-8 text; nothing was changed") from exc
    return texts


def _write_all(texts: dict[Path, str]) -> None:
    """Write every file or none: each goes to a temp sibling first, and
    only then are all moved into place, so a midway failure changes
    nothing."""
    temps: dict[Path, Path] = {}
    try:
        for path, text in texts.items():
            temps[path] = temp_sibling(path)
            temps[path].write_text(text, encoding="utf-8")
    except OSError as exc:
        for temp in temps.values():
            temp.unlink(missing_ok=True)
        raise DossierError(f"could not write {path}: {exc}; nothing was changed") from exc
    for path, temp in temps.items():
        os.replace(temp, path)


def _plan(texts: dict[Path, str]) -> tuple[list[tuple[str, str, bool]], dict[str, str]]:
    try:
        with ledger.reading() as con:
            renames = ledger_tables.renames(con)
            citable = citable_citekeys(con) - ledger_tables.stale(con)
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


def _kept(draft_text: str, evidence_text: str, key: str) -> bool:
    pattern = citekey_pattern(key)
    headings = (line for line in evidence_text.splitlines() if line.startswith("## "))
    return bool(pattern.search(draft_text)) or any(pattern.search(line) for line in headings)


def _without(line: str, kept) -> tuple[str | None, list[str]]:
    """`line` with every kept key gone from its citekey cell, and those
    keys. None drops the row; a line that is not a row comes back as is."""
    cells = _ROW_SPLIT.split(line.strip().strip("|"))
    if not line.lstrip().startswith("|") or len(cells) != 3:
        return line, []
    keys = _citekeys(cells[0])
    gone = [key for key in keys if kept(key)]
    rest = [key for key in keys if key not in gone]
    if not gone:
        return line, []
    if not rest:
        return None, gone
    ending = line[len(line.rstrip("\r\n")) :]
    cells[0] = " " + ", ".join(f"`{key}`" for key in rest) + " "
    return "|" + "|".join(cells) + "|" + ending, gone


def _drop_kept(texts: dict[Path, str], draft: Path) -> list[str]:
    """Remove from `rejected.md` every key the draft cites or `evidence.md`
    keeps; returns them in file order."""
    rejected = dossier_dir(draft) / REJECTED_MD
    if rejected not in texts:
        return []
    evidence = texts.get(dossier_dir(draft) / EVIDENCE_MD, "")
    kept_lines, dropped = [], []
    for line in texts[rejected].splitlines(keepends=True):
        kept_line, gone = _without(line, lambda key: _kept(texts[draft], evidence, key))
        dropped.extend(key for key in gone if key not in dropped)
        if kept_line is not None:
            kept_lines.append(kept_line)
    texts[rejected] = "".join(kept_lines)
    return dropped


def _log(
    draft: Path, applied: list[AppliedRename], sections: list[str], dropped: list[str]
) -> None:
    pairs = ", ".join(f"{a.old} -> {a.new}" for a in applied)
    recheck = [a.new for a in applied if not a.same_pdf]
    lines = [f"## {date.today().isoformat()} -- apply-renames: {pairs or 'rejected.md'}", ""]
    if applied:
        lines.append(
            "Swapped citekeys sync recorded as renamed (`dossier apply-renames`). "
            + (f"Quotes to re-check: {', '.join(recheck)}." if recheck else "Same PDFs.")
        )
    if dropped:
        lines.append(
            "Removed from rejected.md, as the draft cites or keeps them: " + ", ".join(dropped)
        )
    if sections:
        lines.append(f"Sections: {', '.join(sections)}")
    with (dossier_dir(draft) / REVISIONS_MD).open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n\n")


class Applied(NamedTuple):
    renamed: list[AppliedRename]
    dropped: list[str]


def apply_renames(draft: Path) -> Applied:
    """Swap every recorded rename `draft` and its dossier cite, then drop
    kept keys from `rejected.md`. Raises `RenamesRefused`, after applying
    the rest, when any rename was refused."""
    draft = Path(draft)
    texts = _texts(draft)
    plan, refused = _plan(texts)
    by_key = section_citekeys(dossier_dir(draft), {old for old, _new, _same in plan})
    originals = dict(texts)
    applied = []
    for old, new, same in plan:
        files = []
        for path, text in texts.items():
            texts[path], count = citekey_pattern(old).subn(lambda _m, new=new: new, text)
            if count:
                files.append(str(path))
        applied.append(AppliedRename(old, new, same, tuple(files)))
    dropped = _drop_kept(texts, draft)
    changed = {path: text for path, text in texts.items() if text != originals[path]}
    if changed:
        _write_all(changed)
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
        applied=entries, refused=refused, dropped=applied.dropped, draft=draft
    )


def dossier_apply_renames_verdict(payload: DossierApplyRenamesPayload) -> int:
    return 1 if payload["refused"] else 0
