"""The dossier edits a carry makes: evidence blocks copied byte for byte,
a reopened paper's key taken out of the target's `rejected.md`, the
source's orphaned blocks pruned on a move, the derived `sections.md`, and
one `revisions.md` entry per draft written."""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.draft.carry import CarryRefused, refs
from chitragupta.core.draft.carry.selection import lf, newline, relined
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    REJECTED_MD,
    REVISIONS_MD,
    SECTIONS_MD,
    _ROW_SPLIT,
    dossier_dir,
    known_citekeys,
)
from chitragupta.core.draft.dossier._citekeys import (
    duplicate_evidence_keys,
    evidence_block_spans,
    evidence_blocks,
    rejected_cell_citekeys,
)
from chitragupta.core.draft.dossier._rejected_rows import drop_rejected
from chitragupta.core.draft.dossier._sections import sections_markdown

_CLAIM = re.compile(r"^claim:[ \t]*(.*?)[ \t]*$", re.MULTILINE)
_TOKEN = re.compile(r"`([^`]+)`")

Evidence = Literal["copied", "target's", "none"]


class CarriedKey(TypedDict):
    citekey: str
    evidence: Evidence
    reopened: bool


class Reopened(TypedDict):
    """A paper the target had rejected, reopened by the carry."""

    citekey: str
    rows: list[str]
    reasons: list[str]
    still_rejected: list[str]


@dataclass
class Edits:
    files: dict[Path, str] = field(default_factory=dict)
    keys: list[CarriedKey] = field(default_factory=list)
    reopened: list[Reopened] = field(default_factory=list)
    pruned: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def unlinked(path: Path) -> Path:
    if path.is_symlink():
        raise CarryRefused(
            f"{path} is a symlink, which a snapshot cannot hold; nothing was written."
        )
    return path


def read(path: Path) -> str:
    return path.read_bytes().decode("utf-8") if path.is_file() else ""


def _raw_lines(path: Path) -> list[str]:
    # The split `_parse_evidence` counts its spans in, kept with line endings.
    return read(path).splitlines(keepends=True)


def appended(text: str, block: str) -> str:
    """`text` with `block` after one blank line, every byte of `text` and
    of `block` kept; a line ending added takes `text`'s own."""
    ending = newline(text, newline(block))
    body = block if block.endswith("\n") else block + ending
    if not text.strip():
        return text + body
    if not text.endswith("\n"):
        text += ending
    if not text.endswith(("\n\n", "\n\r\n")):
        text += ending
    return text + body


def _source_blocks(dossier: Path) -> dict[str, str]:
    lines = _raw_lines(dossier / EVIDENCE_MD)
    blocks = {}
    for key, (start, end) in evidence_block_spans(dossier).items():
        kept = lines[start:end]
        while not kept[-1].strip():
            kept.pop()
        blocks[key] = "".join(kept)
    return blocks


def _claim(block: str) -> str | None:
    match = _CLAIM.search(lf(block))
    return match.group(1) if match else None


def _tokens(row: str, known: "set[str] | None" = None) -> list[str]:
    # Every backticked token of the citekey cell, separator-free keys too,
    # and every key `rejected_rows` reads there, `@key` and bare keys too:
    # either reader alone would drop a row still naming a paper the other sees.
    cell = _ROW_SPLIT.split(row.strip().strip("|"))[0]
    ticked = _TOKEN.findall(cell)
    return ticked + [key for key in rejected_cell_citekeys(cell, known) if key not in ticked]


def _dropped(text: str, key: str, known: "set[str] | None" = None) -> str:
    return drop_rejected(
        text, key, lambda cell: _tokens(f"|{cell}|", known), at_form=True, known=known
    )


def _rows_naming(rejected: str, key: str, known: "set[str] | None" = None) -> list[str]:
    rows = [
        line for line in rejected.splitlines(keepends=True) if _dropped(line, key, known) != line
    ]
    for row in rows:
        if _tokens(_dropped(row, key, known), known) != [
            token for token in _tokens(row, known) if token != key
        ]:
            raise CarryRefused(
                f"Taking {key} out of the target's rejected.md would not keep the rest of "
                f"its row as written: {row.strip()}. Edit that row by hand first."
            )
    return rows


