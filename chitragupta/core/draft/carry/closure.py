"""The figures, tables and equations the selected blocks cite from outside
the selection, brought along after their first citer, and on a move the
selected blocks that text staying in the source still cites."""

from collections.abc import Callable
from dataclasses import dataclass, field

from chitragupta.core.draft.carry import Answers, CarryRefused, Choice, chose, markers
from chitragupta.core.draft.carry.markers import Ref
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.draft.carry.selection import (
    Selected,
    Span,
    _newline,
    blocks,
    inserted,
    lines_of,
    removed,
)

MAX_BROUGHT = 20


@dataclass
class Carried:
    text: str
    choices: list[Choice] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)
    brought: list[Ref] = field(default_factory=list)
    # Every stretch of the source in `text`, in the order `text` has them.
    pieces: list[Span] = field(default_factory=list)


@dataclass
class _Walk:
    lines: list[str]
    outside: list[Span]
    answers: Answers
    found: Carried
    visited: set[Ref]
    theirs: set[Ref]
    taken: list[Span] = field(default_factory=list)
    cut: list[Ref] = field(default_factory=list)
    asked: set[str] = field(default_factory=set)


def _text(lines: list[str], span: Span) -> str:
    return "".join(lines[span.start - 1 : span.end])


def inside(lines: list[str], span: Span) -> list[Span]:
    """The blocks of `span`, clipped to it."""
    return [
        Span(max(found.start, span.start), min(found.end, span.end))
        for found in blocks(lines)
        if found.start <= span.end and found.end >= span.start
    ]


def _owner(walk: _Walk, ref: Ref) -> Span | None:
    return next((s for s in walk.outside if ref in markers.declared(_text(walk.lines, s))), None)


def _cited(walk: _Walk, ref: Ref, owner: Span) -> list[str]:
    answer = walk.answers.on_ref_for(markers.named(ref))
    walk.asked.add(markers.named(ref))
    walk.found.choices.append(
        chose("on_ref", "cited outside the selection", markers.named(ref), answer)
    )
    if answer == "cut":
        walk.cut.append(ref)
        walk.found.checklist.append(f"References to {markers.named(ref)} were cut from the text.")
        return []
    if answer == "leave":
        name = markers.named(ref)
        if ref in walk.theirs:
            said = (
                f"{name} stays behind, and the target declares its own {name}: "
                "the reference will print the target's block."
            )
            walk.found.warnings.append(said)
            walk.found.checklist.append(said)
        else:
            walk.found.checklist.append(
                f"{name} stays behind; its reference prints unresolved in the target."
            )
        return []
    walk.taken.append(owner)
    if len(walk.taken) > MAX_BROUGHT:
        raise CarryRefused(
            f"The selection cites more than {MAX_BROUGHT} figures, tables and equations outside "
            "it; select them too, or choose --on-ref leave or cut."
        )
    walk.found.brought.append(ref)
    walk.visited.update(markers.declared(_text(walk.lines, owner)))
    own = walk.lines[owner.start - 1 : owner.end]
    newline = _newline(walk.lines)
    own[-1] = own[-1] if own[-1].endswith(("\n", "\r")) else own[-1] + newline
    more = _brought(walk, _text(walk.lines, owner))
    return own + ([newline, *more] if more else [])


def _brought(walk: _Walk, text: str) -> list[str]:
    placed: list[str] = []
    for ref in markers.cited(text):
        if ref in walk.visited:
            continue
        walk.visited.add(ref)
        owner = _owner(walk, ref)
        if owner is None:
            theirs = (
                "; the target declares its own, so the reference will print the target's block"
                if ref in walk.theirs
                else ""
            )
            walk.found.warnings.append(
                f"The carried text cites {markers.named(ref)}, which the source does not "
                f"declare{theirs}."
            )
            continue
        more = _cited(walk, ref, owner)
        if more:
            placed += ([_newline(walk.lines)] if placed else []) + more
    return placed


def _citable(
    lines: list[str], outside: list[Span], selected: list[Span], seen: set[Ref]
) -> set[str]:
    """Every block the selection cites from outside it, directly or through
    another such block: what a `--ref` may answer, whatever the answers."""
    found: set[str] = set()
    texts = [_text(lines, block) for block in selected]
    while texts:
        for ref in (ref for ref in markers.cited(texts.pop()) if ref not in seen):
            seen.add(ref)
            owner = next((s for s in outside if ref in markers.declared(_text(lines, s))), None)
            if owner is not None:
                found.add(markers.named(ref))
                seen.update(markers.declared(_text(lines, owner)))
                texts.append(_text(lines, owner))
    return found


