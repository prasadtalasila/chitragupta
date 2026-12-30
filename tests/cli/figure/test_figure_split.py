import json
import shlex
from pathlib import Path

import pytest

from chitragupta.cli import figure as cli
from chitragupta.cli.figure import check, listing, look, new, sync
from chitragupta.core import events
from chitragupta.core.draft.render import RenderRefused
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.figure import _check, _commands, _look_command, _look_draft
from chitragupta.core.figure._check_report import page_entry, payload
from chitragupta.core.figure._look import look_entry
from chitragupta.core.page import ARTICLE
from chitragupta.core.refusals import NotFound
from tests.cli._refusal import refusal_in
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.cli.draft.test_retrieve import merged
from tests.kits.figure import fake_look, measured_figure, ONE_PICTURE, ONE_TWIN, refusing, rendered

FIGURE = str(Path("content") / "drafts" / "rag" / "figures" / "flow.tex")
LOOK = look_entry(fake_look(Path(FIGURE), Path("content") / "rendered"))
SYNCS = [
    {"check": False, "outcomes": []},
    {
        "check": True,
        "outcomes": [
            {"path": FIGURE, "action": "modified", "detail": "--- a\n+++ b\n"},
            {"path": FIGURE, "action": "current", "detail": ""},
        ],
    },
]
NEWS = [
    {
        "layout": "pipeline",
        "figure": FIGURE,
        "twin": FIGURE.removesuffix(".tex") + ".txt",
        "twin_written": written,
        "sync": {"path": FIGURE, "action": "stamped", "detail": ""},
    }
    for written in (True, False)
]
LOOKS = [
    {
        "figure": FIGURE,
        "draft": None,
        "pdf": None,
        "figure_look_lines": [],
        "look": LOOK,
        "page": None,
        "note": None,
    },
    {
        "figure": FIGURE,
        "draft": "survey.md",
        "pdf": "survey.pdf",
        "figure_look_lines": ["[figure-look] 1 wrote; 1 page PNGs"],
        "look": LOOK,
        "page": {"png": "flow.page.png", "number": 3, "pixels": [1, 2], "pdf_name": "survey.pdf"},
        "note": "",
    },
    {
        "figure": FIGURE,
        "draft": "survey.md",
        "pdf": "survey.pdf",
        "figure_look_lines": [],
        "look": None,
        "page": None,
        "note": "no look: gone",
    },
]


def checked_payload(figure=FIGURE):
    result = _check.apply(Path(figure), 453.0, measured_figure(width=445.0), ONE_PICTURE, "", None)
    return {**payload(result), "page": page_entry(ARTICLE, "not under a book")}


@pytest.fixture
def stubbed_check(monkeypatch):
    def stub(path, width_pt, layout="", height_pt=0.0):
        figure = measured_figure(width=445.0)
        return _check.apply(path, width_pt, figure, ONE_PICTURE, layout, ONE_TWIN, height_pt)

    monkeypatch.setattr(_commands, "require_binary", lambda binary: None)
    monkeypatch.setattr(_commands, "require_tikz", lambda: None)
    monkeypatch.setattr(_commands, "check", stub)


@pytest.fixture
def look_toolchain(monkeypatch):
    monkeypatch.setattr(_look_command, "require_binary", lambda binary: None)
    monkeypatch.setattr(_look_command, "require_tikz", lambda: None)
    monkeypatch.setattr(_look_command, "look", fake_look)


class TestRenderText:
    @pytest.mark.parametrize("built", SYNCS, ids=["none", "some"])
    def test_sync_renders_from_its_payload(self, built, tmp_path, monkeypatch):
        assert_renders_from_its_payload(sync.render_text, built, tmp_path, monkeypatch)

    @pytest.mark.parametrize("built", NEWS, ids=["twin", "no-twin"])
    def test_new_renders_from_its_payload(self, built, tmp_path, monkeypatch):
        assert_renders_from_its_payload(new.render_text, built, tmp_path, monkeypatch)

    def test_check_renders_from_its_payload(self, tmp_path, monkeypatch):
        assert_renders_from_its_payload(check.render_text, checked_payload(), tmp_path, monkeypatch)

    @pytest.mark.parametrize("built", LOOKS, ids=["alone", "paged", "no-look"])
    def test_look_renders_from_its_payload(self, built, tmp_path, monkeypatch):
        assert_renders_from_its_payload(look.render_text, built, tmp_path, monkeypatch)

    def test_a_sync_detail_is_indented_under_its_file(self):
        assert sync.render_text(SYNCS[1]) == (
            f"modified   {FIGURE}\n    --- a\n    +++ b\nfigure sync: 1 current, 1 modified\n"
        )

    def test_a_look_in_a_draft_prints_the_pdf_first_and_the_note_last(self):
        assert look.render_text(LOOKS[2]) == "wrote    survey.pdf\nnote     " + (
            f"{FIGURE}: no look: gone\n"
        )


