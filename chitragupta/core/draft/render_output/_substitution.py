"""The one chain that resolves every marker before a writer sees the text."""

from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft.render_output import (
    _chapter_number,
    _equation_captions,
    _figure_style,
    _math,
    _math_findings,
    _math_symbols,
    _paths,
    _raw_tex,
    _tables,
    _tex_preview,
)
from chitragupta.core.draft.render_output._citeproc import (
    drop_manual_refs,
    ignored_references,
    without_references,
)
from chitragupta.core.draft.render_output._figure_captions import figures as _declared_figures
from chitragupta.core.draft.render_output._figure_captions import (
    substitute_captions,
    substitute_refs,
)
from chitragupta.core.draft.render_output._figures import _figure_warnings, _with_figures_for


def _checked_math_mapping(
    draft_text: str, input_path: Path, mapping_path: "str | Path | None" = None
) -> "dict[str, str]":
    """`check` raises for the certain conditions; the gaps only print. A copy named by
    `mapping_path` (confined to `content/`), and a file that can have no `math.md`, print no gaps.
    """
    if mapping_path is not None:
        mapping_path = config.require_inside_content(Path(mapping_path), "math mapping")
    text = _math.mapping_text(input_path, mapping_path)
    rows = _math.mapping_rows(text)
    mapping = dict(rows)
    path = _math.mapping_path(input_path)
    _math.check(draft_text, input_path, mapping, mapping_path)
    if path is None:
        return mapping
    not_math = _math.not_math(text)
    glossary = _math_symbols.glossary_spans(input_path)
    found = _math_findings.duplicates(rows, not_math) + _math_findings.findings(
        draft_text, mapping, path.is_file(), not_math, glossary
    )
    for finding in found + _math_symbols.findings(rows, text):
        events.note(f"[math] {finding.message}")
    return mapping


# The tag keeps `[figure]`/`[table]` apart in the one stderr stream a skill reads. Collected above
# `render`'s md early return, or an unresolvable marker would go unreported there.
def _draft_warnings(draft_text: str, input_path: Path) -> "list[tuple[str, str]]":
    return (
        [("figure", w) for w in _figure_warnings(draft_text, input_path)]
        + [("figure", w) for w in _figure_style.warnings(draft_text, input_path)]
        + [("table", w) for w in _tables.warnings(draft_text, _is_latex(input_path))]
        + [("equation", w) for w in _equation_captions.warnings(draft_text, _is_latex(input_path))]
        + [("bibliography", w) for w in _own_references(draft_text, input_path)]
    )


def _is_latex(input_path: Path) -> bool:
    return input_path.suffix.lower() not in _paths._MARKDOWN_SUFFIXES


def _own_references(draft_text: str, input_path: Path) -> "list[str]":
    # Only Markdown carries a metadata block.
    return [] if _is_latex(input_path) else ignored_references(draft_text)


# The order is load-bearing. The figure list is computed once off the pristine `draft_text`: once
# captions or refs are rewritten, the caption pair regex finds false pairs. Captions and refs run
# before `_with_figures_for` replaces the marker. Mathematics goes after figures because a figure
# can introduce an ASCII fence that `_math` reads.
# The md path passes an empty mapping, so no math is substituted, but tables and equation numbers
# still run there, since nothing else numbers them.
def _substituted(
    draft_text: str,
    input_path: Path,
    output_format: str,
    math_mapping: "dict[str, str]",
    fragment: bool = False,
    defer_citations: bool = False,
) -> str:
    """`fragment` also drops the References section, as the including document resolves citations
    once, and a self-stated chapter number. `defer_citations` drops the References only.
    """
    latex = _is_latex(input_path)
    if defer_citations:
        draft_text = drop_manual_refs(draft_text)
    if fragment:
        # `latex` off the `.tex` suffix, not `output_format`: a `.tex` draft's backticks are
        # quotes.
        draft_text = _chapter_number.unnumbered(drop_manual_refs(draft_text), latex)
    # A `.tex` draft's preview only; `_tex_preview` has why.
    draft_text = _tex_preview.rewrite(draft_text, input_path, output_format, fragment)
    declared = _declared_figures(draft_text, latex)
    with_captions = substitute_captions(draft_text, output_format, declared, latex)
    with_refs = substitute_refs(with_captions, output_format, declared, latex)
    with_figures = _with_figures_for(with_refs, input_path, output_format)
    tabled = _tables.substitute(with_figures, output_format, latex)
    numbered = _equation_captions.substitute(
        _math.substitute(tabled, math_mapping), output_format, latex
    )
    # Last in the chain, so it catches a raw span from any pass above too.
    if output_format == "md" and not latex:
        return without_references(_raw_tex.dropped(numbered))
    return numbered