def _reopened(key: str, rows: list[str], known: "set[str] | None" = None) -> Reopened:
    cells = [_ROW_SPLIT.split(row.strip().strip("|")) for row in rows]
    others = {other for row in rows for other in _tokens(row, known) if other != key}
    return Reopened(
        citekey=key,
        rows=[row.rstrip("\r\n") for row in rows],
        reasons=[found[2].strip() for found in cells if len(found) == 3],
        still_rejected=sorted(others),
    )


@dataclass
class _Sides:
    source: dict[str, str]
    target: dict[str, str]
    name: str


def _key(key: str, sides: _Sides, edits: Edits, evidence: str) -> tuple[Evidence, str]:
    if key in sides.target:
        theirs, ours = _claim(sides.target[key]), _claim(sides.source.get(key, ""))
        if ours is not None and theirs != ours:
            edits.warnings.append(
                f"The target keeps its own evidence for {key}; its claim differs."
            )
        return "target's", evidence
    if key in sides.source:
        return "copied", appended(evidence, sides.source[key])
    edits.warnings.append(f"{sides.name} keeps no evidence block for {key}, so none is copied.")
    return "none", evidence


def target_edits(keys: list[str], source: Path, target: Path) -> Edits:
    """Evidence for each carried key the target lacks, and each reopened
    paper's key out of the target's `rejected.md`."""
    folder = dossier_dir(target)
    sides = _Sides(_source_blocks(dossier_dir(source)), evidence_blocks(folder), source.name)
    evidence, rejected = read(folder / EVIDENCE_MD), read(folder / REJECTED_MD)
    edits = Edits()
    known = known_citekeys()
    for key in keys:
        rows = _rows_naming(rejected, key, known)
        if rows and key not in sides.target and key not in sides.source:
            raise CarryRefused(
                f"The target rejected {key}, and {source.name} keeps no evidence block for it, "
                "so there is nothing to reopen it with. Record its evidence in the source first."
            )
        if rows:
            rejected = _dropped(rejected, key, known)
            edits.reopened.append(_reopened(key, rows, known))
        status, evidence = _key(key, sides, edits, evidence)
        edits.keys.append(CarriedKey(citekey=key, evidence=status, reopened=bool(rows)))
    if evidence != read(folder / EVIDENCE_MD):
        edits.files[folder / EVIDENCE_MD] = evidence
    if edits.reopened:
        edits.files[folder / REJECTED_MD] = rejected
    return edits


def source_edits(keys: list[str], source: Path, new_text: str) -> Edits:
    """On a move: the blocks of carried keys the source no longer cites."""
    folder = dossier_dir(source)
    still = set(refs.citekeys(source, new_text))
    gone = [key for key in keys if key not in still]
    spans, twice = evidence_block_spans(folder), duplicate_evidence_keys(folder)
    edits = Edits(pruned=[key for key in gone if key in spans and key not in twice])
    edits.warnings += [
        f"{source.name}'s evidence.md has {twice[key]} blocks for {key}; none was pruned."
        for key in gone
        if key in twice
    ]
    if edits.pruned:
        doomed = [spans[key] for key in edits.pruned]
        lines = _raw_lines(folder / EVIDENCE_MD)
        kept = (line for i, line in enumerate(lines) if not any(a <= i < b for a, b in doomed))
        edits.files[folder / EVIDENCE_MD] = "".join(kept)
    return edits


def sections_file(draft: Path, old_text: str, new_text: str, warnings: list[str]) -> tuple:
    """`sections.md` derived from the new text; a hand-edited one is overwritten, and said so."""
    path = dossier_dir(draft) / SECTIONS_MD
    held = read(path)
    if path.is_file() and lf(held) != sections_markdown(lf(old_text)):
        warnings.append(f"{draft.name}'s sections.md had been edited by hand; it is regenerated.")
    return path, relined(sections_markdown(lf(new_text)), newline(held, newline(new_text)))


def entry(title: str, lines: list[str], ending: str = "\n") -> str:
    """One `revisions.md` entry, in the shape `dossier apply-renames` writes."""
    return ending.join([f"## {date.today().isoformat()} -- {title}", "", *lines]) + ending * 2


def logged(draft: Path, title: str, lines: list[str]) -> tuple[Path, str]:
    """`draft`'s `revisions.md` and its entry, in the log's line ending, or
    the draft's for a log with none."""
    path = unlinked(dossier_dir(draft) / REVISIONS_MD)
    return path, entry(title, lines, newline(read(path), newline(read(draft))))