class TestStdoutIsThePayload:
    def test_sync(self, figures, house, capsys):
        (figures / "a.tex").write_text(ONE_PICTURE, encoding="utf-8")
        assert cli.main(["sync", "--check", str(figures)]) == 1
        built = _commands.build_figure_sync([figures], check=True)
        assert capsys.readouterr().out == sync.render_text(built)

    def test_new(self, figures, with_twin, capsys):
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 0
        out = capsys.readouterr().out
        (figures / "flow.tex").unlink()
        (figures / "flow.txt").unlink()
        assert out == new.render_text(_commands.build_figure_new(figures, "flow", "pipeline"))

    def test_check(self, tmp_path, stubbed_check, capsys):
        figure = tmp_path / "flow.tex"
        figure.write_text(ONE_PICTURE, encoding="utf-8")
        assert cli.main(["check", str(figure)]) == 0
        built = _commands.build_figure_check(figure)
        assert capsys.readouterr().out == check.render_text(built)

    def test_check_json_is_the_payload(self, tmp_path, stubbed_check, capsys):
        figure = tmp_path / "flow.tex"
        figure.write_text(ONE_PICTURE, encoding="utf-8")
        assert cli.main(["check", str(figure), "--width", "300", "--json"]) == 0
        built = _commands.build_figure_check(figure, width=300.0)
        assert capsys.readouterr().out == json.dumps(built, indent=2) + "\n"

    def test_look_in_a_draft(self, looked_draft, look_toolchain, monkeypatch, capsys):
        flow = looked_draft.parent / "figures" / "flow.tex"
        monkeypatch.setattr(_look_command, "render_draft", lambda *a, **k: Path("survey.pdf"))
        monkeypatch.setattr(_look_command, "refresh", lambda d, p, o: _look_draft.Refresh())
        assert cli.main(["look", str(flow), "--draft", str(looked_draft)]) == 0
        built = _look_command.build_figure_look(flow, draft=looked_draft)
        assert capsys.readouterr().out == look.render_text(built)


class TestStreams:
    def test_a_refused_render_prints_after_its_notes_and_before_the_look(
        self, looked_draft, look_toolchain, monkeypatch
    ):
        def note_then_refuse(*_args, **_kwargs):
            events.note("[pandoc] a warning")
            raise RenderRefused("the gate refuses")

        monkeypatch.setattr(_look_command, "render_draft", note_then_refuse)
        flow = looked_draft.parent / "figures" / "flow.tex"
        stream = merged(monkeypatch)
        assert cli.main(["look", str(flow), "--draft", str(looked_draft)]) == 0
        lines = stream.getvalue().splitlines()
        assert lines[:2] == ["[pandoc] a warning", "[error] the gate refuses"]
        assert lines[2:] == look.render_text(_payload_of(flow)).splitlines()

    def test_a_render_without_its_tool_says_missing_binary(
        self, looked_draft, look_toolchain, monkeypatch, capsys
    ):
        monkeypatch.setattr(_look_command, "render_draft", refusing(MissingBinary("no lualatex.")))
        flow = looked_draft.parent / "figures" / "flow.tex"
        assert cli.main(["look", str(flow), "--draft", str(looked_draft)]) == 0
        assert capsys.readouterr().out.splitlines()[0] == "[missing-binary] no lualatex."

    def test_the_figure_look_notes_precede_the_pdf_and_a_late_refusal_follows_it(
        self, looked_draft, look_toolchain, monkeypatch
    ):
        loose = looked_draft.parent / "figures" / "loose.tex"
        loose.write_text(ONE_PICTURE, encoding="utf-8")
        monkeypatch.setattr(_look_command, "render_draft", lambda asked: Path("survey.pdf"))
        refreshed = _look_draft.Refresh(skipped="pdftoppm not found on PATH")
        monkeypatch.setattr(_look_command, "refresh", lambda d, p, o: refreshed)
        monkeypatch.setattr(_look_command, "look", refusing(OSError("disk full")))
        stream = merged(monkeypatch)
        assert cli.main(["look", str(loose), "--draft", str(looked_draft)]) == 2
        assert stream.getvalue() == (
            "[figure-look] skipped: pdftoppm not found on PATH\n"
            "wrote    survey.pdf\n"
            "figure look: disk full\n"
        )


