import json
import os

import pytest

from chitragupta.cli import figure as cli
from chitragupta.core import page
from chitragupta.core.draft.render_output import MissingBinary
from chitragupta.core.figure import _check
from chitragupta.core.figure import _commands
from tests.cli._same_dict import assert_same_dict
from tests.conftest import needs_tikz, run_python
from tests.kits.figure import (
    FIGURE_CHECK_FIXTURES as FIXTURES,
    measured_figure as _measured,
    ONE_PICTURE,
    ONE_TWIN,
)


class TestCli:
    def test_a_missing_file_is_a_usage_error(self, tmp_path, capsys):
        assert cli.main(["check", str(tmp_path / "absent.tex")]) == 2
        assert "not a readable" in capsys.readouterr().err

    def test_a_host_without_lualatex_checks_nothing_and_exits_2(
        self, tmp_path, monkeypatch, capsys
    ):
        path = tmp_path / "fig.tex"
        path.write_text(ONE_PICTURE, encoding="utf-8")

        def _missing(binary):
            raise MissingBinary(f"'{binary}' is not on PATH.")

        monkeypatch.setattr(_commands, "require_binary", _missing)

        assert cli.main(["check", str(path)]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "lualatex" in captured.err and "chitragupta doctor" in captured.err

    @pytest.mark.parametrize(
        "content", [b"\\node (a) {caf\xe9};\n", b"\\begin{tikzpicture}\\end{tikzpicture}\n"]
    )
    def test_a_file_that_cannot_be_read_as_utf8_is_a_usage_error(self, tmp_path, capsys, content):
        path = tmp_path / "fig.tex"
        path.write_bytes(content)
        if b"caf" not in content:
            path.chmod(0)
            if os.access(path, os.R_OK):  # root, or Windows, still reads it
                pytest.skip("this user can read a mode-000 file")

        assert cli.main(["check", str(path)]) == 2
        assert "not a readable" in capsys.readouterr().err

    def test_a_directory_is_a_usage_error(self, tmp_path, capsys):
        assert cli.main(["check", str(tmp_path)]) == 2
        assert "not a readable" in capsys.readouterr().err

    def test_a_positive_width_is_taken_in_points(self):
        assert cli.build_parser().parse_args(["check", "f.tex", "--width", "345.5"]).width == 345.5

    @pytest.mark.parametrize("width", ["0", "-3", "wide", "nan", "inf"])
    def test_a_width_that_is_not_a_positive_number_is_a_usage_error(self, tmp_path, width):
        with pytest.raises(SystemExit) as exit_info:
            cli.main(["check", str(tmp_path / "fig.tex"), "--width", width])

        assert exit_info.value.code == 2

    @pytest.mark.slow
    @needs_tikz
    def test_it_exits_0_whatever_it_finds(self, capsys):
        assert cli.main(["check", str(FIXTURES / "wide.tex")]) == 0
        assert "size-width" in capsys.readouterr().out

    @pytest.mark.slow
    @needs_tikz
    def test_json_and_a_narrower_target_are_honoured(self, capsys):
        assert cli.main(["check", str(FIXTURES / "narrow.tex"), "--width", "100", "--json"]) == 0
        body = json.loads(capsys.readouterr().out)
        assert body["width_pt"] == 100.0
        assert [finding["rule"] for finding in body["findings"]] == ["size-width"]

    @pytest.mark.slow
    @needs_tikz
    def test_the_front_door_reaches_it(self):
        result = run_python(
            "-m", "chitragupta", "figure", "check", str(FIXTURES / "tight.tex"), check=False
        )

        assert result.returncode == 0, result.stderr
        assert "No findings" in result.stdout


class TestPage:
    @pytest.fixture
    def checked(self, monkeypatch):
        calls = []

        def _check_stub(path, width_pt, layout="", height_pt=0.0):
            calls.append((width_pt, height_pt))
            figure = _measured(width=445.0)
            return _check.apply(path, width_pt, figure, ONE_PICTURE, layout, ONE_TWIN, height_pt)

        monkeypatch.setattr(_commands, "require_binary", lambda binary: None)
        monkeypatch.setattr(_commands, "require_tikz", lambda: None)
        monkeypatch.setattr(_commands, "check", _check_stub)
        return calls

    @staticmethod
    def _book_figure(config):
        (config.SPECS_DIR / "twins").mkdir(parents=True)
        (config.SPECS_DIR / "twins" / "spec.md").write_text("# Twins\n", encoding="utf-8")
        figure = config.DRAFTS_DIR / "twins" / "figures" / "flow.tex"
        figure.parent.mkdir(parents=True)
        figure.write_text(ONE_PICTURE, encoding="utf-8")
        return figure

    def test_a_book_units_figure_too_wide_for_the_book_is_reported(
        self, isolated_config, checked, capsys
    ):
        assert cli.main(["check", str(self._book_figure(isolated_config))]) == 0

        out = capsys.readouterr().out
        assert "size-width            figure     445.0pt wide, target 437.5pt" in out
        spec_md = isolated_config.SPECS_DIR / "twins" / "spec.md"
        assert out.splitlines()[1] == f"page     book (437.5pt x 685.0pt), from {spec_md}"
        assert checked == [(page.BOOK.text_width_pt, page.BOOK.text_height_pt)]

    def test_the_same_figure_outside_a_book_fits_the_article(self, tmp_path, checked, capsys):
        figure = tmp_path / "flow.tex"
        figure.write_text(ONE_PICTURE, encoding="utf-8")

        assert cli.main(["check", str(figure)]) == 0

        out = capsys.readouterr().out
        assert "size-width" not in out
        assert out.splitlines()[1].startswith("page     article (453.0pt x 700.5pt), not under ")
        assert checked == [(page.ARTICLE.text_width_pt, page.ARTICLE.text_height_pt)]

    def test_page_names_the_page_over_the_path(self, isolated_config, checked, capsys):
        figure = self._book_figure(isolated_config)

        assert cli.main(["check", str(figure), "--page", "article"]) == 0

        out = capsys.readouterr().out
        assert "size-width" not in out
        assert out.splitlines()[1] == "page     article (453.0pt x 700.5pt), --page"

    def test_width_overrides_the_pages_width_alone(self, isolated_config, checked, capsys):
        figure = self._book_figure(isolated_config)

        assert cli.main(["check", str(figure), "--width", "500"]) == 0

        assert "size-width" not in capsys.readouterr().out
        assert checked == [(500.0, page.BOOK.text_height_pt)]

    def test_json_carries_the_page(self, isolated_config, checked, capsys):
        figure = self._book_figure(isolated_config)

        assert cli.main(["check", str(figure), "--width", "500", "--json"]) == 0

        body = json.loads(capsys.readouterr().out)
        assert body["width_pt"] == 500.0
        assert body["page"] == {
            "name": "book",
            "text_width_pt": page.BOOK.text_width_pt,
            "text_height_pt": page.BOOK.text_height_pt,
            "why": f"from {isolated_config.SPECS_DIR / 'twins' / 'spec.md'}, width from --width",
        }

    def test_the_text_is_rendered_from_the_printed_document(self, isolated_config, checked, capsys):
        figure = self._book_figure(isolated_config)
        document = assert_same_dict("figure check", [str(figure)], capsys)
        assert document["page"]["name"] == "book"

    def test_an_unknown_page_is_a_usage_error(self, tmp_path):
        with pytest.raises(SystemExit) as exit_info:
            cli.main(["check", str(tmp_path / "fig.tex"), "--page", "a6"])

        assert exit_info.value.code == 2


class TestLayoutFlag:
    def test_a_layout_with_a_reference_file_is_taken(self):
        args = cli.build_parser().parse_args(["check", "f.tex", "--layout", "pipeline"])

        assert args.layout == "pipeline"

    def test_the_default_is_the_figures_own_line(self):
        assert cli.build_parser().parse_args(["check", "f.tex"]).layout == ""

    def test_a_layout_with_no_reference_file_is_a_usage_error(self, tmp_path):
        with pytest.raises(SystemExit) as exit_info:
            cli.main(["check", str(tmp_path / "fig.tex"), "--layout", "no-such-layout"])

        assert exit_info.value.code == 2

    @pytest.mark.slow
    @needs_tikz
    def test_it_reaches_the_report(self, capsys):
        assert cli.main(["check", str(FIXTURES / "tight.tex"), "--layout", "map"]) == 0
        assert "map reference" in capsys.readouterr().out
