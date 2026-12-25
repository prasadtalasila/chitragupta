import json
import shlex
import sqlite3

import pytest

from chitragupta.cli.draft import gate
from chitragupta.core.draft import citation_gate
from chitragupta.core.corpus import ledger

from tests.conftest import add_citable, content_draft, make_reference, run_python, synced
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.ledger_faults import damage_past_the_header, leave_hot_journal


class TestRun:
    def test_empty_ledger_warns_and_fails(self, isolated_config, tmp_path, capsys):
        ledger.connect().close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n")

        rc = gate.main([str(path)])
        captured = capsys.readouterr()

        assert rc == 1
        assert "WARNING: ledger is empty" in captured.err
        assert "FAIL" in captured.out
        assert "@smith2024 not found in ledger" in captured.out

    def test_known_citekey_passes(self, isolated_config, tmp_path, capsys):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()

        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n")
        rc = gate.main([str(path)])
        out = capsys.readouterr().out

        assert rc == 0
        assert "OK" in out
        assert "1 citation(s), all verified" in out

    def test_multiple_files_mixed_result(self, isolated_config, tmp_path, capsys):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()

        good = content_draft(isolated_config, "good.md")
        good.write_text("[@smith2024]\n")
        bad = content_draft(isolated_config, "bad.md")
        bad.write_text("[@fabricated2024]\n")

        rc = gate.main([str(good), str(bad)])
        out = capsys.readouterr().out

        assert rc == 1
        assert f"OK    {good}" in out
        assert f"FAIL  {bad}" in out


class TestAKeyGoneFromTheBibIsNotCitable:
    def test_a_stale_key_fails_saying_what_to_do(self, renamed_corpus, capsys):
        assert synced() == 0
        capsys.readouterr()
        path = content_draft(renamed_corpus, "draft.md")
        path.write_text("Old [@lehner_pattern_2023-1].\n\nNew [@lehner_pattern_2023].\n")

        rc = gate.main([str(path)])
        out = capsys.readouterr().out

        assert rc == 1
        assert "1 unresolved citekey(s)" in out
        assert (
            f"{path}:1: @lehner_pattern_2023-1 is no longer in the bib file: the last sync found "
            "it gone. Its ledger row is kept, so nothing is lost -- if the export was cut short, "
            "export again and run sync; if the paper has a new key, run `chitragupta draft "
            "dossier apply-renames` on this draft" in out
        )
        assert "not found in ledger" not in out
        assert "no parsed PDF" not in out

    def test_json_carries_the_stale_status(self, renamed_corpus, capsys):
        assert synced() == 0
        capsys.readouterr()
        path = content_draft(renamed_corpus, "draft.md")
        path.write_text("Old [@lehner_pattern_2023-1].\n")

        assert gate.main(["--json", str(path)]) == 1
        document = json.loads(capsys.readouterr().out)
        assert document["files"][0]["unknown"] == [
            {"line": 1, "citekey": "lehner_pattern_2023-1", "status": "stale"}
        ]

    def test_a_pruned_key_is_plainly_not_in_the_ledger(self, renamed_corpus, capsys):
        assert synced(remove_stale=True) == 0
        capsys.readouterr()
        path = content_draft(renamed_corpus, "draft.md")
        path.write_text("Old [@lehner_pattern_2023-1].\n")

        assert gate.main([str(path)]) == 1
        assert "@lehner_pattern_2023-1 not found in ledger" in capsys.readouterr().out


