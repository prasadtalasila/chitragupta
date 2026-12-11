"""Citekeys the corpus layer recorded as renamed, found in a draft and
swapped for their replacement (plans/1211-cg-collections-and-renames.md).

`chitragupta/core/corpus/sync_renames.py` records `old -> new` and edits nothing;
this swaps them in the draft, `evidence.md`, `sections.md` and
`rejected.md` (so a declined paper stays declined). A rejected key
whose new key the draft cites or `evidence.md` keeps leaves its row
instead (#1449): it rejected a duplicate that no longer exists, and
swapping it would list a cited paper as turned down.

**Nothing is invented.** The new key is the ledger's, followed to the
end of its chain, and must be citable now. A cycle or uncitable target
refuses that key alone. A rename whose PDFs differ is named for
`review quotation` to re-check.
"""

from __future__ import annotations

import os
import re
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
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier._citekeys import _KEY_HEADING, section_citekeys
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


def _kept(texts: dict[Path, str], draft: Path, key: str) -> bool:
    """Whether the draft cites `key` or `evidence.md` gives it a heading."""
    if key in {cited for _, cited in citation_gate.extract_citekeys_for(draft, texts[draft])}:
        return True
    evidence = texts.get(dossier_dir(draft) / EVIDENCE_MD, "")
    headings = (_KEY_HEADING.match(line[3:].strip()) for line in evidence.splitlines())
    return any(match and key in match.groups() for match in headings if match)


def _without(line: str, old: str) -> str | None:
    """`line` with the `old` token and one separator gone from its citekey
    cell, the rest kept as written; None drops a row that named only `old`."""
    cells = _ROW_SPLIT.split(line.strip().strip("|"))
    if not line.lstrip().startswith("|") or len(cells) != 3:
        return line
    key = re.escape(f"`{old}`")
    for pattern in (rf"{key}\s*,\s*", rf"\s*,\s*{key}", key):
        cell, found = re.subn(pattern, "", cells[0], count=1)
        if found:
            break
    else:
        return line
    if not _citekeys(cell):
        return None
    at = line.index(cells[0])
    return line[:at] + cell + line[at + len(cells[0]) :]


def _drop_rejected(text: str, old: str) -> str:
    lines = (_without(line, old) for line in text.splitlines(keepends=True))
    return "".join(line for line in lines if line is not None)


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


def apply_renames(draft: Path) -> Applied:
    """Swap every recorded rename `draft` and its dossier cite. Raises
    `RenamesRefused`, after applying the rest, when any was refused."""
    draft = Path(draft)
    texts = _texts(draft)
    plan, refused = _plan(texts)
    if not plan:
        if refused:
            raise RenamesRefused(Applied([], []), refused)
        return Applied([], [])
    by_key = section_citekeys(dossier_dir(draft), {old for old, _new, _same in plan})
    rejected = dossier_dir(draft) / REJECTED_MD
    applied, changed, dropped = [], set(), []
    for old, new, same in plan:
        files = []
        for path in sorted(texts, key=lambda path: path == rejected):
            before = texts[path]
            if path == rejected and _kept(texts, draft, new):
                texts[path] = _drop_rejected(before, old)
                if texts[path] != before:
                    dropped.append(old)
            texts[path] = citekey_pattern(old).sub(lambda _m, new=new: new, texts[path])
            if texts[path] != before:
                files.append(str(path))
                changed.add(path)
        applied.append(AppliedRename(old, new, same, tuple(files)))
    _write_all({path: texts[path] for path in changed})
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
