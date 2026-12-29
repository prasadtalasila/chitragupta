from pathlib import Path
from types import SimpleNamespace

import pytest

from chitragupta.core import pdf_fonts
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render_output import _unicode
from tests.conftest import content_draft, lualatex_available, pandoc_available

_PER_LINE = 40


def test_the_required_fonts_are_the_three_the_preamble_sets():
    assert pdf_fonts.REQUIRED_FONTS == (
        pdf_fonts.MAIN_FONT, pdf_fonts.MATH_FONT, pdf_fonts.MONO_FONT,
    )  # fmt: skip


def test_font_installed_reads_the_message_not_the_exit_status(monkeypatch):
    def fake_run(cmd, **kwargs):
        name = cmd[1].removeprefix("--find=")
        found = name == "STIX Two Text"
        message = f'Font "{name}" found!' if found else f'Cannot find "{name}" in index.'
        return SimpleNamespace(returncode=0, stdout="", stderr=message)

    monkeypatch.setattr(pdf_fonts.programs, "resolve_program", lambda b: f"/usr/bin/{b}")
    monkeypatch.setattr(pdf_fonts.subprocess, "run", fake_run)
    assert pdf_fonts.font_installed("STIX Two Text") is True
    assert pdf_fonts.font_installed("Noto Serif") is False


def test_font_installed_without_a_loader_to_ask_says_nothing(monkeypatch):
    monkeypatch.setattr(pdf_fonts.programs, "resolve_program", lambda b: None)
    assert pdf_fonts.font_installed("STIX Two Text") is None


def test_the_chain_names_every_family_once_in_order():
    families = pdf_fonts.all_families()
    assert families[:3] == ("STIX Two Text", "STIX Two Math", "Latin Modern Mono")
    assert len(families) == len(set(families))
    assert families[-2:] == ("Unifont", "Unifont Upper")


def test_family_strips_the_feature_list():
    assert pdf_fonts.family("Noto Serif CJK SC:mode=harf") == "Noto Serif CJK SC"


def test_the_shipped_header_carries_the_generated_font_block():
    from chitragupta.core import config

    header = config.shipped("assets", "latex", "chitragupta-lualatex.tex").read_text(
        encoding="utf-8"
    )
    block = header.split("% BEGIN chitragupta fonts\n", 1)[1].split("% END chitragupta fonts\n", 1)[
        0
    ]
    assert block == pdf_fonts.latex_fonts()


def test_the_shipped_header_names_the_code_it_describes():
    from chitragupta.core import config
    from chitragupta.core.draft import render

    header = config.shipped("assets", "latex", "chitragupta-lualatex.tex").read_text(
        encoding="utf-8"
    )
    named = [
        ("chitragupta/core/draft/render.py", " has one message shape", render.__file__),
        ("chitragupta/core/pdf_fonts.py", "'s\n% latex_fonts();", pdf_fonts.__file__),
        ("tests/core/draft/test_render_output_fonts.py", " fails if", __file__),
    ]
    for path, after, module in named:
        assert path + after in header
        assert Path(module).as_posix().endswith(path)
    assert render._UNICODE_ERROR_RE.search("Missing character: There is no X (U+0058)")


def test_the_font_block_names_the_whole_chain():
    block = pdf_fonts.latex_fonts()
    assert f"\\setmainfont{{{pdf_fonts.MAIN_FONT}}}" in block
    for spec in pdf_fonts.FONT_FALLBACKS:
        assert f'"{spec}"' in block


@pytest.mark.slow
@pytest.mark.skipif(
    not (pandoc_available and lualatex_available), reason="pandoc/lualatex not installed"
)
def test_every_character_the_sty_prints_under_pdflatex_prints_under_lualatex(isolated_config):
    chars = sorted(_unicode.mapped_characters())
    assert len(chars) == 1909
    lines = [" ".join(chars[i : i + _PER_LINE]) for i in range(0, len(chars), _PER_LINE)]
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    draft.write_text("# Every mapped character\n\n" + "\n\n".join(lines) + "\n", encoding="utf-8")

    assert render_output.render(
        render_output.RenderRequest(str(draft), output_format="pdf")
    ).exists()