class TestUnparsedRowsAreNotCitable:
    @pytest.mark.parametrize("status", ["no_pdf", "discovered", "parse_failed"])
    def test_an_unparsed_key_fails_naming_its_status(
        self, isolated_config, tmp_path, capsys, status
    ):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.execute("UPDATE items SET status = ? WHERE citekey = 'smith2024'", (status,))
        con.commit()
        con.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("Intro.\n\nA web page describes the tool [@smith2024].\n")

        rc = gate.main([str(path)])
        out = capsys.readouterr().out

        assert rc == 1
        assert (
            f"{path}:3: @smith2024 is in the ledger but has no parsed PDF (status {status})" in out
        )
        assert "not found in ledger" not in out

    def test_an_absent_key_keeps_its_own_message(self, isolated_config, capsys):
        con = ledger.connect()
        ledger.upsert_reference(con, make_reference(citekey="smith2024"))
        con.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024] and [@fabricated2024]\n")

        assert gate.main([str(path)]) == 1
        out = capsys.readouterr().out
        assert "@fabricated2024 not found in ledger -- not sourced from bib sync" in out
        assert "@smith2024 is in the ledger but has no parsed PDF (status no_pdf)" in out
        assert "2 unresolved citekey(s)" in out

    def test_a_ledger_of_only_unparsed_rows_warns_no_parsed_source(self, isolated_config, capsys):
        con = ledger.connect()
        ledger.upsert_reference(con, make_reference(citekey="smith2024"))
        con.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n")

        assert gate.main([str(path)]) == 1
        err = capsys.readouterr().err
        assert "ledger holds no parsed source" in err
        assert "ledger is empty" not in err


class TestLedgerItCannotRead:
    @staticmethod
    def _gate(cfg, text, capsys):
        path = content_draft(cfg, "drafts/draft.md")
        path.write_text(text)
        rc = gate.main([str(path)])
        return rc, capsys.readouterr()

    @staticmethod
    def _assert_no_verdict(captured):
        assert captured.out == ""  # no OK or FAIL line to mistake for one
        assert captured.err.startswith(
            "ERROR: the citation gate could not read the ledger, so no citekey was checked."
        )
        assert "not a verdict on any draft (exit 3)" in captured.err

    def test_a_hot_journal_exits_3_with_its_cause(self, isolated_config, capsys):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        journal = leave_hot_journal(isolated_config.LEDGER_PATH)
        rc, captured = self._gate(isolated_config, "[@someFabricatedKey2099]\n", capsys)
        assert rc == 3
        self._assert_no_verdict(captured)
        assert journal.name in captured.err
        assert "chitragupta.corpus sync" in captured.err

    def test_a_ledger_needing_a_sync_exits_3_even_for_a_citation_free_draft(
        self, isolated_config, capsys
    ):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        raw = sqlite3.connect(isolated_config.LEDGER_PATH)
        raw.execute("CREATE TABLE items (citekey TEXT PRIMARY KEY)")
        raw.close()
        rc, captured = self._gate(isolated_config, "No citations here.\n", capsys)
        assert rc == 3
        self._assert_no_verdict(captured)
        assert "predates this version's schema" in captured.err

    def test_a_ledger_damaged_past_its_header_exits_3(self, isolated_config, capsys):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        rc, captured = self._gate(isolated_config, "[@smith2024]\n", capsys)
        assert rc == 3
        self._assert_no_verdict(captured)
        assert "damaged" in captured.err

    def test_the_usage_documents_exit_3(self):
        assert "3 = the ledger could not be read" in gate.usage()

    def test_the_usage_gives_the_file_argument_its_invocation_help(self):
        (paths,) = citation_gate.INVOCATION.arguments
        assert paths.help
        assert f"  FILE...     {paths.help}\n" in gate.usage()


class TestDeadLauncherWarning:
    @staticmethod
    def draft(cfg) -> str:
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        path = content_draft(cfg, "draft.md")
        path.write_text("A claim [@smith2024].\n", encoding="utf-8")
        return str(path)

    def test_a_dead_launcher_is_warned_about_without_changing_the_verdict(
        self, isolated_config, monkeypatch, capsys
    ):
        monkeypatch.setattr(
            citation_gate.gate_liveness.launcher_configs,
            "faults",
            lambda root: [
                ".claude/settings.json: `python` is not on an absolute PATH entry, so a hook cannot start."
            ],
        )
        rc = gate.main([self.draft(isolated_config)])
        captured = capsys.readouterr()

        assert rc == 0
        assert "OK" in captured.out
        assert "`python` is not on an absolute PATH entry" in captured.err
        assert "docs/HOOKS.md" in captured.err
        assert "WARNING" not in captured.out, "the verdict stream stays the verdict"

    def test_a_sound_launcher_says_nothing(self, isolated_config, monkeypatch, capsys):
        monkeypatch.setattr(citation_gate.gate_liveness.launcher_configs, "faults", lambda root: [])
        assert gate.main([self.draft(isolated_config)]) == 0
        assert capsys.readouterr().err == ""


