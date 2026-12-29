import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core import page, pdf_fonts, tex_engine
from chitragupta.core.figure import _look
from tests.conftest import needs_poppler, needs_tikz, lualatex_available
from tests.kits.figure import FakeTeX, FIGURE_CHECK_FIXTURES as FIXTURES

NARROW = (FIXTURES / "narrow.tex").read_text(encoding="utf-8")
WIDE = (FIXTURES / "wide.tex").read_text(encoding="utf-8")
_PIPELINE = config.shipped("assets", "tikz", "pipeline.tex").read_text(encoding="utf-8")
SHADOWED = _PIPELINE[: re.search(r"^\\usetikzlibrary\{[^}]*\}%\n", _PIPELINE, re.M).end()] + (
    "\\begin{tikzpicture}[cg]\n"
    "  \\node[cgbox] (a) {alpha};\n"
    "  \\node[cgkey, right=of a] (b) {beta};\n"
    "  \\draw[cgedge] (a) -- (b);\n"
    "\\end{tikzpicture}%\n"
)


@pytest.fixture
def fake(fake_tex):
    return fake_tex


@pytest.fixture
def flow(look_flow):
    return look_flow


def rendered(*parts: str) -> Path:
    return config.RENDERED_DIR.joinpath(*parts)


class TestDocument:
    def test_it_sets_the_figure_as_the_pdf_render_does(self):
        doc = _look.document(NARROW)
        assert doc.startswith("\\documentclass[12pt,a4paper]{article}\n")
        assert "\\usepackage[margin=1in]{geometry}" in doc
        assert pdf_fonts.latex_fonts() in doc
        assert "\\usetikzlibrary{positioning}" in doc.split("\\begin{document}")[0]

    def test_the_figure_is_set_in_a_box_whose_size_is_printed(self):
        doc = _look.document(NARROW)
        body = doc.split("\\begin{document}")[1]
        assert "\\setbox\\cgfigbox=\\hbox{%\n" + NARROW in body
        assert "\\typeout{CGLOOK" in body and "\\pagewidth=" in body

    def test_the_hairline_is_drawn_only_past_the_text_width(self):
        assert "\\ifdim\\wd\\cgfigbox>\\textwidth" in _look.document(NARROW)

    def test_a_book_figure_is_set_on_the_book_page(self):
        doc = _look.document(NARROW, page.BOOK)
        assert doc.startswith(page.BOOK.preamble)
        assert "article" not in doc.split("\\begin{document}")[0]

    def test_the_page_is_part_of_the_digest(self):
        assert _look.digest(NARROW, page.BOOK) != _look.digest(NARROW)


