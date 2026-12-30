import dataclasses
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.figure import _look_draft
from tests.kits.figure import fake_look, png_bytes, Poppler, rendered


@pytest.fixture
def draft(looked_draft):
    return looked_draft


@pytest.fixture
def tools(look_tools):
    return look_tools


class TestDraftFigures:
    def test_only_markers_that_resolve_to_a_file(self, draft):
        assert _look_draft.draft_figures(draft) == {
            "figures/flow": draft.parent / "figures" / "flow.tex",
            "figures/stack": draft.parent / "figures" / "stack.tex",
        }

    def test_a_tex_draft_names_its_figures_by_input(self, draft):
        tex = draft.with_suffix(".tex")
        tex.write_text("\\input{figures/flow}\n% figure: figures/flow\n", encoding="utf-8")
        assert list(_look_draft.draft_figures(tex)) == ["figures/flow"]


class TestLookDir:
    def test_a_figure_keeps_its_place_below_the_draft(self, draft):
        out = config.CONTENT_DIR / "scratch-out"
        flow = draft.parent / "figures" / "flow.tex"
        assert _look_draft.look_dir(draft, flow, out) == out / "figures"
        assert _look_draft.look_dir(draft, flow, None) is None

    def test_the_figure_s_spelling_does_not_move_it(self, draft, monkeypatch):
        monkeypatch.chdir(draft.parent)
        out = config.CONTENT_DIR / "scratch-out"
        assert _look_draft.look_dir(draft, Path("figures/flow.tex"), out) == out / "figures"

    def test_a_figure_outside_the_draft_goes_to_the_directory_itself(self, draft, tmp_path):
        out = config.CONTENT_DIR / "scratch-out"
        assert _look_draft.look_dir(draft, tmp_path / "elsewhere.tex", out) == out


