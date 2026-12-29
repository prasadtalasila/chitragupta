"""`outline.md` entries a carry copies: only if the source has one and the target has an
`outline.md` (one is never created), and taken out of the source on a move once copied.
"""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.carry.dossier_edits import appended, read
from chitragupta.core.draft.carry.selection import lines_of, newline, relined
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import OUTLINE_MD, dossier_dir
from chitragupta.core.draft.dossier._outline import _HEADING, _Parser
from chitragupta.core.draft.dossier._sections import sections


@dataclass
class OutlineEdit:
    files: dict[Path, str] = field(default_factory=dict)
    entries: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _entries(text: str) -> dict[str, tuple[int, int]]:
    """Trailing blank lines are left out."""
    lines, parser, starts = lines_of(text), _Parser(), []
    for index, line in enumerate(lines):
        found = None if parser.consume_comment(line.rstrip()) else _HEADING.match(line.rstrip())
        if found:
            starts.append((found.group(2).strip(), index))
    found_entries = {}
    for number, (title, start) in enumerate(starts):
        end = starts[number + 1][1] if number + 1 < len(starts) else len(lines)
        while end > start + 1 and not lines[end - 1].strip():
            end -= 1
        found_entries.setdefault(title, (start, end))
    return found_entries


def _titles(text: str, draft: Path) -> list[str]:
    outline = sections(text, latex=is_latex(draft))
    return list(dict.fromkeys(section.title for section in outline))


def target_edit(text: str, source: Path, target: Path) -> OutlineEdit:
    edit = OutlineEdit()
    theirs_path = dossier_dir(target) / OUTLINE_MD
    ours = read(dossier_dir(source) / OUTLINE_MD)
    held = _entries(ours)
    wanted = [title for title in _titles(text, source) if title in held]
    if not wanted:
        return edit
    if not theirs_path.is_file():
        edit.warnings.append("The target has no outline.md, so no outline entry is carried.")
        return edit
    theirs = read(theirs_path)
    new, lines = theirs, lines_of(ours)
    for title in wanted:
        if title in _entries(theirs):
            edit.warnings.append(f"The target's outline.md has its own entry for {title!r}; kept.")
            continue
        start, end = held[title]
        new = appended(new, relined("".join(lines[start:end]), newline(theirs, newline(ours))))
        edit.entries.append(title)
    if edit.entries:
        edit.files[theirs_path] = new
    return edit


def source_edit(text: str, source: Path, new_source: str, carried: list[str]) -> OutlineEdit:
    """Only an entry the target took leaves the source, so a move never loses one."""
    path = dossier_dir(source) / OUTLINE_MD
    ours = read(path)
    held, staying = _entries(ours), set(_titles(new_source, source))
    gone = [
        title
        for title in _titles(text, source)
        if title in held and title in carried and title not in staying
    ]
    edit = OutlineEdit(entries=gone)
    if gone:
        lines = lines_of(ours)
        doomed = set()
        for title in gone:
            start, end = held[title]
            while end < len(lines) and not lines[end].strip():
                end += 1
            doomed.update(range(start, end))
        edit.files[path] = "".join(line for i, line in enumerate(lines) if i not in doomed)
    return edit
