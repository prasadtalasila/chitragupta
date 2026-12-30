"""Building and running the pandoc invocation."""

import os
import re
import subprocess
import tempfile
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import config
from chitragupta.core import events, install, pdf_fonts, programs, tex_engine
from chitragupta.core.draft.render_output._citeproc import unaliased
from chitragupta.core.draft.render_output._csl import _collapsed_csl, _resolve_csl
from chitragupta.core.draft.render_output._errors import (
    ConversionError,
    MissingBinary,
    require_binary,
)
from chitragupta.core.draft.render_output import (
    _check_blocks,
    _floats,
    _index_terms,
    _tex_preview,
    _unit_labels,
)
from chitragupta.core.draft.render_output._request import Prepared, RenderRequest
from chitragupta.core.draft.render_output._tables import _LATEX_BOUND
from chitragupta.core.draft.render_output._tikz_libraries import header_include, preamble_libraries
from chitragupta.core.draft.render_output._unicode import font_header_path

# `longtable` captions use a width hardcoded to 4in. Guarded because the template loads `longtable`
# only when there is a table. LaTeX-bound only: HTML's template puts `header-includes` in its head.
_LONGTABLE_CAPTION_WIDTH = (
    r"header-includes=\ifdefined\LTcapwidth\setlength{\LTcapwidth}{\textwidth}\fi"
)

# LuaLaTeX for luaotfload's fallback chains: it prints any character some font has.
PDF_ENGINE = "lualatex"


def _render_csl(  # pragma: no cover-windows
    csl: str | Path | None, collapse_citations: bool | None, tmp_dir: Path
) -> Path:
    """`MissingBinary`, not a new type: every genre skill already warns-and-continues on it."""
    csl_path = _resolve_csl(csl) if csl is not None else config.CSL_STYLE_PATH
    if not csl_path.is_file():
        raise MissingBinary(
            f"CSL style not found at {csl_path}. A relative --csl is looked for "
            "under the current directory first, then the repo root. The IEEE "
            "style ships with this repo at assets/csl/ieee.csl -- pass --csl to "
            "point somewhere else, or see assets/csl/README.md to re-fetch it."
        )
    if collapse_citations is None:
        collapse_citations = config.RENDER_COLLAPSE_CITATIONS
    return _collapsed_csl(csl_path, tmp_dir) if collapse_citations else csl_path


def _has_code_block(text: str) -> bool:
    """Both the Markdown fence and the `.tex` environment. Not `citation_gate`'s matchers, which
    need a complete block: an unterminated fence should still load `fvextra`.
    """
    return bool(re.search(r"^[ \t]*(`{3,}|~{3,})", text, re.MULTILINE)) or bool(
        re.search(r"\\begin\{(verbatim|lstlisting|minted)\*?\}", text)
    )


def _pandoc_command(
    request: RenderRequest, prepared: Prepared
) -> tuple[list[str], dict[str, str] | None]:
    # A fragment is read into a larger document: no preamble, its `#` is a chapter. Citations are
    # deferred to one bibtex pass over the whole book, or two chapters get the same `[2]` for
    # different sources. `--no-highlight` too: the highlighting environments exist only in the
    # standalone template.
    fragment = request.fragment
    shape = ["--top-level-division=chapter", "--no-highlight"] if fragment else ["--standalone"]
    input_path, out_dir = prepared.input_path, prepared.out_path.parent
    cmd = [
        "pandoc",
        str(prepared.safe_md),
        *shape,
        *_unit_labels.pandoc_args(input_path, fragment),
        *_index_terms.pandoc_args(input_path, request.index_terms, out_dir),
        # Relative to the draft's directory. Without this, pandoc's PDF/DOCX writers silently
        # replace a missing image with its alt text.
        "--resource-path",
        str(input_path.resolve().parent),
        "--variable",
        f"documentclass={request.documentclass}",
        "--variable",
        f"fontsize={request.fontsize}",
        # The template appends "paper" itself: "a4paper" here would become "a4paperpaper". Don't
        # "fix" this back.
        "--variable",
        f"papersize={request.papersize}",
        "--variable",
        f"geometry:margin={request.margin}",
        *_citation_args(request, prepared),
        *_header_args(request, prepared),
    ]
    env = None
    if request.output_format == "pdf":  # pragma: no cover-windows
        pdf_args, env = _pdf_args(input_path)
        cmd += pdf_args
    cmd += ["-o", str(prepared.out_path)]
    return cmd, env


