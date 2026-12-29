import subprocess

import pytest

from chitragupta.core.draft import render_output
from chitragupta.core.draft.render_output import _check_blocks
from tests.conftest import (
    content_draft,
    lualatex_available,
    pandoc_available,
    pdftotext_available,
    reported,
)

BLOCK = (
    "::: {.check}\n**Check yourself.** Which is the twin?\n\n"
    "(a) A.\n\n(b) B.\n\n*Answer: (b).* B closes both arrows.\n:::\n"
)
DRAFT = "## Twins\n\nBoth arrows are automated.\n\n" + BLOCK


def test_a_check_div_is_found():
    assert _check_blocks.has_check_block(DRAFT)


def test_the_bare_class_form_is_found():
    assert _check_blocks.has_check_block("::: check\nQ?\n:::\n")


def test_a_div_with_more_classes_is_found():
    assert _check_blocks.has_check_block("::: {.check .wide}\nQ?\n:::\n")


def test_text_without_a_check_div_is_not_found():
    assert not _check_blocks.has_check_block("::: {.note}\nQ\n:::\n\nchecked ::: check\n")


def test_a_check_div_inside_a_code_fence_is_not_found():
    assert not _check_blocks.has_check_block("```markdown\n::: {.check}\nQ\n:::\n```\n")


def test_trailing_colons_on_the_opening_line_are_found():
    assert _check_blocks.has_check_block("::: {.check} :::\nQ?\n:::\n")


@pytest.mark.parametrize("fmt", ["pdf", "tex", "latex"])
def test_a_standalone_latex_render_gets_the_filter_and_the_header(tmp_path, fmt):
    assert _check_blocks.pandoc_args(fmt, False, True, tmp_path) == [
        "--lua-filter",
        str(_check_blocks.FILTER),
        "--include-in-header",
        str(_check_blocks.path()),
    ]


def test_no_block_gets_nothing(tmp_path):
    assert _check_blocks.pandoc_args("pdf", False, False, tmp_path) == []


def test_a_non_latex_writer_gets_nothing(tmp_path):
    assert _check_blocks.pandoc_args("html", False, True, tmp_path) == []
    assert not (tmp_path / "chitragupta-check.tex").exists()


def test_a_fragment_with_a_block_gets_the_filter_and_a_copy_beside_it(tmp_path, emitted):
    assert _check_blocks.pandoc_args("tex", True, True, tmp_path / "out") == [
        "--lua-filter",
        str(_check_blocks.FILTER),
    ]
    copied = tmp_path / "out" / "chitragupta-check.tex"
    assert copied.read_text() == _check_blocks.path().read_text()
    assert "\\input{chitragupta-check}" in reported(emitted, "note")


def test_a_fragment_without_a_block_gets_no_copy(tmp_path):
    assert _check_blocks.pandoc_args("tex", True, False, tmp_path) == []
    assert not (tmp_path / "chitragupta-check.tex").exists()


def test_the_box_definition_loads_tcolorbox_and_breaks():
    text = _check_blocks.path().read_text()
    assert "\\@ifpackageloaded{tcolorbox}{}{\\usepackage{tcolorbox}}" in text
    assert "\\tcbuselibrary{breakable,skins}" in text
    assert "[most]" not in text
    assert "\\newtcolorbox{checkbox}" in text
    assert "breakable" in text


def test_the_box_takes_the_figure_accent_through_one_macro():
    text = _check_blocks.path().read_text()
    assert "\\providecolor{cgAccent}{HTML}{D55E00}" in text
    assert "\\providecommand{\\cgcheckcolors}" in text
    assert "colframe=cgCheckLine" in text
    assert "colback=cgCheckFill" in text


def _pandoc(tmp_path, to):
    source = tmp_path / "d.md"
    source.write_text(DRAFT, encoding="utf-8")
    cmd = ["pandoc", str(source), "-t", to, "--lua-filter", str(_check_blocks.FILTER)]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_the_filter_boxes_latex(tmp_path):
    latex = _pandoc(tmp_path, "latex")
    assert "\\begin{checkbox}" in latex
    assert "\\end{checkbox}" in latex
    assert latex.index("\\begin{checkbox}") < latex.index("Check yourself")


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_the_filter_leaves_html_alone(tmp_path):
    html = _pandoc(tmp_path, "html")
    assert '<div class="check">' in html
    assert "checkbox" not in html


