import subprocess

import pytest

from chitragupta.core.draft.render_output import RenderRequest
from chitragupta.core.draft.render_output._request import Prepared
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render_output import _floats, _unicode
from tests.conftest import reported
from tests.conftest import content_draft, lualatex_available, pandoc_available, pdftotext_available
from tests.kits.draft import pdf_text


class TestMappedCharacters:
    def test_reads_the_shipped_sty(self):
        assert {"𝑡", "₂", "≤", "ℎ"} <= _unicode.mapped_characters()

    def test_ascii_is_never_mapped(self):
        assert not _unicode.needs_sty("Plain ASCII, R2 and H2O.")

    def test_a_mapped_character_is_noticed(self):
        assert _unicode.needs_sty("the 𝑡 statistic")

    def test_the_check_reads_the_text_after_nfc(self):
        assert "Ω" not in _unicode.mapped_characters()
        assert _unicode.needs_sty("10 kΩ")


class TestPreambleFiles:
    def test_a_pdf_never_loads_the_sty(self, tmp_path):
        out = tmp_path / "out"
        assert _unicode.preamble_files("CO₂", "pdf", False, tmp_path, out) == []
        assert not out.exists()

    def test_a_draft_without_one_gets_nothing(self, tmp_path):
        assert _unicode.preamble_files("CO2", "pdf", False, tmp_path, tmp_path / "out") == []

    @pytest.mark.parametrize("fmt", ["html", "docx", "md"])
    def test_a_format_that_is_not_latex_gets_nothing(self, tmp_path, fmt):
        assert _unicode.preamble_files("CO₂", fmt, False, tmp_path, tmp_path / "out") == []

    def test_a_tex_output_gets_the_sty_beside_it(self, tmp_path):
        out = tmp_path / "out"
        out.mkdir()
        files = _unicode.preamble_files("CO₂", "tex", False, tmp_path, out)
        assert (out / "chitragupta-unicode.sty").read_bytes() == _unicode.sty_path().read_bytes()
        assert len(files) == 1

    def test_a_fragment_gets_the_sty_and_a_notice_but_no_preamble(self, tmp_path, emitted):
        out = tmp_path / "out"
        out.mkdir()
        assert _unicode.preamble_files("CO₂", "tex", True, tmp_path, out) == []
        assert (out / "chitragupta-unicode.sty").is_file()
        err = reported(emitted, "note")
        assert err.startswith("[unicode] ")
        assert "\\usepackage{chitragupta-unicode}" in err

    def test_a_fragment_also_gets_the_lualatex_font_header(self, tmp_path, emitted):
        out = tmp_path / "out"
        out.mkdir()
        assert _unicode.preamble_files("CO₂", "tex", True, tmp_path, out) == []
        header = out / "chitragupta-lualatex.tex"
        assert header.read_bytes() == _unicode.font_header_path().read_bytes()
        err = reported(emitted, "note")
        assert "\\input{chitragupta-lualatex}" in err
        assert err.index("lualatex") < err.index("pdflatex")

    def test_a_fragment_without_a_mapped_character_is_silent(self, tmp_path, emitted):
        out = tmp_path / "out"
        out.mkdir()
        assert _unicode.preamble_files("CO2", "tex", True, tmp_path, out) == []
        assert reported(emitted, "note") == ""
        assert not (out / "chitragupta-unicode.sty").exists()

    def test_the_project_s_own_extra_file_comes_last_behind_the_shim(
        self, isolated_config, tmp_path
    ):
        extra = isolated_config.CONTENT_DIR / "unicode-extra.tex"
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text("\\DeclareUnicodeCharacter{2603}{*}\n", encoding="utf-8")
        out = tmp_path / "out"
        out.mkdir()
        files = _unicode.preamble_files("CO₂ ☃", "tex", False, tmp_path, out)
        assert len(files) == 2
        header = files[-1].read_text(encoding="utf-8")
        assert header.startswith("\\ifdefined\\DeclareUnicodeCharacter\\else")
        assert header.endswith("\\DeclareUnicodeCharacter{2603}{*}\n")
        assert extra.read_text(encoding="utf-8") == "\\DeclareUnicodeCharacter{2603}{*}\n"
        assert len(_unicode.preamble_files("☃", "pdf", False, tmp_path, out)) == 1


