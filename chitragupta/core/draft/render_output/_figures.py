"""Figures: the ASCII/TikZ pair, and switching between them per format.

A thesis `.tex` fragment keeps a real inline figure, since the user reads it into their own thesis
where this module never runs. Every check reports and carries on: a figure problem still leaves a
renderable draft.
"""

import re
import subprocess
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core.markup import _pandoc_cites
from chitragupta.core.draft import citation_gate
from chitragupta.core import config
from chitragupta.core import install, programs
from chitragupta.core.draft.render_output import _markers
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.draft.render_output._figure_anchor import figure_block
from chitragupta.core.draft.render_output._figure_captions import warnings as _caption_warnings
from chitragupta.core.draft.render_output._paths import _MARKDOWN_SUFFIXES


# Also matches inside a code block that discusses LaTeX; harmless, as no such file exists.
_LATEX_INCLUDE_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")


def _local_tex_include_refs(text: str) -> list[str]:
    return list(_LATEX_INCLUDE_RE.findall(text))


# The base name without suffix, from which `<base>.tex` and `<base>.txt` derive. The LaTeX one must
# be a comment: a real include of the `.txt` in a thesis would make TeX read ASCII art and fail.
_FIGURE_MARKER_MD_RE = re.compile(
    r"^[ \t]*<!--[ \t]*figure:[ \t]*(\S+)[ \t]*-->[ \t]*$", re.MULTILINE
)
_FIGURE_MARKER_TEX_RE = re.compile(r"^[ \t]*%[ \t]*figure:[ \t]*(\S+)[ \t]*$", re.MULTILINE)

# Matched alone, never with a trailing fence: a leftover fence would double the figure in the
# rendered output.


def _tikz_path(base: str) -> str:
    return f"{base}.tex"


def _ascii_path(base: str) -> str:
    return f"{base}.txt"


# The `.tex` fragment's mirror: the real include and the comment naming its ASCII twin.
_INPUT_WITH_MARKER_RE = re.compile(
    r"^[ \t]*\\(?:input|include)\{([^}]+)\}[ \t]*\n"
    r"(?:[ \t]*\n)*"
    r"[ \t]*%[ \t]*figure:[ \t]*(\S+)[ \t]*(?:\n|$)",
    re.MULTILINE,
)

# The only formats a TikZ picture can draw in; pandoc silently drops it elsewhere, so other formats
# take the ASCII form.
_TEX_FORMATS = {"tex", "latex", "pdf"}


def _markdown_bases(text: str) -> list[str]:
    """A marker shown inside code is an example: it names no figure."""
    return [m.group(1) for m in _markers.live(_FIGURE_MARKER_MD_RE, text, latex=False)]


def _tikz_alt_refs(text: str) -> list[str]:
    return [_tikz_path(base) for base in _markdown_bases(text)]


def _markdown_ascii_refs(text: str) -> list[str]:
    return [_ascii_path(base) for base in _markdown_bases(text)]


def _figure_refs(text: str) -> list[str]:
    """Both spellings, since the copy beside a `tex` output and the `tikz` package load read the
    draft on disk.
    """
    return _local_tex_include_refs(text) + _tikz_alt_refs(text)


def _resolve_sibling(draft_dir: Path, ref: str) -> Path | None:
    """None for an absolute or `..` reference, or a symlink out of the directory. Returns the
    unresolved spelling, since the copiers write to `dest_dir / ref`.
    """
    ref_path = Path(ref)
    if ref_path.is_absolute() or ".." in ref_path.parts:
        return None
    candidate = draft_dir / ref_path
    if not candidate.is_file():
        return None
    return candidate if config.resolves_inside(candidate, draft_dir) else None


def _require_tikz() -> None:
    """`tikz.sty` is `texlive-pictures`, so an engine on PATH proves nothing. A hard failure, not an
    ASCII fallback: output must not depend silently on the host. No `kpsewhich` means no probe.
    """
    kpsewhich = programs.resolve_program("kpsewhich")
    if kpsewhich is None:
        return
    probe = subprocess.run([kpsewhich, "tikz.sty"], capture_output=True, check=False)
    if probe.returncode != 0:
        raise MissingBinary(
            "This draft has a TikZ figure, but tikz.sty is not installed. On "
            "Debian/Ubuntu it is the 'texlive-pictures' package, which is "
            "separate from the texlive-latex-* packages the TeX engine itself "
            f"needs -- {install.remedy('os-deps')} installs both."
        )


