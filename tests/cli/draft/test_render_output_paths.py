import sys

from chitragupta.cli.draft import render as _cli


class TestOutputDir:
    def test_the_cli_reports_an_escaping_directory_rather_than_raising(
        self, isolated_config, tmp_path, monkeypatch, capsys
    ):
        outside = tmp_path / "outside"
        outside.mkdir()
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        link = isolated_config.CONTENT_DIR / "linked-rendered"
        link.symlink_to(outside, target_is_directory=True)
        monkeypatch.setattr(isolated_config, "RENDERED_DIR", link)

        draft = isolated_config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True)
        draft.write_text("# T\n")
        monkeypatch.setattr(sys, "argv", ["render_output.py", str(draft), "--format", "md"])

        rc = _cli.main()

        assert rc == 1
        assert "[error]" in capsys.readouterr().out
