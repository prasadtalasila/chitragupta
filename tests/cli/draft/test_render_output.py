import sys

from chitragupta.cli.draft import render as _cli
from tests.conftest import content_draft


class TestRenderMarkdown:
    def test_a_citekey_missing_from_the_ledger_is_reported_not_raised(
        self, isolated_config, ledger_con, tmp_path, capsys, monkeypatch
    ):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Body [@never_synced_2024].\n")

        monkeypatch.setattr(sys, "argv", ["render_output.py", str(draft), "--format", "md"])
        rc = _cli.main()
        out = capsys.readouterr().out

        assert rc == 1
        assert "[error]" in out
        assert "never_synced_2024" in out
