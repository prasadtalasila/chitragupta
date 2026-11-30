import io
import json

import pytest

from chitragupta.cli.draft import tldr as tldr_cli
from chitragupta.core import config
from chitragupta.core.draft import tldr

from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import add_item, run_python
from tests.core.draft.test_tldr import ABSTRACT_BODY, _passage_sidecar


class TestCLI:
    def test_show_refuses_a_citekey_that_climbs_out_of_the_tldr_directory(self, ledger_con, capsys):
        outside = config.TLDR_DIR.parent / "outside.json"
        outside.write_text(json.dumps({"summary": "SECRET"}), encoding="utf-8")
        assert tldr_cli.main(["show", "../outside"]) == 1
        captured = capsys.readouterr()
        assert "SECRET" not in captured.out + captured.err
        assert "cannot name a file" in captured.err

    def test_write_reads_stdin_and_reports_the_path(self, ledger_con, monkeypatch, capsys):
        add_item("smith2024", "Original parsed text.")
        monkeypatch.setattr("sys.stdin", io.StringIO("A summary from stdin.\n"))
        assert tldr_cli.main(["write", "smith2024"]) == 0
        assert "wrote" in capsys.readouterr().out
        assert tldr.read(ledger_con, "smith2024")["summary"] == "A summary from stdin."

    def test_show_prints_the_summary(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        assert tldr_cli.main(["show", "smith2024"]) == 0
        assert "A summary." in capsys.readouterr().out

    def test_show_flags_a_stale_summary_in_the_human_output(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        config.PARSED_DIR.joinpath("smith2024.txt").write_text("New text.", encoding="utf-8")
        assert tldr_cli.main(["show", "smith2024"]) == 0
        assert "STALE" in capsys.readouterr().out

    def test_show_json_includes_the_stale_flag(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        assert tldr_cli.main(["show", "smith2024", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["stale"] is False
        assert payload["source"] == "human"

    def test_show_with_no_sidecar_of_either_kind_exits_zero(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        assert tldr_cli.main(["show", "smith2024"]) == 0
        out = capsys.readouterr().out
        assert "cannot tell" in out and "docling" in out

    def test_show_names_the_paper_with_no_abstract(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar(
            "smith2024", [("1 Introduction", "section_header"), (ABSTRACT_BODY, "text")]
        )
        assert tldr_cli.main(["show", "smith2024"]) == 0
        assert "abstract not available" in capsys.readouterr().out

    def test_show_marks_an_extracted_abstract_as_the_authors_words(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar("smith2024", [("Abstract", "section_header"), (ABSTRACT_BODY, "text")])
        assert tldr_cli.main(["show", "smith2024"]) == 0
        out = capsys.readouterr().out
        assert "authors' own abstract" in out and ABSTRACT_BODY in out

    def test_show_json_carries_the_source_in_every_case(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        assert tldr_cli.main(["show", "smith2024", "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["source"] == "unknown"

    def test_write_of_an_unknown_citekey_is_a_refusal_not_a_traceback(
        self, ledger_con, monkeypatch, capsys
    ):
        monkeypatch.setattr("sys.stdin", io.StringIO("A summary.\n"))
        assert tldr_cli.main(["write", "bogus2099"]) == 1
        assert "[error]" in capsys.readouterr().err

    def test_no_subcommand_is_a_usage_error(self, ledger_con):
        with pytest.raises(SystemExit) as exc:
            tldr_cli.main([])
        assert exc.value.code == 2


class TestRunsWithBareSystemPython3:
    def test_write_and_show(self, system_python, isolated_config):
        add_item("smith2024", "Original parsed text.")
        env = {"PATH": "/usr/bin:/bin", "CONTENT_DIR": str(isolated_config.CONTENT_DIR)}

        written = run_python(
            "-m",
            "chitragupta.draft",
            "tldr",
            "write",
            "smith2024",
            python=system_python,
            input="A summary written under the bare interpreter.",
            env=env,
        )
        assert written.returncode == 0, written.stderr

        shown = run_python(
            "-m", "chitragupta.draft", "tldr", "show", "smith2024", python=system_python, env=env
        )
        assert shown.returncode == 0, shown.stderr
        assert "A summary written under the bare interpreter." in shown.stdout


SHOWN = [
    {"citekey": "k", "summary": None, "source": "unknown", "requested": "k"},
    {"citekey": "k", "summary": None, "source": "none", "requested": "k"},
    {"citekey": "k", "summary": "Words.", "source": "abstract", "stale": False, "requested": "k"},
    {
        "citekey": "a2024",
        "summary": "Mine.",
        "fingerprint": "f",
        "stale": True,
        "source": "human",
        "requested": "smith2024",
    },
]


class TestRenderText:
    @pytest.mark.parametrize("payload", SHOWN)
    def test_show_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(tldr_cli.render_show, payload, tmp_path, monkeypatch)

    def test_write_renders_from_its_payload(self, tmp_path, monkeypatch):
        payload = {"path": "/p/content/tldr/k.json"}
        assert_renders_from_its_payload(tldr_cli.render_write, payload, tmp_path, monkeypatch)
        assert tldr_cli.render_write(payload) == "wrote /p/content/tldr/k.json\n"

    def test_show_names_the_citekey_asked_for(self):
        assert tldr_cli.render_show(SHOWN[3]) == (
            "smith2024 [STALE -- re-parsed since this was written]: Mine.\n"
        )

    @pytest.mark.parametrize("flags", [[], ["--json"]])
    def test_show_prints_what_the_payload_renders(self, ledger_con, capsys, flags):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")

        assert tldr_cli.main(["show", "smith2024", *flags]) == 0
        printed = capsys.readouterr().out

        payload = tldr.build_tldr_show("smith2024")
        shown = {key: value for key, value in payload.items() if key != "requested"}
        expected = json.dumps(shown, indent=2, sort_keys=True) + "\n"
        assert printed == (expected if flags else tldr_cli.render_show(payload))

    def test_write_prints_what_the_payload_renders(self, ledger_con, monkeypatch, capsys):
        add_item("smith2024", "Original parsed text.")
        monkeypatch.setattr("sys.stdin", io.StringIO("A summary.\n"))

        assert tldr_cli.main(["write", "smith2024"]) == 0

        expected = f"wrote {tldr.sidecar_path('smith2024')}\n"
        assert capsys.readouterr().out == expected


class TestTheJsonKeepsItsKeys:
    def test_the_requested_citekey_is_not_printed_yet(self, ledger_con, capsys):
        add_item("smith2024", "Original parsed text.")
        assert tldr_cli.main(["show", "smith2024", "--json"]) == 0
        assert sorted(json.loads(capsys.readouterr().out)) == [
            "citekey",
            "command",
            "notes",
            "source",
            "summary",
            "verb",
            "version",
        ]
        assert tldr.NOT_YET_PRINTED == ("requested",)

    def test_a_sidecar_naming_another_citekey_is_shown_under_the_one_asked(
        self, ledger_con, capsys
    ):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        sidecar = tldr.sidecar_path("smith2024")
        stored = json.loads(sidecar.read_text(encoding="utf-8"))
        sidecar.write_text(json.dumps({**stored, "citekey": "a2024"}), encoding="utf-8")

        assert tldr_cli.main(["show", "smith2024"]) == 0
        assert capsys.readouterr().out == "smith2024: A summary.\n"