# The order is load-bearing: filters run in argv order.
def _citation_args(request: RenderRequest, prepared: Prepared) -> list[str]:
    """`defer_citations` takes a fragment's `--natbib` citations but none of its shape. `draft diff`
    renders both versions this way so a renumbered citation does not read as a change.
    """
    if request.deferred:
        resolving = ["--natbib"]
    else:
        resolving = [
            # Straight before `--citeproc`, so a `.bib` field's raw TeX (`\directlua{...}`) prints
            # as text. Before breakable_inline_code.lua too.
            "--lua-filter",
            str(config.shipped("assets", "pandoc", "bib_raw_tex_as_text.lua")),
            "--citeproc",
            "--csl",
            str(prepared.csl_path),
            # After citeproc: a Markdown output prints the style's (temporary) path.
            "--lua-filter",
            str(config.shipped("assets", "pandoc", "drop_csl_path.lua")),
        ]
    args = [
        *resolving,
        "--bibliography",
        str(prepared.safe_bib),
        # A no-op for non-LaTeX writers, so safe unconditionally.
        "--lua-filter",
        str(config.shipped("assets", "pandoc", "breakable_inline_code.lua")),
    ]
    # A deferred standalone render names its own style: the template default is author-year
    # `plainnat`. It must match the IEEE CSL of a plain render.
    if request.defer_citations:
        args += [
            "--variable",
            "biblio-style=IEEEtran",
            "--variable",
            "natbiboptions=numbers,sort&compress",
        ]
    return args


def _header_args(request: RenderRequest, prepared: Prepared) -> list[str]:
    output_format, fragment = request.output_format, request.fragment
    input_path, out_dir = prepared.input_path, prepared.out_path.parent
    args: list[str] = []
    # Only for a draft with a figure; the template lacks `tikz`. The libraries ride in the same
    # string (see `_tikz_libraries.py`).
    if prepared.figure_refs:  # pragma: no cover-windows
        libraries = preamble_libraries(
            prepared.figure_refs, input_path.parent, fragment, output_format
        )
        args += ["--variable", "header-includes=" + header_include(libraries)]
    # `verbatim` lines are unbreakable boxes that overrun the margin, so `fvextra` wraps them.
    # `Highlighting` keeps its `commandchars`, or highlight macros print literally. Conditional
    # because `fvextra` is texlive-latex-extra; a fragment's book supplies it itself.
    if prepared.has_code_block:  # pragma: no cover-windows
        args += [
            "--variable",
            "header-includes="
            r"\usepackage{fvextra}"
            r"\DefineVerbatimEnvironment{verbatim}{Verbatim}{breaklines}"
            r"\DefineVerbatimEnvironment{Highlighting}{Verbatim}{commandchars=\\\{\},breaklines}",
        ]
    # A file per -H, which pandoc emits after header-includes, the order the .sty needs (after
    # amssymb).
    for path in prepared.preamble_files:
        args += ["--include-in-header", str(path)]
    # Before the font header, which stays last.
    args += _tex_preview.pandoc_args(input_path, output_format, fragment)
    # A standalone render gets each by header; a fragment gets a copy beside it.
    args += _floats.preamble_args(output_format, fragment, prepared.figure_refs, out_dir)
    args += _check_blocks.pandoc_args(output_format, fragment, prepared.has_check_block, out_dir)
    if output_format in _LATEX_BOUND:  # pragma: no cover-windows
        args += ["--variable", _LONGTABLE_CAPTION_WIDTH]
    return args


def _pdf_args(  # pragma: no cover-windows
    input_path: Path,
) -> tuple[list[str], dict[str, str]]:
    _require_tex_readable_tmpdir()
    args = ["--pdf-engine", PDF_ENGINE]
    # Last in the preamble: sets the fonts and fallback chain itself, since pandoc 3.1.3's template
    # lacks `mainfontfallback`.
    args += ["--include-in-header", str(font_header_path())]
    # No `\write18` at all, not even TeX Live's restricted allow-list: that is still
    # document-chosen code execution. The read fence rides along (`tex_engine`).
    args += [f"--pdf-engine-opt={opt}" for opt in tex_engine.engine_opts()]
    # LaTeX's own search path, separate from --resource-path. The trailing separator keeps the
    # default path for style files; it is os.pathsep because TeX on Windows uses ';'. Merged with
    # os.environ, or PATH is lost and pandoc is not found.
    env = tex_engine.engine_env({"TEXINPUTS": f"{input_path.resolve().parent}{os.pathsep}"})
    # Reads outside the draft are refused, or a `.bib` title including a private file would typeset
    # it. The fence checks names as TeX spells them, so symlinks are invisible to it: hence
    # `_refuse_escaping_refs` and `_require_tex_readable_tmpdir`. Rules are set after the host env,
    # so a host cannot loosen them.
    # It fences TeX's reads, not Lua's: `\directlua` in a draft or figure can reach any user file
    # (an accepted residual, docs/SECURITY.md).
    return args, env


def _require_toolchain(output_format: str) -> None:  # pragma: no cover-windows
    require_binary("pandoc")
    if output_format == "pdf":
        _require_pdf_toolchain()


