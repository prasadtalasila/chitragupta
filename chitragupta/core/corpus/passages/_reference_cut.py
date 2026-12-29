"""A paper's own bibliography, kept out of what BM25 reads: indexed, it makes queries match the
bibliographies of citing papers.

Reads the corpus layer's sidecar only: running `chitragupta.enrich` must not change BM25. A
`pdftotext` parse has no sidecar and is not cut.
"""

import re
from pathlib import Path

from chitragupta.core.corpus import passages

# Anchored at both ends so "Reference architecture" is not a cut point.
_HEADER = re.compile(
    r"^(\d+\s*[.)]?\s*)?(references|bibliography|works cited|literature cited)\s*[:.]?$",
    re.I,
)


def reference_cut_index(found: list) -> int | None:
    """The shared rule: the passage-level index cuts on this same boundary."""
    for i in range(len(found) - 1, -1, -1):
        passage = found[i]
        if passage.label == "section_header" and _HEADER.match((passage.text or "").strip()):
            return i
    return None


def _last_header(found: list) -> str | None:
    cut = reference_cut_index(found)
    return None if cut is None else (found[cut].text or "").strip()


def strip_references(text: str, parsed_path: str | None) -> str:
    """Unchanged when there is no sidecar, no heading, or a heading absent from `text`: indexing
    nothing would be worse than the bibliography. `parsed_path`'s stem only opens the sidecar; no
    citekey is derived from it.
    """
    if not parsed_path:
        return text
    found = passages.corpus_passages(Path(parsed_path).stem)
    if not found:
        return text
    header = _last_header(found)
    if header is None:
        return text
    cut = text.rfind(header)
    if cut == -1:
        return text
    return text[:cut]
