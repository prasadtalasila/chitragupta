import shlex
from pathlib import Path

import pytest

from chitragupta.core.draft.render_output import RenderRequest
from chitragupta.core import config, envelope, page
from chitragupta.core.config_path import OutsideContentDir
from chitragupta.core.draft.render import RenderRefused
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.figure import _check, _commands, _look_command, _look_draft, _new
from chitragupta.core.figure._check_report import payload
from chitragupta.core.figure._look import look_entry
from tests.kits.figure import fake_look, measured_figure, ONE_PICTURE, ONE_TWIN, refusing, rendered


class TestBuildFigureSync:
    def test_each_outcome_is_its_path_action_and_detail(self, figures, house):
        (figures / "a.tex").write_text(house.text + ONE_PICTURE, encoding="utf-8")
        (figures / "b.tex").write_text(ONE_PICTURE, encoding="utf-8")
        built = _commands.build_figure_sync([figures], check=True)
        assert built == {
            "verb": "figure sync",
            "command": shlex.join(["python", "-m", "chitragupta.figure", "sync", str(figures)])
            + " --check --json",
            "version": envelope.version(),
            "check": True,
            "outcomes": [
                {"path": str(figures / "a.tex"), "action": "current", "detail": ""},
                {"path": str(figures / "b.tex"), "action": "missing", "detail": ""},
            ],
            "notes": [],
        }

    @pytest.mark.parametrize(
        ("check", "actions", "code"),
        [
            (True, ["current", "stale"], 1),
            (True, ["current"], 0),
            (True, [], 0),
            (False, ["modified"], 0),
        ],
    )
    def test_only_check_with_a_file_not_current_fails(self, check, actions, code):
        outcomes = [{"path": "f.tex", "action": action, "detail": ""} for action in actions]
        verdict = _commands.figure_sync_verdict({"check": check, "outcomes": outcomes})
        assert verdict == code

    def test_an_unreadable_house_block_is_a_broken_install(self, figures, monkeypatch):
        monkeypatch.setattr(_commands, "load_house", refusing(ValueError("no marker")))
        with pytest.raises(_commands.BrokenInstall) as raised:
            _commands.build_figure_sync([figures])
        assert raised.value.exit_code == 2
        assert str(raised.value) == (
            "cannot read the house block: no marker. `chitragupta doctor` checks the install."
        )


class TestBuildFigureNew:
    def test_a_layout_without_a_twin_names_the_twin_to_write(self, figures, without_twin):
        built = _commands.build_figure_new(figures, "flow", "zoned-spine")
        command = shlex.join(
            ["python", "-m", "chitragupta.figure", "new", str(figures), "flow"]
            + ["--layout", "zoned-spine", "--json"]
        )
        assert built == {
            **envelope.envelope("figure new", command),
            "layout": "zoned-spine",
            "figure": str(figures / "flow.tex"),
            "twin": str(figures / "flow.txt"),
            "twin_written": False,
            "sync": {"path": str(figures / "flow.tex"), "action": "current", "detail": ""},
            "notes": [],
        }
        assert not (figures / "flow.txt").exists()

    def test_a_shipped_twin_is_written(self, figures, with_twin):
        built = _commands.build_figure_new(figures, "flow", "pipeline")
        assert (built["twin"], built["twin_written"]) == (str(figures / "flow.txt"), True)

    def test_a_usage_refusal_is_raised_as_it_was(self, figures):
        with pytest.raises(_new.Refused):
            _commands.build_figure_new(figures, "a/b", "pipeline")

    def test_an_unreadable_scaffold_is_a_broken_install(self, figures, monkeypatch):
        monkeypatch.setattr(_new, "_copy", refusing(OSError("pipeline.tex: gone")))
        with pytest.raises(_commands.BrokenInstall, match="^pipeline.tex: gone. `chitragupta"):
            _commands.build_figure_new(figures, "flow", "pipeline")


@pytest.fixture
def toolchain(monkeypatch):
    for module in (_commands, _look_command):
        monkeypatch.setattr(module, "require_binary", lambda binary: None)
        monkeypatch.setattr(module, "require_tikz", lambda: None)


