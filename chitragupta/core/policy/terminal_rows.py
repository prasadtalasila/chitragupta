"""The terminal scope's listing: a draft row is listed for whichever draft
its first word names."""

from pathlib import Path

from chitragupta.core.policy import binding, draft_paths, rows
from chitragupta.core.policy.actions import Layout


def kept(layout: Layout, bind: str | None, words: tuple[str, ...]) -> bool:
    paths = bind and draft_paths.of(layout.roots, bind)
    return bool(paths) and binding.words_kept(paths, layout.root, words)


def listed(row: rows.Row, layout: Layout, first: Path | tuple, words: tuple[str, ...]) -> bool:
    if not row.draft or not first:
        return False
    if row.draft_arg == rows.DRAFT:
        return kept(layout, draft_paths.draft_named(layout.roots, first), words)
    if row.draft_arg != rows.FIGURES:
        return False
    figures = next((p for p in (first, *first.parents) if p.name == "figures"), None)
    sibling = figures and figures.parent / "sibling.md"
    return kept(layout, sibling and draft_paths.draft_named(layout.roots, sibling), words)