def _substitute_tikz_for_ascii(text: str, draft_dir: Path, anchored: bool = False) -> str:
    """A marker naming no readable file is left alone so the draft still renders; `_figure_warnings`
    reports it.
    """

    def replace(match: re.Match) -> str:
        ref = _tikz_path(match.group(1))
        if _resolve_sibling(draft_dir, ref) is None:
            return match.group(0)
        return figure_block(ref, match.group(1), anchored)

    return _markers.sub_live(_FIGURE_MARKER_MD_RE, replace, text, latex=False)


def _substitute_ascii_for_marker(text: str, draft_dir: Path) -> str:
    """A missing file is left alone, as above."""

    def replace(match: re.Match) -> str:
        target = _resolve_sibling(draft_dir, _ascii_path(match.group(1)))
        if target is None:
            return match.group(0)
        body = target.read_text(encoding="utf-8").rstrip("\n")
        return f"```\n{body}\n```\n"

    return _markers.sub_live(_FIGURE_MARKER_MD_RE, replace, text, latex=False)


def _substitute_ascii_for_tikz(text: str, draft_dir: Path) -> str:
    """Otherwise pandoc's LaTeX reader drops the picture and the figure vanishes from the
    preview.
    """

    def replace(match: re.Match) -> str:
        target = _resolve_sibling(draft_dir, _ascii_path(match.group(2)))
        if target is None:
            return match.group(0)
        body = target.read_text(encoding="utf-8").rstrip("\n")
        return f"\\begin{{verbatim}}\n{body}\n\\end{{verbatim}}\n"

    return _INPUT_WITH_MARKER_RE.sub(replace, text)


def _ascii_alt_refs(text: str) -> list[str]:
    return [_ascii_path(base) for base in _FIGURE_MARKER_TEX_RE.findall(text)]


# `_pandoc_cites` covers `[@key]`; the regex and the gate's own LaTeX reading cover the commands.
_LATEX_CITE_RE = re.compile(r"\\cite[a-zA-Z]*\s*[\[{]")


def _figure_has_citekey(path: Path) -> bool:
    """`errors="replace"`: an advisory check must not be what stops a render."""
    body = path.read_text(encoding="utf-8", errors="replace")
    return bool(
        _pandoc_cites.citations(body)
        or _LATEX_CITE_RE.search(body)
        or citation_gate.extract_citekeys(body, latex=True)
    )


def _figure_warnings(text: str, input_path: Path) -> list[str]:
    is_markdown = input_path.suffix.lower() in _MARKDOWN_SUFFIXES
    language = "Markdown" if is_markdown else "LaTeX"
    wrong_marker = _FIGURE_MARKER_TEX_RE if is_markdown else _FIGURE_MARKER_MD_RE
    found = [
        f"{ref}: marker is the wrong kind for a {language} draft, so the figure "
        "will not be substituted"
        for ref in wrong_marker.findall(text)
    ]
    for ref in _figure_refs(text) + _ascii_alt_refs(text) + _markdown_ascii_refs(text):
        resolved = _resolve_sibling(input_path.parent, ref)
        if resolved is None:
            found.append(f"{ref}: not a readable file under {input_path.parent}")
        elif _figure_has_citekey(resolved):
            found.append(
                f"{ref}: contains a citekey. Figure files are not read by "
                f"`{prog_for('draft')} gate`, so a citekey here is ungated -- "
                "move the claim into the prose"
            )
    if not is_markdown:
        paired = {ref for ref, _ in _INPUT_WITH_MARKER_RE.findall(text)}
        found += [
            f"{ref}: no `%figure:` marker, so every non-LaTeX render omits this figure"
            for ref in _local_tex_include_refs(text)
            if ref not in paired
        ]
    return found + _caption_warnings(text, not is_markdown)


def _with_figures_for(text: str, input_path: Path, output_format: str) -> str:
    """The one no-op is a `.tex` fragment to `tex`/`pdf`: its TikZ is already inline."""
    is_markdown = input_path.suffix.lower() in _MARKDOWN_SUFFIXES
    wants_latex = output_format in _TEX_FORMATS
    if is_markdown and wants_latex:
        return _substitute_tikz_for_ascii(text, input_path.parent, output_format == "pdf")
    if is_markdown and not wants_latex:
        return _substitute_ascii_for_marker(text, input_path.parent)
    if not is_markdown and not wants_latex:
        return _substitute_ascii_for_tikz(text, input_path.parent)
    return text
