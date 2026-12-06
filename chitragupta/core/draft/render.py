"""`draft render`'s builder: one draft rendered, its figures' looks refreshed.

Every failure `render_output.render` reports that is not a `Refusal` of its
own leaves as `RenderRefused`, carrying the line skills react to.
"""

import re
import subprocess
from pathlib import Path
from typing import Annotated

from chitragupta.core import config, events, reference_entries, results
from chitragupta.core.config_path import require_files
from chitragupta.core.draft import render_output
from chitragupta.core.corpus.ledger_refusals import NoLedger
from chitragupta.core.draft.render_output._errors import (
    ConversionError,
    MissingBinary,
    OutsideContentDir,
)
from chitragupta.core.draft.render_output._figures import _figure_refs
from chitragupta.core.draft.render_output._gate import UngatedDraft
from chitragupta.core.draft.render_output._math import MathMappingError
from chitragupta.core.draft.render_output._tex_preview import undefined_command_hint
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.page import ARTICLE
from chitragupta.core.refusals import Refusal


class RenderRefused(Refusal):
    """The gate, a math mapping, pandoc or a key gone mid-render refused the draft."""


# What `draft render` prints as a line and `figure look --draft` carries on past.
REFUSED = (MissingBinary, ConversionError, OutsideContentDir, NoLedger, RenderRefused)


class RenderPayload(Envelope, results.Noted):
    output: str
    format: str
    looks: list[Annotated[str, results.PRE_RENDERED]]  # a pdf render's `[figure-look]` notes


def _figure_repair_hint(input_arg: str) -> str:
    r"""The `draft-reviser` pointer to append to a failed render, or "".

    A bad TikZ figure fails the whole pdf, and TeX names a file, not a fix.
    Only for a draft with a figure. No repair here: redrawing is a drafting
    judgement, and a silent ASCII fallback would hide the breakage in the
    artifact a thesis `\input`s.
    """
    try:
        refs = _figure_refs(Path(input_arg).read_text(encoding="utf-8"))
    except OSError:
        return ""
    if not refs:
        return ""
    named = ", ".join(refs)
    return (
        f"\n[figure] This draft has a TikZ figure ({named}). If the error above "
        'names one, run the draft-reviser skill: "the TikZ figure <file> fails to '
        'compile; repair it or drop the figure". A figure that does not compile '
        "here will not compile in the document that \\input-s this draft either."
    )


# The message assets/latex/chitragupta-lualatex.tex raises for a character no
# fallback font has, worded like TeX's own so either source matches.
_UNICODE_ERROR_RE = re.compile(r"Missing character: There is no (.) \(U\+([0-9A-F]{4,6})\)")


def _unicode_repair_hint(stderr: str | None) -> str:
    r"""The fix for a character no font in the render's chain has, or "".

    Failing the build is deliberate: the alternative is a silent gap in the PDF
    (#996). The build stops at the first such character, so the hint names that
    one. `content/unicode-extra.tex` works under LuaLaTeX too, via the
    `_unicode._overlay_header` shim.
    """
    match = _UNICODE_ERROR_RE.search(stderr or "")
    if match is None:
        return ""
    char, code = match.groups()
    extra = config.CONTENT_DIR / "unicode-extra.tex"
    return (
        f"\n[unicode] No installed font has {char} (U+{code}), the first such character "
        f"in this draft. Either write it as LaTeX in the draft (for a symbol, its math "
        f"command, e.g. $\\aleph$), or teach this project to print it: add "
        f"\\DeclareUnicodeCharacter{{{code}}}{{...}} to {extra}, e.g. "
        f"\\DeclareUnicodeCharacter{{{code}}}{{\\ensuremath{{\\ast}}}}."
    )


