"""Stage 7: Pandoc/LaTeX rendering of generated Markdown into PDF/DOCX. Fails with MissingBinary
where the binaries are absent.

All fixups happen on temp copies; the draft and the real `bibliography.bib` are never modified.
Every path this module reads or writes resolves inside `config.CONTENT_DIR`, or `OutsideContentDir`
is raised. `--format md` on a Markdown draft skips pandoc, whose Markdown writer escapes markers.
"""

import os
import re
import tempfile
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft import apparatus, references
from chitragupta.core.page import ARTICLE
from chitragupta.core.draft.render_output._assets import (
    _MD_IMAGE_RE,
    _URI_SCHEME_RE,
    _copy_local_images,
    _copy_local_tex_includes,
    _local_image_refs,
    _refuse_escaping_refs,
)
from chitragupta.core.draft.render_output._citeproc import (
    _REFS_ANCHOR,
    _alias_for,
    _safe_render_inputs,
    _sanitize_for_latex,
    _swap_manual_refs_for_citeproc,
)
from chitragupta.core.draft.render_output import (
    _assets,
    _check_blocks,
    _equation_captions,
    _math,
    _tables,
    _unicode,
)
from chitragupta.core.draft.render_output._csl import (
    _CSL_CITATION_TAG_RE,
    _collapsed_csl,
    _resolve_csl,
)
from chitragupta.core.draft.render_output._errors import (
    ConversionError,
    MissingBinary,
    OutsideContentDir,
    _require,
)
from chitragupta.core.draft.render_output._figure_captions import figures as _declared_figures
from chitragupta.core.draft.render_output._figure_captions import (
    substitute_captions,
    substitute_refs,
)
from chitragupta.core.draft.render_output._figures import (
    _FIGURE_MARKER_MD_RE,
    _FIGURE_MARKER_TEX_RE,
    _INPUT_WITH_MARKER_RE,
    _LATEX_CITE_RE,
    _LATEX_INCLUDE_RE,
    _TEX_FORMATS,
    _ascii_alt_refs,
    _ascii_path,
    _figure_has_citekey,
    _tikz_path,
    _figure_refs,
    _figure_warnings,
    _local_tex_include_refs,
    _markdown_ascii_refs,
    _require_tikz,
    _resolve_sibling,
    _substitute_ascii_for_marker,
    _substitute_ascii_for_tikz,
    _substitute_tikz_for_ascii,
    _tikz_alt_refs,
    _with_figures_for,
)
from chitragupta.core.draft.render_output._pandoc import (
    _has_code_block,
    _pandoc_command,
    _render_csl,
)
from chitragupta.core.draft.render_output._pandoc import _require_pdf_toolchain, _require_toolchain
from chitragupta.core.draft.render_output._pandoc import _run_pandoc
from chitragupta.core.draft.render_output._paths import _MARKDOWN_SUFFIXES, _output_dir, _target_dir
from chitragupta.core.draft.render_output._gate import gated_warnings
from chitragupta.core.draft.render_output._substitution import _checked_math_mapping, _substituted

# Re-exported deliberately: callers and tests reach these, private helpers included, as
# `render_output._X`.
__all__ = ["MissingBinary", "OutsideContentDir", "render"]


def _copy_local_assets(input_path: Path, dest_dir: Path, deferred: bool = False) -> None:
    """`deferred` (a fragment or deferred citations) adds the aliased `.bib` for bibtex."""
    _copy_local_images(input_path, dest_dir)
    _copy_local_tex_includes(input_path, dest_dir)
    if deferred:
        _assets._copy_book_bibliography(dest_dir)


# The format becomes the output file's suffix, so anything but a plain extension could name another
# file or folder. Lower case only: pandoc reads `.PDF` as a pdf, and the engine's fences are chosen
# by the exact word `pdf`. The webapp's `Format` holds the same rule.
_PLAIN_FORMAT_RE = re.compile(r"[a-z0-9]{1,16}")


def _refuse_miscalled(
    output_format: str, fragment: bool, defer_citations: bool, omit_solutions: bool = False
) -> None:
    if not _PLAIN_FORMAT_RE.fullmatch(output_format):
        raise ConversionError(
            f"{output_format!r} is not an output format, so nothing was rendered. Use one "
            "extension pandoc writes, in lower case, such as pdf, tex, docx, md or html."
        )
    _refuse_misdeferred(output_format, fragment, defer_citations, omit_solutions)


def _refuse_misdeferred(
    output_format: str, fragment: bool, defer_citations: bool, omit_solutions: bool = False
) -> None:
    """Raises `ValueError` for a deferred render that is not a standalone `tex`: a caller's mistake,
    outside `RENDER_FAILURES`.
    """
    if defer_citations and (fragment or output_format != "tex"):
        raise ValueError(
            "defer_citations renders a standalone tex document; it takes "
            f"output_format='tex' and no fragment (got {output_format!r}, "
            f"fragment={fragment})"
        )
    if omit_solutions and not (fragment and output_format == "tex"):
        raise ValueError(
            "omit_solutions applies to a book's tex fragment; pass fragment=True and "
            f"output_format='tex' (got {output_format!r}, fragment={fragment})"
        )


_SOLUTIONS_BEGIN = "%chitragupta-solutions-begin"
_SOLUTIONS_END = "%chitragupta-solutions-end"