class TestBuildFigureCheck:
    @pytest.fixture
    def stubbed(self, toolchain, monkeypatch):
        def check(path, width_pt, layout="", height_pt=0.0):
            figure = measured_figure(width=445.0)
            return _check.apply(path, width_pt, figure, ONE_PICTURE, layout, ONE_TWIN, height_pt)

        monkeypatch.setattr(_commands, "check", check)

    def test_it_is_the_report_and_then_the_page(self, tmp_path, stubbed):
        figure = tmp_path / "flow.tex"
        figure.write_text(ONE_PICTURE, encoding="utf-8")
        built = _commands.build_figure_check(figure, page="book", width=500.0, layout="pipeline")
        result = _check.apply(
            figure, 500.0, measured_figure(width=445.0), ONE_PICTURE, "pipeline", ONE_TWIN
        )
        assert list(built) == ["verb", "command", "version", *payload(result), "page", "notes"]
        assert built["command"] == shlex.join(
            ["python", "-m", "chitragupta.figure", "check", str(figure), "--page", "book"]
            + ["--width", "500.0", "--layout", "pipeline", "--json"]
        )
        assert built["width_pt"] == 500.0
        assert built["page"] == {
            "name": "book",
            "text_width_pt": page.BOOK.text_width_pt,
            "text_height_pt": page.BOOK.text_height_pt,
            "why": "--page, width from --width",
        }

    def test_an_unreadable_figure_checks_nothing(self, tmp_path):
        with pytest.raises(_commands.FigureUnreadable, match="is not a readable UTF-8 file"):
            _commands.build_figure_check(tmp_path / "absent.tex")

    def test_a_missing_tool_checks_nothing(self, tmp_path, monkeypatch):
        figure = tmp_path / "flow.tex"
        figure.write_text(ONE_PICTURE, encoding="utf-8")
        monkeypatch.setattr(_commands, "require_binary", refusing(MissingBinary("lualatex gone.")))
        with pytest.raises(_commands.FigureToolMissing) as raised:
            _commands.build_figure_check(figure)
        assert str(raised.value) == (
            "lualatex gone. Nothing was checked. `chitragupta doctor` checks the install."
        )


class TestBuildFigureLook:
    def test_a_figure_alone_is_its_look(self, look_flow, fake_tex, toolchain):
        built = _look_command.build_figure_look(look_flow)
        assert built["figure"] == str(look_flow)
        assert built["look"]["pdf"] == str(rendered("rag", "figures", "flow.look.pdf"))
        assert (built["draft"], built["pdf"], built["page"], built["note"]) == (
            None,
            None,
            None,
            None,
        )
        assert built["render_refused"] is None

    def test_a_figure_with_no_home_writes_nothing(self, isolated_config, tmp_path):
        loose = tmp_path / "flow.tex"
        loose.write_text(ONE_PICTURE, encoding="utf-8")
        with pytest.raises(_commands.FigureHomeless, match="Nothing was written.$"):
            _look_command.build_figure_look(loose)

    def test_a_missing_tool_writes_nothing(self, look_flow, monkeypatch):
        monkeypatch.setattr(
            _look_command, "require_binary", refusing(MissingBinary("pdftoppm gone."))
        )
        with pytest.raises(_commands.FigureToolMissing, match="^pdftoppm gone. Nothing was"):
            _look_command.build_figure_look(look_flow)
        assert not config.RENDERED_DIR.exists()

    @pytest.mark.parametrize(
        "exc", [OSError("disk full"), OutsideContentDir("rendered is elsewhere")]
    )
    def test_nowhere_to_write_is_a_refusal(self, look_flow, toolchain, monkeypatch, exc):
        monkeypatch.setattr(_look_command, "look", refusing(exc))
        with pytest.raises(_commands.LookUnwritable) as raised:
            _look_command.build_figure_look(look_flow)
        assert (str(raised.value), raised.value.exit_code) == (str(exc), 2)