def render_draft(
    input_path: str,
    output_format: str = "pdf",
    *,
    documentclass: str = ARTICLE.documentclass,
    fontsize: str = ARTICLE.fontsize,
    papersize: str = ARTICLE.papersize,
    margin: str = ARTICLE.margin,
    csl: str | None = None,
    collapse_citations: bool | None = None,
    output_dir: str | None = None,
    fragment: bool = False,
    index_terms: str | None = None,
    omit_solutions: bool = False,
) -> Path:
    """`render_output.render`, its failures raised as refusals. Shared by
    `figure look --draft` (#1052)."""
    try:
        return render_output.render(
            input_path,
            output_format,
            documentclass,
            fontsize,
            papersize,
            margin,
            csl,
            collapse_citations,
            output_dir,
            fragment=fragment,
            index_terms=index_terms,
            omit_solutions=omit_solutions,
        )
    except (MathMappingError, UngatedDraft) as exc:
        # Non-zero, deliberately: rendering a marked equation as verbatim is the
        # defect §12 exists to prevent, and the gate refuses before any format.
        raise RenderRefused(str(exc)) from exc
    except subprocess.CalledProcessError as exc:  # pragma: no cover-windows
        raise RenderRefused(
            f"pandoc failed: {exc.stderr or exc}"
            f"{_figure_repair_hint(input_path)}{_unicode_repair_hint(exc.stderr)}"
            f"{undefined_command_hint(exc.stderr, input_path)}"
        ) from exc
    except reference_entries.MissingCitekey as exc:
        # Reached only if the ledger changes between the gate and the reference
        # list (a sync mid-render); a bare KeyError still surfaces as itself.
        raise RenderRefused(f"{exc.args[0] if exc.args else exc}") from exc


def _looks(draft: Path, pdf: Path, output_dir: str | None) -> list[str]:
    """Refresh the looks and page pictures of `draft`'s figures (#1052) under
    `output_dir` when given (#1114). Never a reason the render fails."""
    # Deferred: `draft --help` imports this module and need not load `core/figure/`.
    from chitragupta.core.figure._look_draft import notes, refresh

    lines = notes(refresh(draft, pdf, None if output_dir is None else Path(output_dir)))
    for line in lines:
        events.note(line)
    return lines


RENDER = Invocation(
    "draft render",
    Positional("input_path", kind="path"),
    Option("output_format", "--format", default="pdf"),
    Option("documentclass", "--documentclass", default=ARTICLE.documentclass),
    Option("fontsize", "--fontsize", default=ARTICLE.fontsize),
    Option("papersize", "--papersize", default=ARTICLE.papersize),
    Option("margin", "--margin", default=ARTICLE.margin),
    Option("csl", "--csl", kind="path"),
    Option("output_dir", "--output-dir", kind="path"),
    Flag("fragment", "--fragment"),
    Option("index_terms", "--index-terms", kind="path"),
    Flag("omit_solutions", "--omit-solutions"),
    Flag("collapse_citations", "--no-collapse-citations", negated=True),
    slow=True,
)


@results.command(RENDER)
def build_render(
    input_path: str,
    output_format: str = "pdf",
    *,
    documentclass: str = ARTICLE.documentclass,
    fontsize: str = ARTICLE.fontsize,
    papersize: str = ARTICLE.papersize,
    margin: str = ARTICLE.margin,
    csl: str | None = None,
    collapse_citations: bool | None = None,
    output_dir: str | None = None,
    fragment: bool = False,
    index_terms: str | None = None,
    omit_solutions: bool = False,
) -> RenderPayload:
    """Raises `NotFound` with exit code 2 when `input_path` names no file,
    then `RenderRefused`, render's `MissingBinary`, `ConversionError`,
    `OutsideContentDir` and `NoLedger`."""
    require_files("render", [input_path])
    output = render_draft(
        input_path,
        output_format,
        documentclass=documentclass,
        fontsize=fontsize,
        papersize=papersize,
        margin=margin,
        csl=csl,
        collapse_citations=collapse_citations,
        output_dir=output_dir,
        fragment=fragment,
        index_terms=index_terms,
        omit_solutions=omit_solutions,
    )
    looks = []
    if output_format == "pdf":
        looks = _looks(Path(input_path), output, output_dir)
    return RenderPayload(output=str(output), format=output_format, looks=looks)