class TestLook:
    def test_it_writes_three_files_beside_the_mirrored_figure(self, fake, flow):
        result = _look.look(flow)
        assert result.action == "wrote"
        assert result.pdf == rendered("rag", "figures", "flow.look.pdf")
        assert result.png == rendered("rag", "figures", "flow.look.png")
        assert result.pdf.read_bytes() == b"%PDF-fake"
        assert result.png.is_file() and result.record.is_file()
        assert (result.width, result.height, result.text_width) == (431.0, 180.0, 452.9679)
        assert result.pixels == (1804, 758) and not result.past_text_width

    def test_pdftoppm_is_asked_for_300_dpi_and_one_page(self, fake, flow):
        _look.look(flow)
        [pdftoppm] = [cmd for cmd in fake.calls if cmd[0] == "pdftoppm"]
        assert pdftoppm == ["pdftoppm", "-r", "300", "-png", "-singlefile", "look.pdf", "look"]

    def test_a_figure_outside_the_drafts_lands_flat_in_rendered(self, fake, isolated_config):
        loose = config.CONTENT_DIR / "loose.tex"
        loose.parent.mkdir(parents=True)
        loose.write_text(NARROW, encoding="utf-8")
        assert _look.look(loose).png == rendered("loose.look.png")

    def test_a_named_directory_takes_every_file_and_the_mirror_none(self, fake, flow):
        scratch = config.CONTENT_DIR / "scratch-out" / "figures"
        result = _look.look(flow, scratch)
        assert {result.pdf, result.png, result.record} == {
            scratch / "flow.look.pdf",
            scratch / "flow.look.png",
            scratch / "flow.look.json",
        }
        assert not rendered("rag", "figures").exists()

    def test_a_named_directory_is_its_own_cache(self, fake, flow):
        scratch = config.CONTENT_DIR / "scratch-out" / "figures"
        _look.look(flow)
        assert _look.look(flow, scratch).action == "wrote"
        assert _look.look(flow, scratch).action == "current" and fake.compiles == 2

    def test_an_unchanged_figure_is_not_compiled_again(self, fake, flow):
        _look.look(flow)
        again = _look.look(flow)
        assert again.action == "current" and fake.compiles == 1
        assert (again.width, again.pixels) == (431.0, (1804, 758))

    @pytest.mark.parametrize("change", ["figure", "fonts", "dpi", "png"])
    def test_any_changed_input_or_missing_output_rebuilds(self, fake, flow, monkeypatch, change):
        first = _look.look(flow)
        if change == "figure":
            flow.write_text(NARROW.replace("Left", "Leftmost"), encoding="utf-8")
        elif change == "fonts":
            monkeypatch.setattr(_look.pdf_fonts, "latex_fonts", lambda: "\\setmainfont{X}\n")
        elif change == "dpi":
            monkeypatch.setattr(_look, "DPI", 150)
        else:
            first.png.unlink()
        assert _look.look(flow).action == "wrote" and fake.compiles == 2

    def test_an_unreadable_record_rebuilds(self, fake, flow):
        _look.look(flow).record.write_text("{not json", encoding="utf-8")
        assert _look.look(flow).action == "wrote"

    @pytest.mark.parametrize("record", ["[]", "{}", "missing-fields"])
    def test_a_record_of_the_wrong_shape_rebuilds(self, fake, flow, record):
        built = _look.look(flow)
        text = (
            json.dumps({"digest": _look.digest(NARROW)}) if record == "missing-fields" else record
        )
        built.record.write_text(text, encoding="utf-8")
        assert _look.look(flow).action == "wrote"

    def test_a_figure_past_the_text_width_says_so(self, monkeypatch, flow):
        monkeypatch.setattr(_look, "_run", FakeTeX(width=470.0))
        monkeypatch.setattr(_look.programs, "require_program", lambda name: name)
        result = _look.look(flow)
        assert result.past_text_width and result.width == 470.0

    def test_a_failed_compile_reports_and_removes_the_old_look(self, fake, flow, monkeypatch):
        old = _look.look(flow)
        flow.write_text(NARROW + "\\broken", encoding="utf-8")
        log = "This is LuaHBTeX\n! Undefined control sequence.\nl.12 \\broken\n"
        monkeypatch.setattr(_look, "_run", FakeTeX(failure=log))
        result = _look.look(flow)
        assert result.action == "failed" and result.detail == "! Undefined control sequence."
        assert not any(p.exists() for p in (old.pdf, old.png, old.record))

    @pytest.mark.parametrize("program", ["lualatex", "pdftoppm"])
    def test_a_launch_past_its_limit_fails_the_look(self, fake, flow, monkeypatch, program):
        def hangs(cmd, cwd=None, **kwargs):
            if Path(cmd[0]).name == program:
                raise subprocess.TimeoutExpired(cmd, tex_engine.FIGURE_TIMEOUT)
            return fake(cmd, cwd=cwd, **kwargs)

        monkeypatch.setattr(_look, "_run", hangs)
        result = _look.look(flow)
        assert result.action == "failed"
        assert result.detail.startswith(f"{program} did not finish in 300 seconds and was stopped")

    def test_each_launch_has_the_figure_limit_and_the_engine_environment(
        self, monkeypatch, tmp_path
    ):
        seen = []
        monkeypatch.setattr(
            tex_engine, "run", lambda program, args, **kwargs: seen.append((program, args, kwargs))
        )
        _look._run(["lualatex", "look.tex"], cwd=tmp_path)
        [(program, args, kwargs)] = seen
        assert (program, args, kwargs["cwd"]) == ("lualatex", ["look.tex"], tmp_path)
        assert kwargs["timeout"] == tex_engine.FIGURE_TIMEOUT and kwargs["env"]["openin_any"] == "r"

    def test_a_failed_rasterize_reports(self, fake, flow, monkeypatch):
        def no_png(cmd, cwd=None, **kwargs):
            if cmd[0] == "pdftoppm":
                return subprocess.CompletedProcess(cmd, 99, stdout="", stderr="Syntax Error\n")
            return fake(cmd, cwd=cwd, **kwargs)

        monkeypatch.setattr(_look, "_run", no_png)
        result = _look.look(flow)
        assert result.action == "failed" and result.detail == "pdftoppm: Syntax Error"

    def test_a_book_units_figure_is_looked_at_on_the_book(self, fake, flow, monkeypatch):
        spec_md = config.SPECS_DIR / "rag" / "spec.md"
        spec_md.parent.mkdir(parents=True)
        spec_md.write_text("# A book\n", encoding="utf-8")
        built = []
        monkeypatch.setattr(_look, "document", lambda source, on: built.append(on) or source)

        record = json.loads(_look.look(flow).record.read_text(encoding="utf-8"))

        assert built == [page.BOOK]
        assert record["digest"] == _look.digest(NARROW, page.BOOK)

    def test_a_named_page_is_taken_over_the_figures_own(self, fake, flow, monkeypatch):
        built = []
        monkeypatch.setattr(_look, "document", lambda source, on: built.append(on) or source)
        _look.look(flow, page=page.BOOK)
        assert built == [page.BOOK]

    def test_the_record_says_what_was_built_from(self, fake, flow):
        record = json.loads(_look.look(flow).record.read_text(encoding="utf-8"))
        assert record["digest"] == _look.digest(NARROW)
        assert record["pixels"] == [1804, 758]