class TestBuildFigureLookInADraft:
    @pytest.fixture
    def drawn(self, looked_draft, toolchain, monkeypatch):
        monkeypatch.setattr(_look_command, "look", fake_look)
        return looked_draft

    def test_a_refused_render_is_an_event_and_the_look_still_stands(
        self, drawn, monkeypatch, emitted
    ):
        monkeypatch.setattr(_look_command, "render_draft", refusing(RenderRefused("gate says no")))
        flow = drawn.parent / "figures" / "flow.tex"
        built = _look_command.build_figure_look(flow, draft=drawn)
        assert emitted == [
            {"kind": _look_command.RENDERING, "draft": str(drawn), "output_dir": None},
            {
                "kind": _look_command.RENDER_REFUSED,
                "message": "gate says no",
                "tool_missing": False,
            },
        ]
        assert (built["pdf"], built["figure_look_lines"], built["look"]) == (
            None,
            [],
            look_entry(fake_look(flow)),
        )
        assert built["render_refused"] == "gate says no"

    def test_a_missing_tool_in_the_render_says_so(self, drawn, monkeypatch, emitted):
        monkeypatch.setattr(_look_command, "render_draft", refusing(MissingBinary("no luatex.")))
        _look_command.build_figure_look(drawn.parent / "figures" / "flow.tex", draft=drawn)
        assert emitted[1]["tool_missing"] is True

    def test_the_notes_and_the_pdf_leave_before_the_payload(self, drawn, monkeypatch, emitted):
        flow = drawn.parent / "figures" / "flow.tex"
        pdf = rendered("rag", "survey.pdf")
        shown = _look_draft.Page(rendered("rag", "figures", "flow.page.png"), 4, (10, 20))
        refreshed = _look_draft.Refresh([_look_draft.DraftFigure(flow, fake_look(flow), shown)])
        monkeypatch.setattr(_look_command, "render_draft", lambda request: pdf)
        monkeypatch.setattr(_look_command, "refresh", lambda d, p, o: refreshed)
        built = _look_command.build_figure_look(flow, draft=drawn)
        kinds = [event["kind"] for event in emitted]
        assert kinds == [_look_command.RENDERING, "notice", _look_command.RENDERED]
        assert emitted[2]["pdf"] == str(pdf)
        assert (
            built["figure_look_lines"] == built["notes"] == ["[figure-look] 1 wrote; 1 page PNGs"]
        )
        assert built["page"] == {
            "png": str(shown.png),
            "number": 4,
            "pixels": [10, 20],
            "pdf_name": "survey.pdf",
        }
        assert built["note"] is None

    def test_a_figure_the_draft_does_not_name_gets_a_note(self, drawn, monkeypatch, emitted):
        loose = drawn.parent / "figures" / "loose.tex"
        loose.write_text(ONE_PICTURE, encoding="utf-8")
        monkeypatch.setattr(_look_command, "render_draft", lambda request: Path("survey.pdf"))
        monkeypatch.setattr(_look_command, "refresh", lambda d, p, o: _look_draft.Refresh())
        built = _look_command.build_figure_look(loose, draft=drawn)
        assert built["note"] == f"no figure marker in {drawn} names it, so no page PNG"
        assert built["look"] == look_entry(fake_look(loose))

    def test_the_render_is_asked_for_a_pdf_into_the_output_dir(self, drawn, monkeypatch):
        asked = []

        def refused(request):
            asked.append(request)
            raise RenderRefused("no")

        monkeypatch.setattr(_look_command, "render_draft", refused)
        out = config.CONTENT_DIR / "elsewhere"
        _look_command.build_figure_look(
            drawn.parent / "figures" / "flow.tex", draft=drawn, output_dir=out
        )
        assert asked == [RenderRequest(str(drawn), "pdf", output_dir=str(out))]

    def test_a_rendered_draft_is_a_pdf_of_it(self, drawn, monkeypatch, emitted):
        pdf = rendered("rag", "survey.pdf")
        seen = []
        monkeypatch.setattr(
            _look_command, "render_draft", lambda request: seen.append(request) or pdf
        )
        monkeypatch.setattr(_look_command, "refresh", lambda d, p, o: _look_draft.Refresh())
        built = _look_command.build_figure_look(drawn.parent / "figures" / "flow.tex", draft=drawn)
        assert seen == [RenderRequest(str(drawn), "pdf")]
        assert built["pdf"] == str(pdf)
        assert built["render_refused"] is None
