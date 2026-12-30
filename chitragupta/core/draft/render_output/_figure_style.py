"""Whether each figure a draft names carries the current house block. Never writes: a render-time
rewrite would make the rendered source differ from the reviewed one. An unreadable figure is
skipped: an advisory must never stop a render.
"""

from pathlib import Path, PurePosixPath

from chitragupta.core.figure import finding, load_house
from chitragupta.core.draft.render_output._figures import figure_refs_in, resolve_sibling


def _figure_sources(text: str) -> list[str]:
    refs = dict.fromkeys(figure_refs_in(text))
    return [ref for ref in refs if PurePosixPath(ref).parent.name == "figures"]


def warnings(text: str, input_path: Path) -> list[str]:
    refs = _figure_sources(text)
    if not refs:
        return []
    try:
        house = load_house()
    except (OSError, ValueError) as exc:
        return [f"house figure-style block unreadable ({exc}); figures not checked"]
    found = []
    for ref in refs:
        resolved = resolve_sibling(input_path.parent, ref)
        if resolved is None:
            continue
        try:
            source = resolved.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        message = finding(source, house)
        if message:
            found.append(f"{ref}: {message}")
    return found
