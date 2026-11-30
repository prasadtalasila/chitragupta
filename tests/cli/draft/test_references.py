import sys

import pytest

from chitragupta.cli.draft import references
from chitragupta.core.corpus import ledger

from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import content_draft, make_reference, run_python


class TestMainCli:
    def test_success_prints_result_and_returns_0(
        self, isolated_config, tmp_path, capsys, monkeypatch
    ):
        con = ledger.connect()
        ledger.upsert_reference(con, make_reference(citekey="smith2024"))
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@smith2024]\n")

        monkeypatch.setattr(sys, "argv", ["references.py", str(draft)])
        rc = references.main()
        out = capsys.readouterr().out
        assert rc == 0
        assert "wrote References section" in out

    def test_missing_citekey_prints_error_and_returns_1(
        self, isolated_config, ledger_con, tmp_path, capsys, monkeypatch
    ):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@fabricated2024]\n")

        monkeypatch.setattr(sys, "argv", ["references.py", str(draft)])
        rc = references.main()
        err = capsys.readouterr().err
        assert rc == 1
        assert "[error]" in err
        assert "fabricated2024" in err

    def test_runs_with_bare_system_python3(self, system_python, isolated_config, tmp_path):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Citing [@smith2024] here.\n")

        result = run_python(
            "-m",
            "chitragupta.draft",
            "references",
            str(draft),
            python=system_python,
            env={"PATH": "/usr/bin:/bin", "CONTENT_DIR": str(isolated_config.CONTENT_DIR)},
        )
        assert result.returncode == 0, result.stderr
        assert "wrote References section" in result.stdout


class TestInputsAreConfinedToContent:
    def test_the_cli_reports_it_rather_than_raising(
        self, isolated_config, tmp_path, monkeypatch, capsys
    ):
        loose = tmp_path / "loose.md"
        loose.write_text("A claim [@a_2024].\n")
        monkeypatch.setattr(sys, "argv", ["references.py", str(loose)])

        rc = references.main()

        assert rc == 1
        assert "outside the content directory" in capsys.readouterr().err


PAYLOADS = [
    {"path": "/p/content/draft.md", "citekeys": []},
    {"path": "/p/content/draft.md", "citekeys": ["a_2024", "b_2024"]},
]


class TestRenderText:
    @pytest.mark.parametrize("payload", PAYLOADS)
    def test_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(references.render_text, payload, tmp_path, monkeypatch)

    def test_says_what_it_wrote_or_that_nothing_was_cited(self):
        nothing, written = (references.render_text(p) for p in PAYLOADS)
        assert nothing == "/p/content/draft.md: no citekeys cited -- nothing to do\n"
        assert written == "/p/content/draft.md: wrote References section with 2 citekey(s)\n"

    def test_the_text_is_what_main_prints(self, isolated_config, capsys):
        con = ledger.connect()
        ledger.upsert_reference(con, make_reference(citekey="smith2024"))
        con.close()
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@smith2024]\n", encoding="utf-8")

        assert references.main([str(draft)]) == 0

        expected = references.render_text(references.build_references(str(draft)))
        assert capsys.readouterr().out == expected


class TestRefusals:
    def test_no_ledger_is_an_error_line(self, isolated_config, capsys):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@smith2024]\n", encoding="utf-8")

        assert references.main([str(draft)]) == 1

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith("[error] No ledger at")

    def test_a_missing_key_is_printed_as_the_keyerror_was(
        self, isolated_config, ledger_con, capsys
    ):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@fabricated2024]\n", encoding="utf-8")

        assert references.main([str(draft)]) == 1

        assert capsys.readouterr().err.startswith("[error] '")