def _placements(walk: _Walk, selected: list[Span]) -> list[tuple[Span, list[str]]]:
    placements = []
    for block in selected:
        begun = len(walk.taken)
        placements.append((block, _brought(walk, _text(walk.lines, block))))
        walk.found.pieces += [block, *walk.taken[begun:]]
    return placements


def carried(source: str, chosen: Selected, answers: Answers, target: str = "") -> Carried:
    lines = lines_of(source)
    selected = inside(lines, chosen.span)
    outside = [s for s in blocks(lines) if s.end < chosen.span.start or s.start > chosen.span.end]
    citable = _citable(lines, outside, selected, set(markers.declared("".join(chosen.chunk))))
    for block, _ in answers.refs:
        if block not in citable:
            raise UsageRefused(
                f"--ref names {block}, which the selection does not cite from outside it."
            )
    chunk = list(chosen.chunk)
    found = Carried("")
    visited, theirs = set(markers.declared("".join(chunk))), set(markers.declared(target))
    walk = _Walk(lines, outside, answers, found, visited, theirs)
    placements = _placements(walk, selected)
    for block, answer in answers.refs:
        if block not in walk.asked:
            found.warnings.append(
                f"--ref {block}={answer} was not used: the selection reaches it only through "
                "a block left behind."
            )
    for block, placed in reversed(placements):
        if placed:
            chunk = inserted(chunk, block.end - chosen.span.start + 1, placed)
    text = "".join(chunk)
    for ref in walk.cut:
        text = markers.without_refs(text, ref)
    found.text = text
    return found


def _staying(lines: list[str], span: Span, kept: list[Span]) -> str:
    rest = lines[: span.start - 1] + lines[span.end :]
    return "".join(rest) + "".join(_text(lines, block) for block in kept)


def _cut(text: str, refs: list[Ref], choices: list[Choice]) -> str:
    for ref in refs:
        choices.append(chose("on_left_ref", "still cited in the source", markers.named(ref), "cut"))
        text = markers.without_refs(text, ref)
    return text


def _kept(
    lines: list[str], span: Span, answer: str, choices: list[Choice], kept: list[Span]
) -> list[Span]:
    selected = inside(lines, span)
    while True:
        still = set(markers.cited(_staying(lines, span, kept)))
        more = [
            b for b in selected if b not in kept and set(markers.declared(_text(lines, b))) & still
        ]
        if not more:
            return kept
        for block in more:
            for ref in sorted(set(markers.declared(_text(lines, block))) & still):
                if answer == "refuse":
                    raise CarryRefused(
                        f"Text staying in the source cites {markers.named(ref)}, which the move "
                        "would take; choose --on-left-ref keep or cut."
                    )
                choices.append(
                    chose("on_left_ref", "still cited in the source", markers.named(ref), answer)
                )
        kept = sorted(kept + more, key=lambda block: block.start)


def _without(lines: list[str], span: Span, kept: list[Span]) -> str:
    if not kept:
        return "".join(removed(lines, span))
    for block in reversed([b for b in inside(lines, span) if b not in kept]):
        lines = removed(lines, block)
    return "".join(lines)


def source_after_move(
    source: str, span: Span, answer: str, choices: list[Choice], held: Callable[[str], bool]
) -> str:
    """The source without the selection, but for the blocks `held` keeps
    (not carried) and those staying text still cites (`keep`); `cut`
    takes those references out instead."""
    lines = lines_of(source)
    kept = [block for block in inside(lines, span) if held(_text(lines, block))]
    if answer != "cut":
        kept = _kept(lines, span, answer, choices, kept)
    text = _without(lines, span, kept)
    if answer == "cut":
        staying = set(markers.cited(_staying(lines, span, kept)))
        moving = [b for b in inside(lines, span) if b not in kept]
        moved = [r for b in moving for r in markers.declared(_text(lines, b)) if r in staying]
        moved = list(dict.fromkeys(moved))
        text = _cut(text, moved, choices)
    return text
