import pytest

from chitragupta.cli import figure as cli
from chitragupta.core.figure import _commands, _new


class TestCli:
    def test_it_reports_what_it_created_and_the_missing_twin(self, figures, capsys, without_twin):
        args = ["new", str(figures), "flow", "--layout", "zoned-spine"]
        assert cli.main(args) == 0
        out = capsys.readouterr().out
        assert f"created  {figures / 'flow.tex'}   (from zoned-spine)" in out
        assert f"no twin  zoned-spine ships no .txt twin; write {figures / 'flow.txt'}" in out
        assert "figure sync: 1 " in out

    def test_it_reports_a_copied_twin(self, figures, capsys, with_twin):
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 0
        assert f"created  {figures / 'flow.txt'}   (from pipeline)" in capsys.readouterr().out

    def test_a_refusal_exits_two_and_writes_nothing(self, figures, capsys):
        (figures / "flow.tex").write_text("mine", encoding="utf-8")
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 2
        assert "already exists" in capsys.readouterr().err

    def test_a_broken_install_exits_two(self, figures, monkeypatch, capsys):
        def broken():
            raise OSError("cg-figstyle.tex: gone")

        monkeypatch.setattr(_commands, "load_house", broken)
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 2
        assert "chitragupta doctor" in capsys.readouterr().err

    def test_an_unreadable_scaffold_exits_two(self, figures, monkeypatch, capsys):
        def unreadable(*_args, **_kwargs):
            raise OSError("pipeline.tex: gone")

        monkeypatch.setattr(_new, "_copy", unreadable)
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 2
        assert "chitragupta doctor" in capsys.readouterr().err


class TestABrokenInstall:
    @pytest.fixture
    def broken(self, tmp_path, monkeypatch):
        (tmp_path / "pipeline.tex").write_bytes(b"% cg-layout: pipeline\n\xff\xfe")
        monkeypatch.setattr(_new, "SCAFFOLD_DIR", tmp_path)

    def test_figure_sync_still_runs(self, figures, broken):
        assert cli.main(["sync", "--check", str(figures)]) == 0

    def test_figure_new_exits_two_naming_doctor(self, figures, broken, capsys):
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 2
        assert "chitragupta doctor" in capsys.readouterr().err

    def test_no_scaffolds_at_all_says_so(self, figures, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(_new, "SCAFFOLD_DIR", tmp_path / "absent")
        assert cli.main(["new", str(figures), "flow", "--layout", "pipeline"]) == 2
        assert "no layouts are installed" in capsys.readouterr().err