class TestCliEntrypoint:
    def test_no_args_prints_usage_and_exits_2(self, isolated_config):
        result = run_python("-m", "chitragupta.draft", "gate")
        assert result.returncode == 2
        assert "Usage:" in result.stderr

    @pytest.mark.parametrize("flag", ["-h", "--help"])
    def test_help_prints_usage_and_exits_0(self, isolated_config, flag):
        result = run_python("-m", "chitragupta.draft", "gate", flag)
        assert result.returncode == 0
        assert "Usage:" in result.stdout
        assert "Traceback" not in result.stderr

    def test_a_missing_file_is_a_refusal_not_a_traceback(self, isolated_config):
        missing = isolated_config.CONTENT_DIR / "drafts" / "no-such-draft.md"

        result = run_python("-m", "chitragupta.draft", "gate", str(missing))

        assert result.returncode == 2
        assert result.stdout == ""
        assert result.stderr == f"gate: no such file: {missing}\n"

    def test_no_args_in_process_is_the_same_usage_error(self, isolated_config, capsys):
        assert gate.main([]) == 2
        assert "Usage:" in capsys.readouterr().err

    @pytest.mark.parametrize("flag", ["-h", "--help"])
    def test_help_in_process_is_the_same_answer(self, isolated_config, capsys, flag):
        assert gate.main([flag]) == 0
        assert "Usage:" in capsys.readouterr().out

    def test_gate_help_reads_like_click(self, isolated_config):
        out = run_python("-m", "chitragupta.draft", "gate", "--help").stdout
        assert out.startswith(
            "Usage: python -m chitragupta.draft gate [OPTIONS] FILE...\n\n  Fail if"
        )
        assert out.endswith(
            "\nOptions:\n  -h, --help  Show this message and exit.\n"
            "  --json      Machine-readable output\n"
        )

    def test_runs_with_bare_system_python3_no_bibtexparser(
        self, system_python, isolated_config, tmp_path
    ):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@smith2024]\n")

        result = run_python(
            "-m",
            "chitragupta.draft",
            "gate",
            str(draft),
            python=system_python,
            env={"PATH": "/usr/bin:/bin", "CONTENT_DIR": str(isolated_config.CONTENT_DIR)},
        )
        assert "bibtexparser" not in (result.stderr or "").lower()
        assert result.returncode == 0, result.stderr
        assert "OK" in result.stdout


class TestInputsAreConfinedToContent:
    def test_a_draft_outside_the_content_directory_is_refused(
        self, isolated_config, tmp_path, capsys
    ):
        loose = tmp_path / "loose.md"
        loose.write_text("A claim [@a_2024].\n")

        rc = gate.main([str(loose)])

        out = capsys.readouterr().out
        assert rc == 1
        assert "outside the content directory" in out
        assert str(loose) in out

    def test_one_bad_path_does_not_stop_the_others_being_checked(
        self, isolated_config, tmp_path, capsys
    ):
        con = ledger.connect()
        add_citable(con, "a_2024")
        con.close()
        good = isolated_config.CONTENT_DIR / "drafts" / "good.md"
        good.parent.mkdir(parents=True)
        good.write_text("A claim [@a_2024].\n")
        loose = tmp_path / "loose.md"
        loose.write_text("A claim [@a_2024].\n")

        rc = gate.main([str(loose), str(good)])

        out = capsys.readouterr().out
        assert rc == 1
        assert "outside the content directory" in out
        assert f"OK    {good}" in out

    def test_a_draft_anywhere_under_content_is_accepted(self, isolated_config, capsys):
        con = ledger.connect()
        add_citable(con, "a_2024")
        con.close()
        scratch = isolated_config.CONTENT_DIR / "scratch" / "notes.md"
        scratch.parent.mkdir(parents=True)
        scratch.write_text("A claim [@a_2024].\n")

        assert gate.main([str(scratch)]) == 0
        assert "OK" in capsys.readouterr().out


