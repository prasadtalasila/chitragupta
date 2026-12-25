"""The redline: latexdiff over two deferred renders, compiled to a PDF.

Citations stay `citep{key}` so latexdiff marks only added or dropped ones. Markup is redefined with
`lua-ul` after latexdiff's preamble: its default `ulem` is not in `texlive-luatex`. Redrawn figures
and moved sections are invisible to latexdiff, so they are flagged in the margin.
"""

import re
import shutil
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired

from chitragupta.core.progname import prog_for_command
from chitragupta.core import config
from chitragupta.core import install, programs, tex_engine
from chitragupta.core.draft.latex_escape import escape_latex
from chitragupta.core.draft.draft_diff._compare import ChangeReport, SectionChange
from chitragupta.core.draft.draft_diff._report import header
from chitragupta.core.draft.draft_diff._titles import group_end, plain_title, report_title
from chitragupta.core.draft.render_output._errors import MissingBinary

# A 1 in margin wraps a note a word per line.
_HOUSE_MARKUP = r"""%DIF chitragupta house markup: lua-ul
\usepackage{lua-ul}
\usepackage{marginnote}
\geometry{right=2.2in,marginparwidth=1.8in}
\definecolor{DIFaddcolor}{rgb}{0,0.30,0.75}
\definecolor{DIFdelcolor}{rgb}{0.75,0,0}
\RenewDocumentCommand{\DIFadd}{m}{{\color{DIFaddcolor}\underLine{#1}}}
\RenewDocumentCommand{\DIFdel}{m}{{\color{DIFdelcolor}\strikeThrough{#1}}}
\RenewDocumentCommand{\DIFaddFL}{m}{{\color{DIFaddcolor}\underLine{#1}}}
\RenewDocumentCommand{\DIFdelFL}{m}{{\color{DIFdelcolor}\strikeThrough{#1}}}
\newcommand{\cgchangenote}[1]{\marginnote{\footnotesize\sffamily #1}}
"""

_BEGIN_DOCUMENT = "\\begin{document}"

# The `ulem` load and the AMSMATHULEM block. Listings `\sout`/`\uwave` keep their colour and lose
# the rule.
_ULEM_LOAD = re.compile(r"^\\RequirePackage\[[^]\n]*\]\{ulem\}.*\n", re.MULTILINE)
_AMSMATHULEM = re.compile(
    r"^%DIF AMSMATHULEM PREAMBLE.*\n(?:(?!%DIF [A-Z_]+ PREAMBLE).*\n)*", re.MULTILINE
)
_LISTINGS_ULEM = re.compile(r"\\(?:sout|uwave)\]")

# What bibtex prints last when it met an error, and only then.
_BIBTEX_ERRORS = re.compile(
    r"^\((There (?:was|were) \d+ error messages?|That was a fatal error)\)", re.MULTILINE
)
_BIBLIOGRAPHY = re.compile(r"\\bibliography\{[^}]*\}")
_BIB_FILE = "bibliography.bib"
_HEADING = re.compile(r"\\(?:sub){0,2}section\*?\{")


def _latexdiff_hint() -> str:
    return (
        "'latexdiff' is not on PATH; the redline needs it. On Debian/Ubuntu, "
        f"`apt install latexdiff`, or {install.remedy('os-deps')}; "
        f"`{prog_for_command('doctor')}` checks it. The Markdown report does not need it."
    )


class RedlineFailed(RuntimeError):
    pass


def _heading_ends(tex: str) -> dict[str, list[int]]:
    ends: dict[str, list[int]] = {}
    for match in _HEADING.finditer(tex):
        end = group_end(tex, match.end() - 1)
        title = plain_title(tex[match.end() : end - 1])
        if title:
            ends.setdefault(title, []).append(end)
    return ends


def _section_note(change: SectionChange) -> str:
    notes = (["moved"] if change.kind == "moved" else []) + [f"log: {e}" for e in change.log]
    # One note per heading: two `\marginnote`s at one place print over each other.
    return "\\newline ".join(escape_latex(note) for note in notes)


def _section_inserts(tex: str, report: ChangeReport) -> list[tuple[int, str]]:
    ends, seen = _heading_ends(tex), {}
    inserts = []
    for change in report.sections:
        if change.kind == "removed":
            continue
        title = report_title(change.title, report.new.suffix)
        occurrence = seen[title] = seen.get(title, -1) + 1
        note = _section_note(change)
        anchors = ends.get(title, [])
        if note and occurrence < len(anchors):
            inserts.append((anchors[occurrence], f"\\cgchangenote{{{note}}}"))
    return inserts


def _figure_inserts(tex: str, report: ChangeReport) -> list[tuple[int, str]]:
    note = f"\\cgchangenote{{figure redrawn since {escape_latex(report.old.ref)}}}"
    return [
        (match.start(), note)
        for figure in report.figures or []
        if figure.kind == "redrawn"
        for match in re.finditer(re.escape(f"\\input{{{figure.name}.tex}}"), tex)
    ]


def _banner(report: ChangeReport) -> str:
    return (
        "\\noindent\\fbox{\\parbox{\\dimexpr\\linewidth-2\\fboxsep-2\\fboxrule\\relax}"
        f"{{\\sffamily\\small {escape_latex(header(report))}\\quad "
        "\\DIFadd{added} \\DIFdel{removed}}}\\par\\medskip\n"
    )


