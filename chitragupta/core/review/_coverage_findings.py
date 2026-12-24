"""What the coverage report's findings are made of, apart so the report, its cards and its
rejections need not import one another.
"""

from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.citation_gate import extract_citekeys_from_line, is_latex

UNCITED_CANDIDATES = "uncited_candidates"
CITED_OUTSIDE_CANDIDATES = "cited_outside_candidates"


class CoverageHit(TypedDict):
    query: str
    rank: int


def cited_citekeys(draft_path: Path) -> set[str]:
    keys: set[str] = set()
    latex = is_latex(draft_path)
    for line in draft_path.read_text(encoding="utf-8").splitlines():
        keys.update(extract_citekeys_from_line(line, latex=latex))
    return keys
