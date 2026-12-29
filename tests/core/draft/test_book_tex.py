import pytest

from chitragupta.core.draft.book import _tex
from chitragupta.core.draft.book._plan import read_plan
from chitragupta.core.page import BOOK
from tests.core.draft import book_kit
from tests.kits.book import make_spec_book

BUILT = "Built 2026-12-17 \\textperiodcentered{} outline abc \\textperiodcentered{} chitragupta 9"


@pytest.fixture
def plan(isolated_config):
    return read_plan(make_spec_book(isolated_config, book_kit.OUTLINE))


def _document(plan, found=None, author="A. Author"):
    found = found or _tex.Found()
    return "\n".join([*_tex.preamble(plan, author, BUILT, found), "", *_tex.body(plan, found)])


def test_the_book_page_is_the_one_the_pages_module_records(plan):
    text = _document(plan)
    for line in BOOK.preamble.splitlines():
        assert line in text.splitlines()


def test_the_title_and_the_author_are_escaped_macros_the_title_and_copyright_pages_use(plan):
    text = _document(plan, author="A & B")
    assert "\\newcommand{\\BookTitle}{Composable Twins}" in text
    assert "\\newcommand{\\BookAuthor}{A \\& B}" in text
    assert f"\\newcommand{{\\BuildLine}}{{{BUILT}}}" in text
    assert "\\title{\\BookTitle}\n\\author{\\BookAuthor}\n\\date{}" in text


def test_a_book_with_nothing_optional_loads_only_the_always_packages(plan):
    text = _document(plan)
    for absent in ("tikz", "chitragupta-", "imakeidx", "\\input{preamble}", "\\input{copyright}"):
        assert absent not in text
    for present in ("zref-abspage,zref-user", "natbib", "\\setcounter{tocdepth}{1}"):
        assert present in text


def test_what_the_fragments_printed_decides_the_optional_lines_and_their_order(plan):
    found = _tex.Found(
        libraries={"positioning", "fit"},
        includes={"unicode", "floats", "check"},
        index=True,
        preamble=True,
        copyright=True,
    )
    lines = _document(plan, found).splitlines()
    order = [
        "\\input{chitragupta-lualatex}",
        "\\usepackage[a4paper,margin=80pt]{geometry}",
        "\\usepackage{tikz}",
        "\\usetikzlibrary{fit,positioning}",
        "\\input{chitragupta-floats}",
        "\\input{chitragupta-check}",
        "\\usepackage{imakeidx}",
        "\\makeindex[noautomatic,intoc]",
        "\\usepackage[hidelinks]{hyperref}",
        "\\input{preamble}",
        "\\begin{document}",
        "\\maketitle",
        "\\input{copyright}",
        "\\tableofcontents",
    ]
    assert [lines.index(each) for each in order] == sorted(lines.index(each) for each in order)


def test_a_figure_with_no_library_still_loads_tikz_and_never_an_empty_library_list(plan):
    text = _document(plan, _tex.Found(includes={"floats"}))
    assert "\\usepackage{tikz}" in text and "\\usetikzlibrary" not in text


def test_the_outline_decides_where_every_entry_goes(plan):
    found = _tex.Found(
        pages={"glossary", "symbols"}, figures=True, tables=True, index=True, citations=True
    )
    lines = _document(plan, found).splitlines()
    body = lines[lines.index("\\begin{document}") :]
    expected = [
        "\\frontmatter",
        "\\input{preface}",
        "\\mainmatter",
        "\\part{Foundations}\\label{part-i}",
        "\\input{ch-cost}",
        "\\input{ch-what}",
        "\\input{sec-one}",
        "\\appendix\\crefalias{chapter}{appendix}",
        "\\input{app-install}",
        "\\backmatter",
        "\\input{glossary}",
        "\\input{notation}",
        "\\cleardoublepage\\phantomsection\\addcontentsline{toc}{chapter}{\\listfigurename}\\listoffigures",
        "\\cleardoublepage\\phantomsection\\addcontentsline{toc}{chapter}{\\listtablename}\\listoftables",
        "\\bibliographystyle{IEEEtran}",
        "\\bibliography{bibliography}",
        "\\printindex",
        "\\end{document}",
    ]
    assert [line for line in body if line in expected] == expected


