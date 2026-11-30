import json

from chitragupta.cli.corpus import discover

from tests.core.corpus.test_discover import prepare


class TestCli:
    def test_app_flag_writes_the_directory_and_reports_it(self, isolated_config, tmp_path, capsys):
        prepare(isolated_config)
        app_dir = tmp_path / "app"
        assert discover.main(["--app", str(app_dir)]) == 0
        assert (app_dir / "index.html").is_file()
        assert str(app_dir) in capsys.readouterr().out

    def test_app_flag_honours_json_like_html_does(self, isolated_config, tmp_path, capsys):
        prepare(isolated_config)
        app_dir = tmp_path / "app"
        assert discover.main(["--app", str(app_dir), "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["written"] == str(app_dir)

    def test_a_missing_artefact_is_a_refusal_not_a_traceback(
        self, isolated_config, tmp_path, capsys
    ):
        assert discover.main(["--app", str(tmp_path / "app")]) == 1
        assert "enrich" in capsys.readouterr().err

    def test_an_unwritable_target_exits_one_naming_the_path(
        self, isolated_config, tmp_path, capsys
    ):
        prepare(isolated_config)
        blocked = tmp_path / "blocked"
        blocked.write_text("a file where the directory should go", encoding="utf-8")
        assert discover.main(["--app", str(blocked)]) == 1
        assert str(blocked) in capsys.readouterr().err
