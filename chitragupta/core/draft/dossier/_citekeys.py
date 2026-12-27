"""Which citekeys a dossier's evidence, sections and rejections mention."""

import re
from pathlib import Path

from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    REJECTED_MD,
    SECTIONS_MD,
    _ROW_SPLIT,
)
from chitragupta.core.draft.dossier._sections import _LOOSE_KEY, _citekeys


def _citekeys_in(
    dossier: Path, names: tuple[str, ...], known: "set[str] | None" = None
) -> set[str]:
    found: set[str] = set()
    for name in names:
        path = dossier / name
        if path.is_file():
            found |= set(_citekeys(path.read_text(encoding="utf-8"), known))
    return found


# The files meaning "this draft *stands on* that paper", not "looked at it": a key leaving the
# ledger is a finding only for the former.
CITED_FILES = (EVIDENCE_MD, SECTIONS_MD)


MENTIONED_FILES = (EVIDENCE_MD, REJECTED_MD, SECTIONS_MD)


def cited_citekeys(dossier: Path, known: "set[str] | None" = None) -> set[str]:
    """Kept or rejected. Callers difference this against a ledger, so they should pass that ledger
    as `known`.
    """
    return _citekeys_in(dossier, MENTIONED_FILES, known)


_BARE = re.compile(_LOOSE_KEY)

# Ends the reason cell of a row `review coverage --reject` wrote, so `--unreject` removes that row
# and no other. Never shown as reason text.
COVERAGE_MARK = "<!-- coverage-card -->"
# Group 1 is the date it was written.
MARK = re.compile(r"\s*<!-- coverage-card(?: (\d{4}-\d{2}-\d{2}))? -->\s*$")


def _unescaped(cell: str) -> str:
    return cell.replace("\\|", "|")


def rejected_cell_citekeys(cell: str, known: "set[str] | None") -> list[str]:
    """In order. A bare token counts only if the ledger holds it, so no key is ever read that the
    ledger did not supply. A key named only inside an annotation (`key_a (dup of key_b)`) counts as
    rejected too.
    """
    found = _citekeys(cell, known)
    if known is not None:
        found += [token for token in _BARE.findall(cell) if token in known]
    return list(dict.fromkeys(found))


def rejected_row_lines(
    dossier: Path, known: "set[str] | None" = None
) -> list[tuple[int, str, str, str]]:
    """`(line, citekey, query, reason)`, in file order; `line` is 1-based. A row naming no citekey
    is skipped; one naming several yields one tuple per key. Pass the ledger's keys as `known` so
    bare keys are read too. The reason never carries `COVERAGE_MARK`.
    """
    path = dossier / REJECTED_MD
    if not path.is_file():
        return []
    found: list[tuple[int, str, str, str]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in _ROW_SPLIT.split(stripped.strip("|"))]
        if len(cells) != 3:
            continue
        found.extend(
            (number, citekey, _unescaped(cells[1]), _unescaped(MARK.sub("", cells[2])))
            for citekey in rejected_cell_citekeys(cells[0], known)
        )
    return found


def rejected_rows(dossier: Path, known: "set[str] | None" = None) -> list[tuple[str, str, str]]:
    return [
        (citekey, query, reason) for _, citekey, query, reason in rejected_row_lines(dossier, known)
    ]


def rejected_reasons(dossier: Path, known: "set[str] | None" = None) -> dict[str, str]:
    return {citekey: reason for citekey, _, reason in rejected_rows(dossier, known)}


def section_citekeys(dossier: Path, known: "set[str] | None" = None) -> dict[str, list[str]]:
    """Absent or mangled rows map nothing."""
    found: dict[str, list[str]] = {}
    for title, citekeys in citekeys_by_section(dossier, known).items():
        for citekey in citekeys:
            found.setdefault(citekey, []).append(title)
    return found


def section_rows(dossier: Path, known: "set[str] | None" = None) -> "list[tuple[str, list[str]]]":
    """In row order. The file's one parser. An empty citekey cell gives `[]`: "planned but empty"
    is not "no section".
    """
    path = dossier / SECTIONS_MD
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or set(stripped) <= set("|-: \t"):
            continue
        # Unescape a literal pipe so the name matches the heading as `sections()` reads it.
        cells = [cell.strip().replace(r"\|", "|") for cell in _ROW_SPLIT.split(stripped.strip("|"))]
        if len(cells) != 2 or [cell.lower() for cell in cells] == ["section", "citekeys"]:
            continue
        found.append((cells[0], _citekeys(cells[1], known)))
    return found


def citekeys_by_section(dossier: Path, known: "set[str] | None" = None) -> dict[str, list[str]]:
    """The last row of a repeated section wins."""
    return dict(section_rows(dossier, known))


# A heading that *opens* with a delimited token declares "this is a paper", so a shape
# `_sections._KEY` refuses may be trusted. The anchor keeps prose from promoting a word to a
# citekey.
_KEY_HEADING = re.compile(rf"^(?:`({_LOOSE_KEY})`|@({_LOOSE_KEY}))(?:\s|$)")


def declared_citekeys(dossier: Path) -> set[str]:
    """Used with the ledger as `known`: a key that *left* the ledger is not in it, so a
    separator-free key would otherwise stay invisible to `drift().missing`.
    """
    path = dossier / EVIDENCE_MD
    if not path.is_file():
        return set()
    found = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("## "):
            continue
        match = _KEY_HEADING.match(line[3:].strip())
        if match:
            found.add(match.group(1) or match.group(2))
    return found


def evidence_blocks(dossier: Path) -> dict[str, str]:
    """Verbatim, heading included. Keyed on the first citekey token in the heading, falling back to
    the heading text. The **first** block per key wins, and `duplicate_evidence_keys` counts the
    rest: keeping the last would silently displace evidence a run had already been given.
    """
    return _parse_evidence(dossier)[0]


def duplicate_evidence_keys(dossier: Path) -> dict[str, int]:
    """Only the keys carrying more than one block."""
    return _parse_evidence(dossier)[1]


def evidence_block_spans(dossier: Path) -> dict[str, tuple[int, int]]:
    """`[start, end)`, what `dossier prune` deletes by: matching reconstructed text fails on CRLF or
    trailing whitespace and silently does nothing. First block per key, so `prune` refuses a
    duplicated heading rather than removing one of two.
    """
    return _parse_evidence(dossier)[2]


def _parse_evidence(
    dossier: Path,
) -> tuple[dict[str, str], dict[str, int], dict[str, tuple[int, int]]]:
    """The first block per key, the counts for any repeated key, and each key's line span."""
    path = dossier / EVIDENCE_MD
    if not path.is_file():
        return {}, {}, {}
    found: dict[str, str] = {}
    counts, spans = {}, {}
    key: str | None = None
    body: list[str] = []
    start = 0

    def close(end: int) -> None:
        if key is None:
            return
        counts[key] = counts.get(key, 0) + 1
        found.setdefault(key, "\n".join(body).rstrip() + "\n")
        spans.setdefault(key, (start, end))

    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if line.startswith("## "):
            close(index)
            heading = line[3:].strip()
            tokens = _citekeys(heading)
            key = tokens[0] if tokens else heading.strip("` ")
            body = [line]
            start = index
            continue
        if key is not None:
            body.append(line)
    close(len(lines))
    return found, {name: count for name, count in counts.items() if count > 1}, spans