GATE_PAYLOAD = {
    "problem": None,
    "files": [
        {"path": "drafts/a.md", "ok": True, "citations": 2, "unknown": [], "outside": None},
        {
            "path": "drafts/b.md",
            "ok": False,
            "citations": 3,
            "unknown": [
                {"line": 4, "citekey": "fabricated2024", "status": None},
                {"line": 9, "citekey": "smith2024", "status": "no_pdf"},
            ],
            "outside": None,
        },
        {"path": "/tmp/x.md", "ok": False, "citations": 0, "unknown": [], "outside": "outside"},
    ],
}


class TestRenderText:
    def test_renders_from_its_payload(self, tmp_path, monkeypatch):
        assert_renders_from_its_payload(gate.render_text, GATE_PAYLOAD, tmp_path, monkeypatch)

    def test_renders_each_file_in_the_gates_words(self):
        assert gate.render_text(GATE_PAYLOAD) == (
            "OK    drafts/a.md: 2 citation(s), all verified against the ledger.\n"
            "FAIL  drafts/b.md: 2 unresolved citekey(s):\n"
            "        drafts/b.md:4: @fabricated2024 not found in ledger -- not sourced from "
            "bib sync\n"
            "        drafts/b.md:9: @smith2024 is in the ledger but has no parsed PDF "
            "(status no_pdf) -- attach its PDF in Zotero and run sync again\n"
            "FAIL  /tmp/x.md: outside\n"
        )

    def test_the_text_is_what_main_prints(self, isolated_config, tmp_path, capsys):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        good = content_draft(isolated_config, "good.md")
        good.write_text("[@smith2024]\n", encoding="utf-8")
        bad = content_draft(isolated_config, "bad.md")
        bad.write_text("[@fabricated2024]\n", encoding="utf-8")
        loose = tmp_path / "loose.md"
        loose.write_text("x\n", encoding="utf-8")
        argv = [str(good), str(bad), str(loose)]

        assert gate.main(argv) == 1
        printed = capsys.readouterr().out

        assert printed == gate.render_text(citation_gate.build_gate(argv))


class TestMain:
    def test_a_missing_file_exits_2_naming_it_and_checks_nothing(self, isolated_config, capsys):
        good = content_draft(isolated_config, "good.md")
        good.write_text("No citations.\n", encoding="utf-8")
        missing = isolated_config.CONTENT_DIR / "missing.md"

        assert gate.main([str(good), str(missing)]) == 2

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"gate: no such file: {missing}\n"

    def test_each_missing_file_is_one_line_on_stderr(self, isolated_config, tmp_path, capsys):
        good = content_draft(isolated_config, "good.md")
        good.write_text("No citations.\n", encoding="utf-8")
        missing = isolated_config.CONTENT_DIR / "drafts" / "missing.md"
        nowhere = tmp_path / "nowhere.md"

        assert gate.main([str(missing), str(good), str(nowhere)]) == 2

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"gate: no such file: {missing}\ngate: no such file: {nowhere}\n"

    def test_a_missing_file_wins_over_an_unreadable_ledger(self, isolated_config, capsys):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        missing = isolated_config.CONTENT_DIR / "missing.md"

        assert gate.main([str(missing)]) == 2

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"gate: no such file: {missing}\n"

    def test_an_unreadable_ledger_is_its_refusal_and_nothing_on_stdout(
        self, isolated_config, capsys
    ):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        path = content_draft(isolated_config, "draft.md")
        path.write_text("x\n", encoding="utf-8")

        assert gate.main([str(path)]) == ledger.EXIT_UNREADABLE
        captured = capsys.readouterr()

        assert captured.out == ""
        assert captured.err.startswith(gate.COULD_NOT_READ + "The ledger at ")


