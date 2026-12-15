"""Removing a renamed duplicate's row from `rejected.md` once the draft
keeps the key it was renamed to (#1449), for `_renames.apply_renames`."""

import re
from collections.abc import Callable
from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import EVIDENCE_MD, _ROW_SPLIT, dossier_dir
from chitragupta.core.draft.dossier._citekeys import _KEY_HEADING
from chitragupta.core.draft.dossier._sections import _citekeys


def kept(texts: dict[Path, str], draft: Path, key: str) -> bool:
    """Whether the draft cites `key` or `evidence.md` gives it a heading."""
    if key in {cited for _, cited in citation_gate.extract_citekeys_for(draft, texts[draft])}:
        return True
    evidence = texts.get(dossier_dir(draft) / EVIDENCE_MD, "")
    headings = (_KEY_HEADING.match(line[3:].strip()) for line in evidence.splitlines())
    return any(match and key in match.groups() for match in headings if match)


def _without(line: str, old: str, left: Callable[[str], list[str]], at_form: bool) -> str | None:
    """`line` with the `old` token and one separator gone from its citekey
    cell, the rest kept as written; None drops a row in which `left` finds
    nothing left. With `at_form`, an `@old` token goes too, but only where
    `rejected_rows` reads the row as naming `old`."""
    cells = _ROW_SPLIT.split(line.strip().strip("|"))
    if not line.lstrip().startswith("|") or len(cells) != 3:
        return line
    key = re.escape(f"`{old}`")
    if at_form and old in _citekeys(cells[0]):
        # Where the strict citekey grammar would end the key, so `@old` is
        # gone exactly when `rejected_rows` reads the row as naming `old`.
        key = rf"(?:{key}|@{re.escape(old)}(?![A-Za-z0-9]|[_:-]+[A-Za-z0-9]))"
    for pattern in (rf"{key}\s*,\s*", rf"\s*,\s*{key}", key):
        cell, found = re.subn(pattern, "", cells[0], count=1)
        if found:
            break
    else:
        return line
    if not left(cell):
        return None
    at = line.index(cells[0])
    return line[:at] + cell + line[at + len(cells[0]) :]


def drop_rejected(
    text: str, old: str, left: Callable[[str], list[str]] = _citekeys, *, at_form: bool = False
) -> str:
    lines = (_without(line, old, left, at_form) for line in text.splitlines(keepends=True))
    return "".join(line for line in lines if line is not None)