def _side_path(out_path: Path) -> Path:
    return out_path.with_name(f"{out_path.stem}.solutions{out_path.suffix}")


def _with_solution_marks(
    substituted: str, input_path: Path, out_path: Path, omit_solutions: bool
) -> str:
    """The solutions are fenced by two raw-LaTeX comment lines, for `_split_solutions` to cut out
    after one conversion, so footnotes, links and labels are resolved across the whole chapter. A
    chapter with no solutions loses last run's `<stem>.solutions.tex`.
    """
    if not (omit_solutions and apparatus.is_textbook(input_path)):
        return substituted
    marked = apparatus.marked(
        substituted,
        f"```{{=latex}}\n{_SOLUTIONS_BEGIN}\n```",
        f"```{{=latex}}\n{_SOLUTIONS_END}\n```",
    )
    if marked is None:
        _side_path(out_path).unlink(missing_ok=True)
        return substituted
    return marked


def _split_solutions(out_path: Path) -> None:
    """Only a tex fragment carries the marks."""
    if out_path.suffix != ".tex":
        return
    text = out_path.read_text(encoding="utf-8")
    if _SOLUTIONS_BEGIN not in text:
        return
    before, rest = text.split(_SOLUTIONS_BEGIN + "\n", 1)
    body, after = rest.split(_SOLUTIONS_END + "\n", 1)
    out_path.write_text(before + after, encoding="utf-8")
    _side_path(out_path).write_text(body.strip("\n") + "\n", encoding="utf-8")


def render(
    input_path: str,
    output_format: str = "pdf",
    documentclass: str = ARTICLE.documentclass,
    fontsize: str = ARTICLE.fontsize,
    papersize: str = ARTICLE.papersize,
    margin: str = ARTICLE.margin,
    csl: str | Path | None = None,
    collapse_citations: bool | None = None,
    output_dir: str | Path | None = None,
    fragment: bool = False,
    index_terms: str | Path | None = None,
    defer_citations: bool = False,
    # For a copy of a draft rendered from outside `content/drafts/`, where no `math.md` mirrors.
    math_mapping_path: str | Path | None = None,
    omit_solutions: bool = False,
) -> Path:
    """Renders `input_path` (Pandoc markdown) to `output_format` (pdf/tex/docx/...). `output_dir` is
    confined to `content/` and not mirrored into.
    `fragment=True` is for a unit read into a book: no preamble, and the top heading becomes a
    chapter. `defer_citations=True` keeps the standalone article but leaves citations to bibtex; the
    gate runs as for any render.
    """
    _refuse_miscalled(output_format, fragment, defer_citations, omit_solutions)
    input_path = config.require_inside_content(Path(input_path))
    out_dir = _target_dir(input_path, output_dir)
    # Read once and threaded through: separate reads could disagree.
    draft_text = input_path.read_text(encoding="utf-8")
    # Before the early return, so an md-to-md render still reports figure problems.
    for prefix, warning in gated_warnings(draft_text, input_path):
        events.note(f"[{prefix}] {warning}")
    if output_format == "md" and input_path.suffix.lower() in _MARKDOWN_SUFFIXES:
        # Markdown in, Markdown out is citation numbering, not conversion.
        _copy_local_assets(input_path, out_dir)
        return references.write_numbered(
            input_path, out_dir, _substituted(draft_text, input_path, output_format, {})
        )

    math_mapping = _checked_math_mapping(draft_text, input_path, math_mapping_path)
    _refuse_escaping_refs(input_path, draft_text)

    # From here on needs the real pandoc/LuaLaTeX toolchain.
    _require_toolchain(output_format)  # pragma: no cover-windows
    figure_refs = _figure_refs(draft_text)  # pragma: no cover-windows
    if figure_refs and output_format in _TEX_FORMATS:  # pragma: no cover-windows
        _require_tikz()

    out_dir.mkdir(parents=True, exist_ok=True)  # pragma: no cover-windows
    _copy_local_assets(input_path, out_dir, fragment or defer_citations)  # pragma: no cover-windows
    out_path = out_dir / f"{input_path.stem}.{output_format}"  # pragma: no cover-windows

    with tempfile.TemporaryDirectory() as tmp:  # pragma: no cover-windows
        safe_md, safe_bib = _safe_render_inputs(
            input_path,
            config.BIB_FILE_PATH,
            Path(tmp),
            _with_solution_marks(
                _substituted(
                    draft_text, input_path, output_format, math_mapping, fragment, defer_citations
                ),
                input_path,
                out_path,
                omit_solutions,
            ),
        )
        cmd, env = _pandoc_command(
            safe_md,
            safe_bib,
            _render_csl(csl, collapse_citations, Path(tmp)),
            out_path,
            input_path,
            output_format,
            documentclass,
            fontsize,
            papersize,
            margin,
            figure_refs,
            fragment,
            _has_code_block(draft_text),
            _unicode.preamble_files(draft_text, output_format, fragment, Path(tmp), out_dir),
            index_terms,
            defer_citations,
            _check_blocks.has_check_block(draft_text),
        )
        _run_pandoc(cmd, env)
    _split_solutions(out_path)  # pragma: no cover-windows

    return out_path  # pragma: no cover-windows