def _require_pdf_toolchain() -> None:
    """`lualatex` can be on PATH without its font loader, or without `pdf_fonts.REQUIRED_FONTS`,
    whose absence gives an error naming no remedy. No `kpsewhich` or `luaotfload-tool` means no
    probe.
    """
    require_binary(PDF_ENGINE)
    kpsewhich = programs.resolve_program("kpsewhich")
    if kpsewhich is None:
        return
    probe = subprocess.run([kpsewhich, "luaotfload.sty"], capture_output=True, check=False)
    if probe.returncode != 0:
        raise MissingBinary(
            "pdf rendering runs LuaLaTeX, but its font loader (luaotfload.sty) is "
            "not installed. On Debian/Ubuntu it is the 'texlive-luatex' package; "
            f"{install.remedy('os-deps')} installs it with the fonts a render uses."
        )
    # `is False`: None means no luaotfload-tool to ask, which says nothing.
    missing = [name for name in pdf_fonts.REQUIRED_FONTS if pdf_fonts.font_installed(name) is False]
    if missing:
        raise MissingBinary(
            f"pdf rendering needs {', '.join(missing)}, which LuaLaTeX cannot find, "
            f"and no pdf renders without {'them' if len(missing) > 1 else 'it'}. "
            f"{install.remedy('os-deps')} installs the fonts a render uses."
        )


def _require_tex_readable_tmpdir() -> None:
    """kpathsea's `openin_any=r` refuses a path with a dotted directory, so `TMPDIR=~/.cache/tmp`
    would fail every pdf with an error naming no remedy.
    """
    tmp = Path(tempfile.gettempdir())
    dotted = [part for part in tmp.parts if part.startswith(".")]
    if dotted:
        raise MissingBinary(
            f"pdf rendering cannot use the temp directory {tmp}: {PDF_ENGINE} runs "
            "with openin_any=r (docs/SECURITY.md), which refuses any path with a "
            f"dot-directory in it ({', '.join(dotted)}), and pandoc compiles "
            "there. Set TMPDIR to a directory without one, e.g. TMPDIR=/tmp."
        )


# What pandoc warns, exiting 0, before it writes HTML under an unknown extension.
_UNKNOWN_FORMAT = "Could not deduce format from file extension"

# What citeproc warns, exiting 0, for a citation it prints as a bold `key?`.
_NOT_FOUND_RE = re.compile(r"^\[WARNING\] Citeproc: citation (\S+) not found$", re.MULTILINE)


def _output_path(argv: list[str]) -> Path:
    return Path(argv[argv.index("-o") + 1])


def _refuse_unresolved(stderr: str, argv: list[str]) -> None:
    """The gate passed every key from the ledger, so the `.bib` and the ledger disagree."""
    keys = [unaliased(key) for key in _NOT_FOUND_RE.findall(stderr)]
    if not keys:
        return
    _output_path(argv).unlink(missing_ok=True)
    named = ", ".join(f"`{key}`" for key in keys)
    raise ConversionError(
        f"pandoc could not find {named} in {config.BIB_FILE_PATH}, so nothing was rendered. "
        "The citation gate passed each key from the ledger, so the .bib no longer holds it or "
        "spells its entry in a way pandoc cannot read. Re-export the bibliography, then run "
        f"`{prog_for('corpus')} sync`."
    )


# Pandoc chooses a pdf, and an engine of its own, from the output's suffix in any case (`.PDF`,
# `x.pdf`). Only `_pandoc_command`'s `pdf` branch names the engine with no shell escape and the
# read fence, so any other route to a pdf is refused.
def _refuse_unfenced_pdf(argv: list[str]) -> None:
    if "-o" in argv and "--pdf-engine" not in argv:
        name = _output_path(argv).name
        # The name's ending, which is pandoc's rule: `Path.suffix` is empty for `.pdf`.
        if name.lower().endswith(".pdf"):
            raise ConversionError(
                f"an output ending in {name[-4:]} is a pdf, and a pdf is rendered only with "
                "`--format pdf`, so nothing was rendered."
            )


def _run_pandoc(cmd: list[str], env: dict[str, str] | None) -> None:
    """Forwards any stderr pandoc printed even though it exited 0, such as a missing image."""
    _refuse_unfenced_pdf(cmd)
    # The engine by absolute path too: on Windows the one named by `--pdf-engine` is looked up in
    # cwd before PATH. Resolved here, not where `cmd` is built, because tests build it on hosts
    # with no TeX.
    argv = list(cmd)
    if "--pdf-engine" in argv:
        engine = argv.index("--pdf-engine") + 1
        argv[engine] = programs.require_program(argv[engine])
    try:
        result = tex_engine.run(argv[0], argv[1:], timeout=tex_engine.TIMEOUT, env=env)
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(
            f"pandoc did not finish in {tex_engine.TIMEOUT} seconds, so it and the TeX engine it "
            "started were stopped and nothing was rendered. A loop in the draft's raw LaTeX or in "
            "a figure is the usual cause."
        ) from exc
    result.check_returncode()
    if _UNKNOWN_FORMAT in result.stderr:
        out_path = _output_path(argv)
        out_path.unlink(missing_ok=True)
        raise ConversionError(
            f"pandoc writes no format named {out_path.suffix[1:]!r}, so nothing was "
            "rendered. Use one it knows, such as pdf, tex, docx, md or html."
        )
    if result.stderr.strip():
        for line in result.stderr.splitlines():
            events.note(f"[pandoc] {line}")
    _refuse_unresolved(result.stderr, argv)
    # Advisory: printed, never raised.
    if "--pdf-engine" in argv:
        _floats.note_float_pages(_output_path(argv))