class TestADraftReadAsAFlag:
    @pytest.fixture
    def flow(self, looked_draft, look_toolchain, monkeypatch):
        monkeypatch.setattr(_look_command, "render_draft", refusing(AssertionError("rendered")))
        return looked_draft.parent / "figures" / "flow.tex"

    def test_a_help_flag_prints_renders_help_and_exits_0(self, flow, capsys):
        with pytest.raises(SystemExit) as stopped:
            cli.main(["look", str(flow), "--draft=--help"])
        assert stopped.value.code == 0
        assert "Render a Pandoc-markdown or LaTeX draft" in capsys.readouterr().out

    def test_another_flag_is_renders_usage_error(self, flow, capsys):
        with pytest.raises(SystemExit) as stopped:
            cli.main(["look", str(flow), "--draft=-x.md"])
        assert stopped.value.code == 2
        assert "the following arguments are required: input" in capsys.readouterr().err

    def test_a_path_reaches_the_render_untouched(self, capsys):
        look._rendering({"draft": "survey.md", "output_dir": None})
        assert capsys.readouterr() == ("", "")


def _payload_of(figure):
    return {**LOOKS[0], "figure": str(figure), "look": look_entry(fake_look(figure))}


class TestRefusals:
    @pytest.mark.parametrize("verb", ["sync", "new"])
    def test_a_broken_house_block_is_one_stderr_line(self, verb, figures, monkeypatch, capsys):
        monkeypatch.setattr(_commands, "load_house", refusing(OSError("gone")))
        argv = {"sync": ["sync"], "new": ["new", str(figures), "flow", "--layout", "pipeline"]}
        assert cli.main(argv[verb]) == 2
        captured = capsys.readouterr()
        assert (captured.out, captured.err) == (
            "",
            f"figure {verb}: cannot read the house block: gone. "
            "`chitragupta doctor` checks the install.\n",
        )

    def test_check_without_its_tool_is_one_stderr_line(self, tmp_path, monkeypatch, capsys):
        figure = tmp_path / "flow.tex"
        figure.write_text(ONE_PICTURE, encoding="utf-8")
        monkeypatch.setattr(_commands, "require_binary", refusing(MissingBinary("no lualatex.")))
        assert cli.main(["check", str(figure), "--json"]) == 2
        captured = capsys.readouterr()
        refusal_in(captured.out, "figure check", "tool_missing", 2)
        assert captured.err == (
            "figure check: no lualatex. Nothing was checked. "
            "`chitragupta doctor` checks the install.\n"
        )

    @pytest.mark.parametrize(
        ("verb", "module", "name"),
        [
            ("sync", _commands, "run"),
            ("new", _commands, "new_figure"),
            ("check", _commands, "require_readable"),
            ("look", _look_command, "require_readable"),
        ],
    )
    def test_a_refusal_it_does_not_raise_escapes(self, verb, module, name, figures, monkeypatch):
        monkeypatch.setattr(module, name, refusing(NotFound("elsewhere")))
        argv = {
            "sync": ["sync", str(figures)],
            "new": ["new", str(figures), "flow", "--layout", "pipeline"],
            "check": ["check", str(figures / "a.tex")],
            "look": ["look", str(figures / "a.tex")],
        }
        with pytest.raises(NotFound):
            cli.main(argv[verb])

    def test_every_verb_is_dispatched_to_its_module(self):
        assert cli.VERBS == {
            "list": listing,
            "sync": sync,
            "new": new,
            "look": look,
            "check": check,
        }

    def test_the_figure_look_lines_use_renders_own_prefixes(self, capsys):
        look._render_refused({"message": "m", "tool_missing": True})
        look._render_refused({"message": "m", "tool_missing": False})
        assert capsys.readouterr().out == "[missing-binary] m\n[error] m\n"

    def test_the_rendered_pdf_line(self, capsys):
        look._rendered({"pdf": str(rendered("rag", "survey.pdf"))})
        assert capsys.readouterr().out == f"wrote    {rendered('rag', 'survey.pdf')}\n"