@pytest.mark.slow
@pytest.mark.skipif(
    not (pandoc_available and lualatex_available and pdftotext_available),
    reason="pandoc/lualatex/pdftotext not installed",
)
class TestRenderReal:
    _DRAFT = (
        "# CO₂ budget for 𝑡\n\n"  # Review Focus 1: a heading goes into PDF bookmarks
        "Phase Ⅳ, step ①, R², 5 µm, ½, the 𝑡 statistic, Planck ℎ, $α ≤ β$, café.\n\n"
        "Inline `x ≤ y`.\n\n"  # Review Focus 2: code
        "```python\nα = 1  # ≤\n```\n"
    )

    def test_948_s_characters_render_to_pdf_as_written(self, isolated_config):
        isolated_config.BIB_FILE_PATH.write_text("")
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text(self._DRAFT, encoding="utf-8")
        text = pdf_text(
            render_output.render(render_output.RenderRequest(str(draft), output_format="pdf"))
        )
        assert "CO₂ budget" in text
        assert "R², 5 µm, ½, the 𝑡 statistic" in text

    def test_996_s_probe_renders_every_character_as_written(self, isolated_config):
        isolated_config.BIB_FILE_PATH.write_text("")
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("CO₂ 𝑡 ℝ ≤ α 𝒶, తెలుగు, 王小明.\n", encoding="utf-8")
        text = pdf_text(
            render_output.render(render_output.RenderRequest(str(draft), output_format="pdf"))
        )
        assert "CO₂ 𝑡 ℝ ≤ α 𝒶, తెలుగు, 王小明." in text

    def test_a_character_no_font_has_fails_naming_itself(self, isolated_config):
        isolated_config.BIB_FILE_PATH.write_text("")
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("A gap \U0002fffd here.\n", encoding="utf-8")
        with pytest.raises(subprocess.CalledProcessError) as exc:
            render_output.render(render_output.RenderRequest(str(draft), output_format="pdf"))
        assert "Missing character: There is no \U0002fffd (U+2FFFD)" in exc.value.stderr
        assert not (isolated_config.RENDERED_DIR / "draft.pdf").exists()

    def test_the_overlay_prints_a_character_under_lualatex(self, isolated_config):
        isolated_config.BIB_FILE_PATH.write_text("")
        extra = isolated_config.CONTENT_DIR / "unicode-extra.tex"
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text("\\DeclareUnicodeCharacter{2FFFD}{[gap]}\n", encoding="utf-8")
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("A gap \U0002fffd here.\n", encoding="utf-8")
        text = pdf_text(
            render_output.render(render_output.RenderRequest(str(draft), output_format="pdf"))
        )
        assert "A gap [gap] here." in text

    def test_a_tex_render_loads_the_sty_it_ships_beside_itself(self, isolated_config):
        isolated_config.BIB_FILE_PATH.write_text("")
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("CO₂\n", encoding="utf-8")
        out = render_output.render(render_output.RenderRequest(str(draft), output_format="tex"))
        assert "\\usepackage{chitragupta-unicode}" in out.read_text(encoding="utf-8")
        assert (out.parent / "chitragupta-unicode.sty").is_file()


@pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
def test_an_html_render_keeps_every_character_as_written(isolated_config):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "draft.md")
    draft.write_text("R² H₂O 5 µm 𝑡 Ⅳ ①\n", encoding="utf-8")
    html = render_output.render(
        render_output.RenderRequest(str(draft), output_format="html")
    ).read_text(encoding="utf-8")
    assert "R² H₂O 5 µm 𝑡 Ⅳ ①" in html


def test_each_preamble_file_becomes_an_include_in_header(tmp_path):
    header, extra = tmp_path / "header.tex", tmp_path / "unicode-extra.tex"
    cmd, _ = render_output._pandoc_command(
        RenderRequest("in.md", "tex"),
        Prepared(
            *(tmp_path / name for name in ("in.md", "out.tex", "in.md", "bib.bib", "ieee.csl")),
            preamble_files=[header, extra],
        ),
    )
    flagged = [cmd[i + 1] for i, arg in enumerate(cmd) if arg == "--include-in-header"]
    assert flagged == [str(header), str(extra), str(_floats.path())]
