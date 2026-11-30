import pytest

from chitragupta.cli import figure as cli
from chitragupta.core import config
from chitragupta.core.config_path import OutsideContentDir
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.figure import _look
from chitragupta.core.figure import _look_command
from tests.conftest import NARROW_FIGURE as NARROW
from tests.conftest import FakeTeX, rendered


@pytest.fixture
def fake(fake_tex):
    return fake_tex


@pytest.fixture
def flow(look_flow):
    return look_flow


class TestCli:
    @pytest.fixture(autouse=True)
    def toolchain(self, monkeypatch):
        monkeypatch.setattr(_look_command, "_require", lambda binary: None)
        monkeypatch.setattr(_look_command, "_require_tikz", lambda: None)

    def test_it_prints_both_files_and_their_sizes(self, fake, flow, capsys):
        assert cli.main(["look", str(flow)]) == 0
        out = capsys.readouterr().out.splitlines()
        assert out == [
            f"wrote    {rendered('rag', 'figures', 'flow.look.pdf')}"
            "   (431 x 180pt; text width 453pt)",
            f"wrote    {rendered('rag', 'figures', 'flow.look.png')}   (1804 x 758 px at 300 dpi)",
        ]

    def test_a_wide_figure_says_how_far_past(self, monkeypatch, flow, capsys):
        monkeypatch.setattr(_look, "_run", FakeTeX(width=470.0))
        monkeypatch.setattr(_look.programs, "require_program", lambda name: name)
        cli.main(["look", str(flow)])
        assert "(470 x 180pt; 17pt past the text width, line drawn)" in capsys.readouterr().out

    def test_a_failed_compile_exits_zero_with_the_error(self, monkeypatch, flow, capsys):
        monkeypatch.setattr(_look, "_run", FakeTeX(failure="! Missing $ inserted.\n"))
        monkeypatch.setattr(_look.programs, "require_program", lambda name: name)
        assert cli.main(["look", str(flow)]) == 0
        assert f"failed   {flow}: ! Missing $ inserted." in capsys.readouterr().out

    def test_an_unreadable_figure_exits_two(self, tmp_path, capsys):
        assert cli.main(["look", str(tmp_path / "absent.tex")]) == 2
        assert "not a readable UTF-8 file" in capsys.readouterr().err

    @pytest.mark.parametrize("tool", ["lualatex", "pdftoppm"])
    def test_a_missing_tool_exits_two_and_writes_nothing(self, flow, monkeypatch, capsys, tool):
        def missing(binary):
            if binary == tool:
                raise MissingBinary(f"{binary} not found on PATH.")

        monkeypatch.setattr(_look_command, "_require", missing)
        monkeypatch.setattr(_look_command, "_require_tikz", lambda: None)
        assert cli.main(["look", str(flow)]) == 2
        assert f"{tool} not found" in capsys.readouterr().err
        assert not config.RENDERED_DIR.exists()

    def test_an_unwritable_rendered_directory_exits_two(self, fake, flow, monkeypatch, capsys):
        def read_only(path, data):
            raise PermissionError(f"[Errno 13] Permission denied: '{path}'")

        monkeypatch.setattr(_look, "write_atomically", read_only)
        assert cli.main(["look", str(flow)]) == 2
        assert "Permission denied" in capsys.readouterr().err

    @pytest.mark.parametrize("where", ["content", "elsewhere"])
    def test_a_figure_outside_the_drafts_needs_an_output_dir(
        self, fake, isolated_config, tmp_path, capsys, where
    ):
        base = config.CONTENT_DIR if where == "content" else tmp_path / "scratch"
        loose = base / "figures" / "flow.tex"
        loose.parent.mkdir(parents=True)
        loose.write_text(NARROW, encoding="utf-8")
        assert cli.main(["look", str(loose)]) == 2
        assert "--output-dir" in capsys.readouterr().err
        assert not config.RENDERED_DIR.exists() and fake.compiles == 0

    def test_output_dir_takes_the_look(self, fake, isolated_config, tmp_path, capsys):
        loose = tmp_path / "scratch" / "figures" / "flow.tex"
        loose.parent.mkdir(parents=True)
        loose.write_text(NARROW, encoding="utf-8")
        out = config.CONTENT_DIR / "scratch-looks"
        assert cli.main(["look", str(loose), "--output-dir", str(out)]) == 0
        assert capsys.readouterr().out.startswith(f"wrote    {out / 'flow.look.pdf'}")
        assert sorted(p.name for p in out.iterdir()) == [
            "flow.look.json",
            "flow.look.pdf",
            "flow.look.png",
        ]
        assert not config.RENDERED_DIR.exists()

    def test_output_dir_outside_content_exits_two(self, fake, flow, tmp_path, capsys):
        assert cli.main(["look", str(flow), "--output-dir", str(tmp_path / "out")]) == 2
        assert "outside the content directory" in capsys.readouterr().err
        assert fake.compiles == 0

    def test_an_output_directory_outside_content_exits_two(self, fake, flow, monkeypatch, capsys):
        def outside(_path):
            raise OutsideContentDir("content/rendered resolves outside content")

        monkeypatch.setattr(_look, "_output_dir", outside)
        assert cli.main(["look", str(flow)]) == 2
        assert "resolves outside content" in capsys.readouterr().err
