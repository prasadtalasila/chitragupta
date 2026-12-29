"""An `outline.md` heading the draft does not have, with the draft's heading it most likely is now.

Queries and picks reach a section by its heading, so one renamed in either file cuts them off. The
pair is a suggestion: a person approves every rename.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier_files import OUTLINE_MD, dossier_dir
from chitragupta.core.draft.dossier._citekeys import citekeys_by_section
from chitragupta.core.draft.dossier._outline import Outline, parse as parse_outline
from chitragupta.core.draft.dossier._points import parse as parse_points
from chitragupta.core.draft.dossier._points_compare import NOTES, normal
from chitragupta.core.draft.dossier._sections import attribute_citekeys, sections
from chitragupta.core.draft.dossier._skeleton import titled
from chitragupta.core.draft.dossier._stage import authors_version, newest_skeleton
from chitragupta.core.draft.dossier._versions import VersionError

Reason = Literal["shared_points", "shared_citekeys", "position", "no_match"]
_Sets = Mapping[str, set[str]]


class HeadingMismatch(TypedDict):
    """`draft` and `line` are None, and `reason` `no_match`, when no heading of the draft fits."""

    outline: str
    draft: str | None
    line: int | None
    reason: Reason


@dataclass(frozen=True)
class _Side:
    """The headings in order, and what each section's points say and which papers it draws on."""

    order: list[str]
    points: _Sets
    citekeys: _Sets

    def beside(self, heading: str) -> tuple[str | None, str | None]:
        at = self.order.index(heading)
        after = self.order[at + 1] if at + 1 < len(self.order) else None
        return self.order[at - 1] if at else None, after


def _points(source: Path) -> _Sets:
    found: dict[str, set[str]] = defaultdict(set)
    for entry in parse_points(source, source.read_text(encoding="utf-8")).entries:
        if entry.kind not in NOTES:
            found[entry.section].add(normal(entry.text))
    return found


def _snapshots(draft: Path) -> tuple[Path | None, Path]:
    """The skeleton as it was written, and the file that holds the author's points."""
    try:
        skeleton, edited = newest_skeleton(draft), authors_version(draft)
    except VersionError:
        # `status` must work on a dossier whose snapshots cannot be read.
        return None, draft
    return skeleton.source if skeleton else None, edited.source if edited else draft


def _outline_side(draft: Path, outline: Outline, baseline: Path | None) -> _Side:
    recorded = citekeys_by_section(dossier_dir(draft))
    return _Side(
        order=list(outline.sections),
        points=_points(baseline) if baseline else {},
        citekeys={
            heading: {pick.citekey for pick in section.picks} | set(recorded.get(heading, []))
            for heading, section in outline.sections.items()
        },
    )


def _draft_side(draft: Path, text: str, author: Path) -> _Side:
    cited: dict[str, set[str]] = defaultdict(set)
    latex = citation_gate.is_latex(draft)
    for section, keys in attribute_citekeys(text, latex=latex)[0]:
        cited[section.title].update(keys)
    order = list(dict.fromkeys(section.title for section in titled(text, latex=latex)[1]))
    return _Side(order=order, points=_points(author), citekeys=cited)


def _position(outline: _Side, draft: _Side, old: str, new: str) -> int:
    was, now = outline.beside(old), draft.beside(new)
    if was == now:
        return 2
    return sum(a is not None and a == b for a, b in zip(was, now))


def _scores(outline: _Side, draft: _Side, old: str, new: str) -> dict[Reason, int]:
    """In the order they decide."""
    return {
        "shared_points": len(outline.points.get(old, set()) & draft.points.get(new, set())),
        "shared_citekeys": len(outline.citekeys[old] & draft.citekeys.get(new, set())),
        "position": _position(outline, draft, old, new),
    }


def _paired(
    outline: _Side, draft: _Side, missing: list[str], before: set[str]
) -> dict[str, tuple[str, Reason]]:
    """Each heading once, the likeliest pairs first. Two headings the skeleton held side by side
    are two sections, so one is never the other's new name.
    """
    added = [heading for heading in draft.order if heading not in outline.order]
    pairs = [(old, new) for old in missing for new in added if not {old, new} <= before]
    scored = [(pair, _scores(outline, draft, *pair)) for pair in pairs]
    found: dict[str, tuple[str, Reason]] = {}
    for (old, new), scores in sorted(scored, key=lambda one: [-n for n in one[1].values()]):
        reason = next((name for name, score in scores.items() if score), None)
        if reason and old not in found and new not in {taken for taken, _ in found.values()}:
            found[old] = new, reason
    return found


def heading_mismatches(draft: Path) -> list[HeadingMismatch]:
    """Empty for a draft with no section yet."""
    path = dossier_dir(draft) / OUTLINE_MD
    if not path.is_file():
        return []
    text, latex = draft.read_text(encoding="utf-8"), citation_gate.is_latex(draft)
    outline = parse_outline(path.read_text(encoding="utf-8"))
    held = {section.title: section.start for section in reversed(sections(text, latex=latex))}
    missing = [heading for heading in outline.sections if heading not in held]
    if not missing or not titled(text, latex=latex)[1]:
        return []
    baseline, author = _snapshots(draft)
    was = baseline.read_text(encoding="utf-8") if baseline else ""
    before = sections(was, latex=latex)
    pairs = _paired(
        _outline_side(draft, outline, baseline),
        _draft_side(draft, text, author),
        missing,
        {section.title for section in before},
    )
    return [
        HeadingMismatch(
            outline=old, draft=pairs[old][0], line=held[pairs[old][0]], reason=pairs[old][1]
        )
        if old in pairs
        else HeadingMismatch(outline=old, draft=None, line=None, reason="no_match")
        for old in missing
    ]
