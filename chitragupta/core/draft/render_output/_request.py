"""What a render was asked for, and what it worked out before it runs pandoc."""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.page import ARTICLE


@dataclass(frozen=True)
class RenderRequest:
    """`output_dir` is confined to `content/` and not mirrored into.
    `fragment=True` is for a unit read into a book: no preamble, and the top heading becomes a
    chapter. `defer_citations=True` keeps the standalone article but leaves citations to bibtex; the
    gate runs as for any render.
    """

    input_path: str | Path
    output_format: str = "pdf"
    documentclass: str = ARTICLE.documentclass
    fontsize: str = ARTICLE.fontsize
    papersize: str = ARTICLE.papersize
    margin: str = ARTICLE.margin
    csl: str | Path | None = None
    collapse_citations: bool | None = None
    output_dir: str | Path | None = None
    fragment: bool = False
    index_terms: str | Path | None = None
    defer_citations: bool = False
    # For a copy of a draft rendered from outside `content/drafts/`, where no `math.md` mirrors.
    math_mapping_path: str | Path | None = None
    omit_solutions: bool = False

    @property
    def deferred(self) -> bool:
        return self.fragment or self.defer_citations


@dataclass(frozen=True)
class Prepared:
    # The request's own, confined to `content/`: use this one, never `request.input_path`.
    input_path: Path
    out_path: Path
    safe_md: Path
    safe_bib: Path
    csl_path: Path
    figure_refs: list[str] = field(default_factory=list)
    preamble_files: list[Path] = field(default_factory=list)
    has_code_block: bool = False
    has_check_block: bool = False