def _page_text(pdf, page):
    cmd = ["pdftotext", "-f", str(page), "-l", str(page), str(pdf), "-"]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


@pytest.mark.slow
@pytest.mark.skipif(
    not (pandoc_available and lualatex_available and pdftotext_available),
    reason="pandoc/lualatex/poppler not installed",
)
def test_a_long_block_compiles_and_breaks_across_pages(isolated_config):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    long_block = BLOCK.replace("B closes both arrows.", "B closes both arrows. " * 400 + "SENTINEL")
    draft.write_text(
        "## Twins\n\nText.\n\n" + long_block + "\nAFTERBOX follows.\n", encoding="utf-8"
    )
    out = render_output.render(render_output.RenderRequest(str(draft), output_format="pdf"))
    info = subprocess.run(["pdfinfo", str(out)], capture_output=True, text=True, check=True)
    pages = int(
        next(line for line in info.stdout.splitlines() if line.startswith("Pages:")).split()[1]
    )
    assert "Check yourself." in _page_text(out, 1)
    later = "".join(_page_text(out, page) for page in range(2, pages + 1))
    assert "SENTINEL" in later
    assert "AFTERBOX" in later
    assert ":::" not in _page_text(out, 1) + later


@pytest.mark.slow
@pytest.mark.skipif(
    not (pandoc_available and lualatex_available),
    reason="pandoc/lualatex not installed",
)
def test_a_preamble_that_already_loads_tcolorbox_compiles(tmp_path):
    doc = tmp_path / "book.tex"
    doc.write_text(
        "\\documentclass{article}\n\\usepackage[most]{tcolorbox}\n"
        f"\\input{{{_check_blocks.path().with_suffix('')}}}\n"
        "\\begin{document}\n\\begin{checkbox}Q?\\end{checkbox}\n\\end{document}\n",
        encoding="utf-8",
    )
    cmd = ["lualatex", "-interaction=nonstopmode", "-halt-on-error", doc.name]
    done = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-2000:]


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_standalone_tex_render_boxes_the_block(isolated_config):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    draft.write_text(DRAFT, encoding="utf-8")
    tex = render_output.render(
        render_output.RenderRequest(str(draft), output_format="tex")
    ).read_text(encoding="utf-8")
    assert "\\newtcolorbox{checkbox}" in tex
    assert tex.index("\\newtcolorbox{checkbox}") < tex.index("\\begin{document}")
    assert "\\begin{checkbox}" in tex


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_fragment_render_boxes_the_block_and_copies_the_definition(isolated_config, emitted):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    draft.write_text(DRAFT, encoding="utf-8")
    out = render_output.render(
        render_output.RenderRequest(str(draft), output_format="tex", fragment=True)
    )
    assert "\\begin{checkbox}" in out.read_text(encoding="utf-8")
    assert (out.parent / "chitragupta-check.tex").exists()
    assert "[check]" in reported(emitted, "note")


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_a_draft_without_a_block_gets_no_box(isolated_config):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    draft.write_text("## Twins\n\nText.\n", encoding="utf-8")
    tex = render_output.render(
        render_output.RenderRequest(str(draft), output_format="tex")
    ).read_text(encoding="utf-8")
    assert "tcolorbox" not in tex


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
@pytest.mark.parametrize(
    "opening", ["::: {.check}", "::: check", "::: {.check} :::", ":::: {#q1 .check}"]
)
def test_every_form_found_is_boxed_with_its_definition(isolated_config, opening):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    closing = ":" * len(opening.split()[0])
    draft.write_text(f"## Twins\n\nText.\n\n{opening}\nQ?\n{closing}\n", encoding="utf-8")
    tex = render_output.render(
        render_output.RenderRequest(str(draft), output_format="tex")
    ).read_text(encoding="utf-8")
    assert "\\begin{checkbox}" in tex
    assert "\\newtcolorbox{checkbox}" in tex


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
@pytest.mark.parametrize(
    "block", ['<div class="check">\nQ?\n</div>', '::: {class="check"}\nQ?\n:::']
)
def test_a_form_not_found_is_left_unboxed_rather_than_undefined(isolated_config, block):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    draft.write_text(f"## Twins\n\nText.\n\n{block}\n", encoding="utf-8")
    tex = render_output.render(
        render_output.RenderRequest(str(draft), output_format="tex")
    ).read_text(encoding="utf-8")
    assert "checkbox" not in tex
    assert "Q?" in tex