def ink_gaps(pdf: Path, tmp: Path) -> dict[str, int]:
    root = tmp / "page"
    subprocess.run(
        ["pdftoppm", "-r", "300", "-gray", "-singlefile", str(pdf), str(root)], check=True
    )
    data = root.with_suffix(".pgm").read_bytes()
    magic, width, height, _maxval, pixels = data.split(maxsplit=4)
    assert magic == b"P5"
    columns, rows = int(width), int(height)
    inked = [(i % columns, i // columns) for i, v in enumerate(pixels[: columns * rows]) if v < 235]
    xs, ys = [x for x, _ in inked], [y for _, y in inked]
    return {
        "top": min(ys),
        "bottom": rows - 1 - max(ys),
        "left": min(xs),
        "right": columns - 1 - max(xs),
    }


@pytest.mark.slow
@needs_tikz
@needs_poppler
class TestRealCompile:
    def page_size(self, pdf: Path) -> tuple[float, float]:
        out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True)
        [line] = [ln for ln in out.stdout.splitlines() if ln.startswith("Page size:")]
        width, _x, height = line.split()[2:5]
        return float(width), float(height)

    @pytest.mark.parametrize("source", [NARROW, WIDE], ids=["narrow", "wide"])
    def test_the_page_is_the_figure_plus_a_ten_point_border(self, flow, source):
        flow.write_text(source, encoding="utf-8")
        result = _look.look(flow)
        assert result.action == "wrote", result.detail
        width_bp, height_bp = self.page_size(result.pdf)
        assert width_bp * 72.27 / 72 == pytest.approx(result.width + 20, abs=0.05)
        assert height_bp * 72.27 / 72 == pytest.approx(result.height + 20, abs=0.05)
        assert result.past_text_width == (source is WIDE)

    def test_a_soft_shadow_is_inside_the_picture(self, flow, tmp_path):
        flow.write_text(SHADOWED, encoding="utf-8")
        result = _look.look(flow)
        assert result.action == "wrote", result.detail
        gaps = ink_gaps(result.pdf, tmp_path)
        assert min(gaps.values()) > 20, gaps

    def test_the_png_is_the_page_at_300_dpi(self, flow):
        result = _look.look(flow)
        width_bp, height_bp = self.page_size(result.pdf)
        assert result.pixels == (math.ceil(width_bp / 72 * 300), math.ceil(height_bp / 72 * 300))

    def test_the_text_width_is_the_renders(self, flow):
        assert _look.look(flow).text_width == pytest.approx(page.ARTICLE.text_width_pt, abs=0.05)

    def test_a_book_figures_text_width_is_the_books(self, flow):
        spec_md = config.SPECS_DIR / "rag" / "spec.md"
        spec_md.parent.mkdir(parents=True)
        spec_md.write_text("# A book\n", encoding="utf-8")
        assert _look.look(flow).text_width == pytest.approx(page.BOOK.text_width_pt, abs=0.05)


@pytest.mark.slow
@pytest.mark.skipif(not lualatex_available, reason="needs lualatex")
@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in pdftoppm is a POSIX script")
@needs_tikz
class TestLaunchesForReal:
    def test_a_looping_figure_is_stopped_behind_the_fence(
        self, flow, monkeypatch, tex_launches, stand_in
    ):
        monkeypatch.setattr(tex_engine, "FIGURE_TIMEOUT", 3)
        monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 5)
        stand_in("pdftoppm")
        flow.write_text("\\loop\\iftrue\\repeat\n", encoding="utf-8")
        result = _look.look(flow)
        assert result.action == "failed" and "lualatex did not finish in 3 seconds" in result.detail
        [(name, args, kwargs)] = tex_launches
        assert name == "lualatex" and kwargs["timeout"] == 3
        assert "-no-shell-escape" in args and f"--lua={tex_engine.READ_FENCE}" in args
        assert kwargs["env"]["openin_any"] == "r"

    def test_a_pdftoppm_that_never_ends_is_stopped(self, flow, monkeypatch, tex_launches, stand_in):
        monkeypatch.setattr(tex_engine, "FIGURE_TIMEOUT", 20)
        monkeypatch.setattr(tex_engine, "_KILL_TIMEOUT", 5)
        stand_in("pdftoppm")
        result = _look.look(flow)
        assert (
            result.action == "failed" and "pdftoppm did not finish in 20 seconds" in result.detail
        )
        assert [launch[0] for launch in tex_launches] == ["lualatex", "pdftoppm"]
        assert all(launch[2]["timeout"] == 20 for launch in tex_launches)
