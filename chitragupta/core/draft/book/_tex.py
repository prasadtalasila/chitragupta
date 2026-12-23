r"""`book.tex`'s text, from the outline and what the earlier steps found. Nothing here reads or
writes a file.
"""

import re
from dataclasses import dataclass, field

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.book import _labels
from chitragupta.core.draft.book._plan import Entry, Part, Plan
from chitragupta.core.draft.latex_escape import escape_latex
from chitragupta.core.draft.render_output._chapter_number import unnumbered_part
from chitragupta.core.draft.spec import _matter
from chitragupta.core.page import BOOK

_FIGURE = re.compile(r"\\begin\{figure\}.*?\\caption", re.DOTALL)
_TABLE = re.compile(r"\\begin\{longtable\}.*?\\caption", re.DOTALL)
_CITATION = re.compile(r"\\(?:no)?[Cc]ite(?!style)[A-Za-z]*\*?\s*[\[{]")
_LIST = (
    "\\cleardoublepage\\phantomsection\\addcontentsline{{toc}}{{chapter}}{{\\{name}}}\\{command}"
)


@dataclass
class Found:
    libraries: set[str] = field(default_factory=set)
    includes: set[str] = field(default_factory=set)
    index: bool = False
    preamble: bool = False
    copyright: bool = False
    pages: set[str] = field(default_factory=set)
    figures: bool = False
    tables: bool = False
    citations: bool = False


def has_captioned_figure(text: str) -> bool:
    return _FIGURE.search(text) is not None


def has_captioned_table(text: str) -> bool:
    return _TABLE.search(text) is not None


def has_citation(text: str) -> bool:
    return _CITATION.search(citation_gate._blank_code(text, latex=True)) is not None


def _when(wanted: bool, *lines: str) -> list[str]:
    return list(lines) if wanted else []


def preamble(plan: Plan, author: str, build_line: str, found: Found) -> list[str]:
    documentclass, geometry = BOOK.preamble.splitlines()
    return [
        documentclass,
        "\\usepackage{amsmath}",
        "\\usepackage{fontspec}\\usepackage{unicode-math}",
        *_when("unicode" in found.includes, "\\input{chitragupta-lualatex}"),
        geometry,
        "\\usepackage{longtable,booktabs,array,calc}",
        "\\setlength{\\LTcapwidth}{\\textwidth}",
        "\\usepackage{graphicx}",
        *_when(bool(found.libraries) or "floats" in found.includes, "\\usepackage{tikz}"),
        *_when(
            bool(found.libraries), "\\usetikzlibrary{" + ",".join(sorted(found.libraries)) + "}"
        ),
        *_when("floats" in found.includes, "\\input{chitragupta-floats}"),
        *_when("check" in found.includes, "\\input{chitragupta-check}"),
        *_when(found.index, "\\usepackage{imakeidx}", "\\makeindex[noautomatic,intoc]"),
        "\\usepackage[hidelinks]{hyperref}",
        "\\usepackage{zref-abspage,zref-user}",
        "\\usepackage{cleveref}",
        "\\usepackage{fvextra}",
        "\\DefineVerbatimEnvironment{verbatim}{Verbatim}{breaklines}",
        "\\usepackage[numbers,sort&compress]{natbib}",
        "\\setcounter{secnumdepth}{2}",
        "\\setcounter{tocdepth}{1}",
        "\\providecommand{\\tightlist}{%",
        "  \\setlength{\\itemsep}{0pt}\\setlength{\\parskip}{0pt}}",
        f"\\newcommand{{\\BookTitle}}{{{escape_latex(plan.title)}}}",
        f"\\newcommand{{\\BookAuthor}}{{{escape_latex(author)}}}",
        f"\\newcommand{{\\BuildLine}}{{{build_line}}}",
        "\\title{\\BookTitle}",
        "\\author{\\BookAuthor}",
        "\\date{}",
        *_when(found.preamble, "\\input{preamble}"),
    ]


def _generated(entry: Entry, found: Found) -> list[str]:
    printed = {
        "glossary": "\\input{glossary}",
        "symbols": "\\input{notation}",
        "solutions": "\\input{solutions}",
    }
    if entry.id in printed:
        return _when(entry.id in found.pages, printed[entry.id])
    if entry.id == "figures":
        return _when(found.figures, _LIST.format(name="listfigurename", command="listoffigures"))
    if entry.id == "tables":
        return _when(found.tables, _LIST.format(name="listtablename", command="listoftables"))
    return []


def _entry(entry: Entry, found: Found) -> list[str]:
    if entry.generated:
        return _generated(entry, found)
    return [f"\\input{{{entry.unit}}}", f"\\clearpage\\zlabel{{{_labels.END}{entry.unit}}}"]


def _entries(part: Part, found: Found) -> list[str]:
    return [line for entry in part.entries for line in _entry(entry, found)]


def _main(plan: Plan, found: Found) -> list[str]:
    lines: list[str] = []
    for part in plan.parts:
        if part.matter is None:
            title = escape_latex(unnumbered_part(part.title))
            lines += [f"\\part{{{title}}}\\label{{{part.id}}}", *_entries(part, found)]
    return lines


def _matter_lines(plan: Plan, found: Found, which: str) -> list[str]:
    return [line for part in plan.parts if part.matter == which for line in _entries(part, found)]


def _back(plan: Plan, found: Found) -> list[str]:
    if any(part.matter == _matter.BACK for part in plan.parts):
        return _matter_lines(plan, found, _matter.BACK)
    placed = {entry.id for part in plan.parts for entry in part.entries}
    return [
        f"\\input{{{name}}}"
        for name, page in (("glossary", "glossary"), ("notation", "symbols"))
        if page in found.pages and page not in placed
    ]


def body(plan: Plan, found: Found) -> list[str]:
    appendices = any(part.matter == _matter.APPENDICES for part in plan.parts)
    return [
        "\\begin{document}",
        "\\frontmatter",
        "\\maketitle",
        *_when(found.copyright, "\\input{copyright}"),
        "\\tableofcontents",
        *_matter_lines(plan, found, _matter.FRONT),
        "\\mainmatter",
        *_main(plan, found),
        *_when(appendices, "\\appendix\\crefalias{chapter}{appendix}"),
        *_matter_lines(plan, found, _matter.APPENDICES),
        "\\backmatter",
        *_back(plan, found),
        *_when(
            found.citations,
            "\\bibliographystyle{IEEEtran}",
            "\\addcontentsline{toc}{chapter}{Bibliography}",
            "\\bibliography{bibliography}",
        ),
        *_when(found.index and plan.has_index, "\\printindex"),
        "\\end{document}",
    ]