def test_each_unit_is_followed_by_the_marker_that_ends_its_page_range(plan):
    text = _document(plan)
    assert "\\input{ch-cost}\n\\clearpage\\zlabel{cg-end-ch-cost}\n\\input{ch-what}" in text
    assert "\\zlabel{cg-end-sec-one}" in text and "ch-one}" not in text.replace("sec-one", "")


def test_a_generated_page_with_nothing_to_show_is_left_out_and_nothing_said(plan):
    text = _document(plan)
    for absent in ("glossary", "notation", "listoffigures", "listoftables", "printindex"):
        assert absent not in text


def test_an_outline_with_no_reserved_part_prints_the_two_old_pages_under_backmatter(
    isolated_config,
):
    text = "# Old\n\n- solutions: none\n\n## Part {#p}\n\n### One {#ch-1}\n"
    old = read_plan(make_spec_book(isolated_config, text))
    found = _tex.Found(pages={"glossary", "symbols"}, citations=True)
    lines = _document(old, found).splitlines()
    assert lines[
        lines.index("\\backmatter") + 1 : lines.index("\\bibliographystyle{IEEEtran}")
    ] == [
        "\\input{glossary}",
        "\\input{notation}",
    ]
    assert "\\appendix" not in "\n".join(lines)


def test_an_unreserved_part_is_a_part_and_a_reserved_one_prints_no_part_page(plan):
    text = _document(plan)
    assert text.count("\\part{") == 1 and "\\part{Front" not in text


def test_a_figure_or_a_table_needs_its_caption_to_earn_a_list():
    figure = "\\begin{figure}\n\\includegraphics{x}\n\\caption{Cap}\n\\end{figure}"
    table = "\\begin{longtable}[]{@{}l@{}}\n\\caption{Cap}\\tabularnewline\n\\end{longtable}"
    assert _tex.has_captioned_figure(figure) and not _tex.has_captioned_figure(table)
    assert _tex.has_captioned_table(table) and not _tex.has_captioned_table(figure)
    assert not _tex.has_captioned_figure("\\begin{figure}\nx\n\\end{figure}")


FRONT_GLOSSARY = """# Book

- solutions: none

## Front matter {#front}

### Glossary {#glossary}

## Part {#p}

### One {#ch-1}
"""


def test_a_page_the_front_matter_prints_is_not_printed_again_with_no_back_matter(isolated_config):
    plan = read_plan(make_spec_book(isolated_config, FRONT_GLOSSARY))
    lines = _document(plan, _tex.Found(pages={"glossary", "symbols"})).splitlines()
    assert lines.count("\\input{glossary}") == 1
    assert lines.index("\\input{glossary}") < lines.index("\\mainmatter")
    assert lines.index("\\input{notation}") > lines.index("\\backmatter")


def test_a_book_that_cites_nothing_prints_no_bibliography(plan):
    assert "ibliography" not in _document(plan)


def test_a_citation_counts_only_where_latex_would_read_it():
    assert _tex.has_citation("Text \\citep{smith_example_2024}.")
    assert _tex.has_citation("\\citet*[p.~3]{smith_example_2024}")
    assert _tex.has_citation("\\nocite{*}")
    assert not _tex.has_citation("\\texttt{@property} and \\cite as a word")
    assert not _tex.has_citation("\\citestyle{nature}")
    assert not _tex.has_citation("% \\citep{smith_example_2024}\n")
    assert not _tex.has_citation(
        "\\begin{verbatim}\n\\citep{smith_example_2024}\n\\end{verbatim}\n"
    )
