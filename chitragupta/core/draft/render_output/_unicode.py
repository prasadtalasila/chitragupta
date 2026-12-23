"""Which renders get `assets/latex/chitragupta-unicode.sty`, and how a project's own
`content/unicode-extra.tex` reaches the preamble.

The `.sty` is only for output someone else compiles, often with pdflatex, and only when the draft
contains a mapped character. The overlay works on every engine through a shim, as
`DeclareUnicodeCharacter` is pdflatex-only.
"""

import re
import shutil
import unicodedata
from functools import cache
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft.render_output._tables import _LATEX_BOUND

STY_NAME = "chitragupta-unicode"
FONT_HEADER = "chitragupta-lualatex"
EXTRA_NAME = "unicode-extra.tex"
# One entry per line, as scripts/generate_unicode_sty.py writes it.
_ENTRY_RE = re.compile(r"^\\chitragupta@char\{(.)\}", re.MULTILINE)


def sty_path() -> Path:
    return config.shipped("assets", "latex", f"{STY_NAME}.sty")


@cache
def font_header_path() -> Path:
    return config.shipped("assets", "latex", f"{FONT_HEADER}.tex")


def mapped_characters() -> frozenset[str]:
    """Read from the file so the generator's output is the one runtime truth."""
    return frozenset(_ENTRY_RE.findall(sty_path().read_text(encoding="utf-8")))


def needs_sty(text: str) -> bool:
    """Asked after NFC, as pandoc receives it: NFC turns U+2126 OHM SIGN into U+03A9, which only the
    `.sty` prints.
    """
    return not mapped_characters().isdisjoint(unicodedata.normalize("NFC", text))


def _extra_path() -> Path | None:
    path = config.CONTENT_DIR / EXTRA_NAME
    return path if path.is_file() else None


# For engines lacking `\DeclareUnicodeCharacter`, on `newunicodechar`. `\lowercase` turns the hex
# into the character `
# ewunicodechar` takes. Skipped where the command exists.
_DECLARE_SHIM = (
    "\\ifdefined\\DeclareUnicodeCharacter\\else\n"
    "  \\usepackage{newunicodechar}\n"
    "  \\newcommand\\DeclareUnicodeCharacter[2]{%\n"
    '    \\begingroup\\lccode`\\~="#1\\relax\n'
    "    \\lowercase{\\endgroup\\newunicodechar{~}}{#2}}\n"
    "\\fi\n"
)


def _overlay_header(extra: Path, tmp_dir: Path) -> Path:
    """A copy in `tmp_dir`, so the project's file is never rewritten."""
    header = tmp_dir / "unicode-extra-header.tex"
    header.write_text(_DECLARE_SHIM + extra.read_text(encoding="utf-8"), encoding="utf-8")
    return header


def preamble_files(
    text: str, output_format: str, fragment: bool, tmp_dir: Path, out_dir: Path
) -> list[Path]:
    """In order. Copies the `.sty` beside a `.tex` output, and emits the fragment notice."""
    if output_format not in _LATEX_BOUND:
        return []
    # A pdf is compiled here by LuaLaTeX, which needs no `.sty`; a `.tex` may later meet pdflatex.
    needed = output_format != "pdf" and needs_sty(text)
    if needed:
        out_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sty_path(), out_dir / f"{STY_NAME}.sty")
    if fragment:
        # pandoc's -H implies --standalone, so a fragment gets none.
        if needed:
            shutil.copyfile(font_header_path(), out_dir / f"{FONT_HEADER}.tex")
            events.note(
                f"[unicode] {FONT_HEADER}.tex and {STY_NAME}.sty copied beside the "
                "fragment -- a fragment has no preamble; in the assembling document, "
                "under lualatex: \\usepackage{fontspec}\\usepackage{unicode-math}"
                f"\\input{{{FONT_HEADER}}}; under pdflatex: \\usepackage{{{STY_NAME}}}"
            )
        return []
    files = []
    if needed:
        header = tmp_dir / f"{STY_NAME}-header.tex"
        header.write_text(f"\\usepackage{{{STY_NAME}}}\n", encoding="utf-8")
        files.append(header)
    extra = _extra_path()
    if extra is not None:
        files.append(_overlay_header(extra, tmp_dir))
    return files
