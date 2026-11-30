from chitragupta.cli import figure as cli
from chitragupta.core.figure import _commands
from tests.conftest import FIGURE_PICTURE as PICTURE
from tests.conftest import run_python
from tests.conftest import write_figure as write


class TestCli:
    def test_sync_exits_zero_even_with_a_modified_file(self, figures, house, capsys):
        write(figures / "a.tex", house.text.replace("0.95pt", "0.9pt", 1) + PICTURE)
        assert cli.main(["sync", str(figures)]) == 0
        assert "modified" in capsys.readouterr().out

    def test_check_exits_one_when_anything_is_not_current(self, figures):
        write(figures / "a.tex", PICTURE)
        assert cli.main(["sync", "--check", str(figures)]) == 1

    def test_check_exits_zero_when_everything_is_current(self, figures, house):
        write(figures / "a.tex", house.text + PICTURE)
        assert cli.main(["sync", "--check", str(figures)]) == 0

    def test_no_figure_files_says_so_and_exits_zero(self, tmp_path, capsys):
        assert cli.main(["sync", str(tmp_path)]) == 0
        assert "no figure files" in capsys.readouterr().out

    def test_a_broken_install_exits_two(self, figures, monkeypatch, capsys):
        def broken():
            raise OSError("cg-figstyle.tex: not found")

        monkeypatch.setattr(_commands, "load_house", broken)
        assert cli.main(["sync", str(figures)]) == 2
        assert "cg-figstyle.tex" in capsys.readouterr().err

    def test_the_top_level_entry_point_reaches_it(self):
        result = run_python("-m", "chitragupta", "figure", "sync", "--help", check=False)
        assert result.returncode == 0 and "--check" in result.stdout