def _twins(argv, capsys):
    text_code = cli.main(argv)
    text = capsys.readouterr()
    json_code = cli.main([*argv, "--json"])
    return text_code, text, json_code, capsys.readouterr()


class TestJson:
    def test_sync_is_rendered_from_its_document(self, figures, house, capsys):
        (figures / "a.tex").write_text(ONE_PICTURE, encoding="utf-8")
        document = assert_same_dict("figure sync", ["--check", str(figures)], capsys)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.figure", "sync", str(figures), "--check", "--json"]
        )
        assert (document["check"], document["outcomes"][0]["action"]) == (True, "missing")

    def test_sync_with_a_broken_house_block_is_one_document(self, figures, monkeypatch, capsys):
        monkeypatch.setattr(_commands, "load_house", refusing(OSError("gone")))
        text_code, text, json_code, captured = _twins(["sync"], capsys)
        assert json_code == text_code == 2
        document = refusal_in(captured.out, "figure sync", "refused", 2)
        assert document["command"] == "python -m chitragupta.figure sync --json"
        assert (text.out, captured.err) == ("", text.err)

    def test_look_in_a_draft_is_rendered_from_its_document(
        self, looked_draft, look_toolchain, monkeypatch, capsys
    ):
        flow = looked_draft.parent / "figures" / "flow.tex"
        refreshed = _look_draft.Refresh(skipped="pdftoppm not found on PATH")
        monkeypatch.setattr(_look_command, "render_draft", lambda *a, **k: Path("survey.pdf"))
        monkeypatch.setattr(_look_command, "refresh", lambda d, p, o: refreshed)
        argv = [str(flow), "--draft", str(looked_draft)]
        document = assert_same_dict("figure look", argv, capsys)
        assert (
            document["figure_look_lines"]
            == document["notes"]
            == ["[figure-look] skipped: pdftoppm not found on PATH"]
        )
        text_code, text, json_code, captured = _twins(["look", *argv], capsys)
        assert json_code == text_code == 0
        assert captured.err == text.err + "wrote    survey.pdf\n"
        assert json.loads(captured.out)["pdf"] == "survey.pdf"

    def test_a_refused_render_under_json_leaves_stdout_to_the_document(
        self, looked_draft, look_toolchain, monkeypatch, capsys
    ):
        def note_then_refuse(*_args, **_kwargs):
            events.note("[pandoc] a warning")
            raise RenderRefused("the gate refuses")

        monkeypatch.setattr(_look_command, "render_draft", note_then_refuse)
        flow = looked_draft.parent / "figures" / "flow.tex"
        argv = ["look", str(flow), "--draft", str(looked_draft)]
        text_code, text, json_code, captured = _twins(argv, capsys)
        assert json_code == text_code == 0
        assert captured.err == "[pandoc] a warning\n[error] the gate refuses\n"
        document = json.loads(captured.out)
        assert (document["pdf"], document["notes"]) == (None, ["[pandoc] a warning"])
        assert document["render_refused"] == "the gate refuses"
        assert text.out == "[error] the gate refuses\n" + look.render_text(document)

    def test_look_on_an_unreadable_figure_is_one_document(self, tmp_path, capsys):
        argv = ["look", str(tmp_path / "gone.tex")]
        text_code, text, json_code, captured = _twins(argv, capsys)
        assert json_code == text_code == 2
        refusal_in(captured.out, "figure look", "not_found", 2)
        assert (text.out, captured.err) == ("", text.err)

    def test_the_render_lines_go_to_stderr_under_json(self, capsys):
        look._render_refused({"message": "m", "tool_missing": True}, as_json=True)
        look._render_refused({"message": "m", "tool_missing": False}, as_json=True)
        look._rendered({"pdf": "survey.pdf"}, as_json=True)
        assert capsys.readouterr() == ("", "[missing-binary] m\n[error] m\nwrote    survey.pdf\n")