class TestRefresh:
    def test_each_figure_gets_its_look_and_a_marked_one_its_page(self, draft, tools):
        _present, poppler = tools
        result = _look_draft.refresh(draft, Path("survey.pdf"))
        flow, stack = result.figures
        assert flow.page.png == rendered("rag", "figures", "flow.page.png")
        assert (flow.page.number, flow.page.pixels) == (3, (2480, 3508))
        assert flow.page.png.read_bytes() == png_bytes(2480, 3508)
        assert stack.page is None and stack.note == _look_draft.NO_MARK
        [raster] = [cmd for cmd in poppler.calls if cmd[0] == "pdftoppm"]
        assert raster[1:9] == ["-f", "3", "-l", "3", "-r", "300", "-png", "-singlefile"]

    def test_an_old_page_picture_of_a_figure_that_no_longer_prints_is_deleted(self, draft, tools):
        stale = rendered("rag", "figures", "stack.page.png")
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"old")
        _look_draft.refresh(draft, Path("survey.pdf"))
        assert not stale.exists()

    def test_a_named_output_directory_takes_the_looks_and_pages(self, draft, tools, monkeypatch):
        asked = []
        monkeypatch.setattr(
            _look_draft,
            "look",
            lambda figure, out_dir=None: asked.append(out_dir) or fake_look(figure),
        )
        canonical = rendered("rag", "figures", "stack.page.png")
        canonical.parent.mkdir(parents=True)
        canonical.write_bytes(b"canonical")
        scratch = config.CONTENT_DIR / "scratch-out"
        flow, stack = _look_draft.refresh(draft, scratch / "survey.pdf", scratch).figures
        assert asked == [scratch / "figures", scratch / "figures"]
        assert flow.page.png == scratch / "figures" / "flow.page.png"
        assert flow.page.png.is_file() and stack.note == _look_draft.NO_MARK
        assert canonical.read_bytes() == b"canonical"
        assert sorted(p.name for p in rendered("rag", "figures").iterdir()) == ["stack.page.png"]

    def test_a_draft_with_no_figures_or_no_file_says_nothing(self, draft, tools):
        draft.write_text("No figures.\n", encoding="utf-8")
        assert _look_draft.notes(_look_draft.refresh(draft, Path("x.pdf"))) == []
        missing = _look_draft.refresh(draft.with_name("absent.md"), Path("x.pdf"))
        assert _look_draft.notes(missing) == []

    def test_no_pdftoppm_skips_everything_with_one_note(self, draft, tools):
        tools[0].clear()
        assert _look_draft.notes(_look_draft.refresh(draft, Path("x.pdf"))) == [
            "[figure-look] skipped: pdftoppm not found on PATH (chitragupta install os-deps)"
        ]

    def test_no_pdfinfo_keeps_the_looks_and_skips_the_pages(self, draft, tools):
        tools[0].discard("pdfinfo")
        result = _look_draft.refresh(draft, Path("x.pdf"))
        assert [item.page for item in result.figures] == [None, None]
        assert _look_draft.notes(result) == [
            "[figure-look] 2 wrote; 0 page PNGs",
            "[figure-look] skipped page PNGs: pdfinfo not found on PATH "
            "(chitragupta install os-deps)",
        ]

    @pytest.mark.parametrize("tool", ["pdfinfo", "pdftoppm"])
    def test_an_old_page_picture_goes_when_no_new_one_can_be_made(self, draft, tools, tool):
        stale = rendered("rag", "figures", "flow.page.png")
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"old")
        tools[0].discard(tool)
        _look_draft.refresh(draft, Path("x.pdf"))
        assert not stale.exists()

    @pytest.mark.parametrize("pdfinfo", [True, False])
    def test_a_rendered_directory_outside_content_is_a_note_not_a_crash(
        self, draft, tools, monkeypatch, pdfinfo
    ):
        def outside(_path):
            raise _look_draft.OutsideContentDir("content/rendered resolves outside content")

        monkeypatch.setattr(_look_draft, "output_dir_for", outside)
        if not pdfinfo:
            tools[0].discard("pdfinfo")
        flow = _look_draft.refresh(draft, Path("x.pdf")).figures[0]
        assert flow.page is None
        assert ("resolves outside content" in flow.note) == pdfinfo

    def test_pdfinfo_failing_is_no_marks(self, draft, tools, monkeypatch):
        monkeypatch.setattr(_look_draft, "_run", Poppler(info_code=1))
        notes = [item.note for item in _look_draft.refresh(draft, Path("x.pdf")).figures]
        assert notes == [_look_draft.NO_MARK, _look_draft.NO_MARK]

    def test_pdftoppm_failing_is_a_note(self, draft, tools, monkeypatch):
        monkeypatch.setattr(_look_draft, "_run", Poppler(raster_code=1))
        flow = _look_draft.refresh(draft, Path("x.pdf")).figures[0]
        assert flow.page is None and flow.note == "no page PNG: pdftoppm: bad page"

    def test_a_look_that_cannot_read_its_figure_is_a_note(self, draft, tools, monkeypatch):
        def unreadable(figure, _out_dir=None):
            raise OSError(f"{figure.name}: gone")

        monkeypatch.setattr(_look_draft, "look", unreadable)
        flow = _look_draft.refresh(draft, Path("x.pdf")).figures[0]
        assert flow.look is None and flow.note == "no look: flow.tex: gone"

    def test_the_notes_count_and_name_failures(self, draft, tools, monkeypatch):
        def failing(figure, _out_dir=None):
            detail = "! Undefined control sequence."
            return dataclasses.replace(fake_look(figure), action="failed", detail=detail)

        monkeypatch.setattr(_look_draft, "look", failing)
        notes = _look_draft.notes(_look_draft.refresh(draft, Path("x.pdf")))
        stack = draft.parent / "figures" / "stack.tex"
        assert notes[0] == "[figure-look] 2 failed; 1 page PNGs"
        assert f"[figure-look] failed {stack}: ! Undefined control sequence." in notes
        assert f"[figure-look] {stack}: {_look_draft.NO_MARK}" in notes

    def test_a_figure_with_no_look_at_all_still_counts_its_page(self, draft, tools, monkeypatch):
        monkeypatch.setattr(_look_draft, "look", lambda *_: (_ for _ in ()).throw(OSError("x")))
        assert _look_draft.notes(_look_draft.refresh(draft, Path("x.pdf")))[0] == (
            "[figure-look] no looks; 1 page PNGs"
        )

    def test_the_page_line(self):
        page = _look_draft.Page(Path("out/flow.page.png"), 4, (2480, 3508))
        assert _look_draft.page_line(page, Path("out/survey.pdf")) == (
            f"wrote    {Path('out/flow.page.png')}   (page 4 of survey.pdf; 2480 x 3508 px)"
        )