def patch(diff_tex: str, report: ChangeReport) -> str:
    tex = _ULEM_LOAD.sub("", diff_tex)
    tex = _AMSMATHULEM.sub("", tex)
    tex = _LISTINGS_ULEM.sub("]", tex)
    tex = _BIBLIOGRAPHY.sub(lambda _: "\\bibliography{bibliography}", tex)
    inserts = _section_inserts(tex, report) + _figure_inserts(tex, report)
    for at, text in sorted(inserts, reverse=True):
        tex = tex[:at] + text + tex[at:]
    before, begin, after = tex.partition(_BEGIN_DOCUMENT)
    return f"{before}{_HOUSE_MARKUP}{begin}\n{_banner(report)}{after}"


def _refuse_missing(**found: "str | None") -> None:
    if found["latexdiff"] is None:
        raise MissingBinary(_latexdiff_hint())
    for name, path in found.items():
        if path is None:
            raise MissingBinary(
                f"'{name}' is not on PATH; the redline compiles with LuaLaTeX and bibtexu."
            )


# The one patch point for launches, faked by tests here only.
def _run(argv: list[str], *, cwd: "Path | None" = None) -> CompletedProcess[str]:
    return tex_engine.run(
        argv[0],
        argv[1:],
        timeout=tex_engine.TIMEOUT,
        cwd=cwd,
        env=tex_engine.engine_env(),
        encoding="utf-8",
        errors="replace",
    )


def _launch(argv: list[str], cwd: "Path | None" = None) -> CompletedProcess[str]:
    """Draft text may be someone else's: every launch has the render's limit and environment."""
    try:
        return _run(argv, cwd=cwd)
    except TimeoutExpired as exc:
        raise RedlineFailed(
            f"{Path(argv[0]).name} did not finish in {tex_engine.TIMEOUT} seconds and was "
            "stopped; a loop in the draft's TeX is the usual cause."
        ) from exc


def _write_diff(latexdiff: str, math: str, old: Path, new: Path, target: Path, report) -> None:
    result = _launch([latexdiff, f"--math-markup={math}", str(old), str(new)])
    if result.returncode != 0:
        raise RedlineFailed(f"latexdiff failed on {old} and {new}:\n{result.stderr.strip()}")
    target.write_text(patch(result.stdout, report), encoding="utf-8")


def _lualatex(lualatex: str, work: Path, name: str) -> bool:
    argv = [lualatex, *tex_engine.engine_opts(), "-interaction=nonstopmode", name]
    return _launch(argv, work).returncode == 0


def _compile(lualatex: str, bibtexu: str, work: Path, name: str) -> bool:
    """bibtexu runs only if a citation was written (none counts as an error). It exits 1 on warnings
    alone, so only the `.blg`'s closing error count is read.
    """
    for leftover in (".aux", ".bbl", ".blg"):
        (work / f"{name}{leftover}").unlink(missing_ok=True)
    if not _lualatex(lualatex, work, f"{name}.tex"):
        return False
    aux = (work / f"{name}.aux").read_text(encoding="utf-8", errors="replace")
    if "\\citation{" in aux:
        _bibtex(bibtexu, work, name)
    return all(_lualatex(lualatex, work, f"{name}.tex") for _ in range(2))


def _bibtex(bibtexu: str, work: Path, name: str) -> None:
    _launch([bibtexu, name], work)
    blg = work / f"{name}.blg"
    if not blg.is_file():
        raise RedlineFailed(f"bibtexu wrote no {blg.name} in {work}; it did not run.")
    summary = _BIBTEX_ERRORS.search(blg.read_text(encoding="utf-8", errors="replace"))
    if summary:
        raise RedlineFailed(
            f"bibtexu failed ({summary.group(1)}); see {blg}. "
            f"Kept: {work / f'{name}.tex'} and {work / f'{name}.log'}."
        )


def _bibliography_as_patched(work: Path) -> None:
    """bibtex cannot open a name with a space, such as Zotero's default "My Library.bib"."""
    rendered = work / config.BIB_FILE_PATH.name
    if rendered.is_file() and rendered.name != _BIB_FILE:
        shutil.copyfile(rendered, work / _BIB_FILE)


def redline(old_tex: Path, new_tex: Path, report: ChangeReport, out_dir: Path, stem: str) -> Path:
    """Works in `new_tex`'s directory. A LuaLaTeX failure is retried once with
    `--math-markup=whole`; a second raises `RedlineFailed` naming the files left behind.
    """
    latexdiff = programs.resolve_program("latexdiff")
    lualatex = programs.resolve_program("lualatex")
    bibtexu = programs.resolve_program("bibtexu")
    _refuse_missing(latexdiff=latexdiff, lualatex=lualatex, bibtexu=bibtexu)
    work, name = Path(new_tex).parent, f"{stem}.diff"
    diff_tex, diff_pdf = work / f"{name}.tex", work / f"{name}.pdf"
    # The stem is the caller's; a `..` would escape the work directory.
    if not config.resolves_inside(diff_tex, work):
        raise ValueError(f"{stem!r} is not a file name: it would write {diff_tex.resolve()}")
    _bibliography_as_patched(work)
    for math in ("coarse", "whole"):
        _write_diff(latexdiff, math, Path(old_tex), Path(new_tex), diff_tex, report)
        if _compile(lualatex, bibtexu, work, name):
            break
    else:
        raise RedlineFailed(
            "The redline did not compile, with --math-markup=coarse or whole. "
            f"Kept: {diff_tex} and {work / f'{name}.log'}."
        )
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for built in (diff_tex, diff_pdf):
        if built.parent.resolve() != out_dir.resolve():
            shutil.copy2(built, out_dir / built.name)
    return out_dir / diff_pdf.name