class TestJson:
    @staticmethod
    def _drafts(cfg, tmp_path):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        good = content_draft(cfg, "good.md")
        good.write_text("[@smith2024]\n", encoding="utf-8")
        bad = content_draft(cfg, "bad.md")
        bad.write_text("[@fabricated2024]\n", encoding="utf-8")
        loose = tmp_path / "loose.md"
        loose.write_text("x\n", encoding="utf-8")
        return good, bad, loose

    @pytest.mark.parametrize(
        "picked, code", [((0,), 0), ((1,), 1), ((0, 1, 2), 1)], ids=["pass", "fail", "mixed"]
    )
    def test_each_verdict_prints_the_document_its_text_renders_from(
        self, isolated_config, tmp_path, capsys, picked, code
    ):
        drafts = self._drafts(isolated_config, tmp_path)
        argv = [str(drafts[index]) for index in picked]
        document = assert_same_dict("draft gate", argv, capsys)
        assert document["verb"] == "draft gate"
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.draft", "gate", *argv, "--json"]
        )
        assert [checked["path"] for checked in document["files"]] == argv
        assert gate.main([*argv, "--json"]) == code

    def test_the_flag_may_come_first_and_is_recorded_last(self, isolated_config, tmp_path, capsys):
        good, bad, _ = self._drafts(isolated_config, tmp_path)
        assert gate.main(["--json", str(good), str(bad)]) == 1
        document = json.loads(capsys.readouterr().out)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.draft", "gate", str(good), str(bad), "--json"]
        )

    def test_with_no_ledger_the_warning_is_a_note_and_still_on_stderr(
        self, isolated_config, capsys
    ):
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n", encoding="utf-8")
        assert gate.main([str(path), "--json"]) == 1
        captured = capsys.readouterr()
        document = json.loads(captured.out)
        assert document["problem"] == " ".join(str(ledger.NoLedger()).split("\n"))
        assert captured.err == "".join(f"{note}\n" for note in document["notes"])
        assert document["notes"][0].startswith("WARNING: No ledger at ")

    def test_no_file_is_still_a_usage_error_with_nothing_on_stdout(self, isolated_config, capsys):
        assert gate.main(["--json"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == gate.usage() + "\n"

    def test_help_beside_the_flag_is_still_help(self, isolated_config, capsys):
        assert gate.main(["--json", "--help"]) == 0
        assert capsys.readouterr().out == gate.usage() + "\n"

    def test_a_missing_file_is_a_not_found_document_exit_2(self, isolated_config, capsys):
        missing = isolated_config.CONTENT_DIR / "missing.md"
        assert gate.main([str(missing), "--json"]) == 2
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft gate", "not_found", 2)
        assert document["refusal"]["message"] == f"gate: no such file: {missing}"
        assert captured.err == f"gate: no such file: {missing}\n"

    def test_an_unreadable_ledger_is_its_document_exit_3(self, isolated_config, capsys):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        path = content_draft(isolated_config, "draft.md")
        path.write_text("x\n", encoding="utf-8")
        assert gate.main([str(path), "--json"]) == ledger.EXIT_UNREADABLE
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft gate", "unreadable_ledger", 3)
        assert captured.err == gate.COULD_NOT_READ + document["refusal"]["message"] + "\n"

    def test_a_ledger_needing_a_sync_is_its_document_exit_3(self, isolated_config, capsys):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        raw = sqlite3.connect(isolated_config.LEDGER_PATH)
        raw.execute("CREATE TABLE items (citekey TEXT PRIMARY KEY)")
        raw.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("x\n", encoding="utf-8")
        assert gate.main([str(path), "--json"]) == 3
        refusal_in(capsys.readouterr().out, "draft gate", "stale_ledger", 3)

    def test_runs_with_bare_system_python3(self, system_python, isolated_config):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@smith2024]\n", encoding="utf-8")
        result = run_python(
            "-m",
            "chitragupta.draft",
            "gate",
            str(draft),
            "--json",
            python=system_python,
            env={"PATH": "/usr/bin:/bin", "CONTENT_DIR": str(isolated_config.CONTENT_DIR)},
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["files"][0]["ok"] is True
