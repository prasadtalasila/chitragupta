import pytest

from chitragupta.cli.draft import retrieve
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core import acronyms

from tests.conftest import add_citable, make_reference, parsed_file
from tests.kits.draft import retrieval_cost


class TestOneQueryOneSetOfTerms:
    def test_the_cli_logs_the_expansion_evidence_actually_used(self, acronym_corpus, capsys):
        from chitragupta.core.draft import dossier

        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")
        argv = ["evidence", "DT", "--citekey", "a2024", "--log", str(draft)]
        assert retrieve.main(argv) == 0
        captured = capsys.readouterr()
        assert "acronym expansion added: dt -> digital twin" in captured.err
        assert "no passage matches" not in captured.out
        row = (dossier.dossier_dir(draft) / "retrieval.md").read_text().rstrip().splitlines()[-1]
        assert [c.strip() for c in row.strip().strip("|").split("|")][8] == "dt -> digital twin"


class TestSpellingCorrection:
    def test_the_cli_notes_and_logs_the_correction(self, typo_corpus, spelling_on, capsys):
        from chitragupta.core.draft import dossier

        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")
        assert retrieve.main(["search", "strucutral", "--log", str(draft)]) == 0
        captured = capsys.readouterr()
        assert "[note] spelling: searched 'structural' for 'strucutral'" in captured.err
        assert "spelling" not in captured.out
        row = (dossier.dossier_dir(draft) / "retrieval.md").read_text().rstrip().splitlines()[-1]
        assert [c.strip() for c in row.strip().strip("|").split("|")][8] == (
            "strucutral ~> structural"
        )


class TestCli:
    def _seed(self, con, tmp_path):
        parsed = parsed_file("a2024")
        parsed.write_text("padding " * 50 + "digital twin architecture patterns catalog")
        add_citable(con, "a2024", title="Twin Patterns")
        ledger.mark_parsed(con, "a2024", parsed)

    def test_search_prints_candidates_and_points_at_evidence(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "digital twin architecture"]) == 0
        out = capsys.readouterr().out
        assert "a2024" in out
        assert "evidence --citekey" in out
        assert "characters returned" in out

    def test_search_notes_what_acronym_expansion_added(
        self, ledger_con, tmp_path, capsys, monkeypatch
    ):
        self._seed(ledger_con, tmp_path)
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {"DT": "digital twin"})
        assert retrieve.main(["search", "DT patterns"]) == 0
        captured = capsys.readouterr()
        assert "acronym expansion added: dt -> digital twin" in captured.err
        assert "acronym expansion" not in captured.out

    def test_search_says_nothing_when_expansion_is_off(
        self, ledger_con, tmp_path, capsys, monkeypatch
    ):
        self._seed(ledger_con, tmp_path)
        monkeypatch.setattr(config, "ACRONYM_EXPANSION", False)
        assert retrieve.main(["search", "DT patterns"]) == 0
        assert "acronym expansion" not in capsys.readouterr().err

    def test_the_logged_row_records_what_was_added(self, ledger_con, tmp_path, monkeypatch):
        from chitragupta.core.draft import dossier

        self._seed(ledger_con, tmp_path)
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {"DT": "digital twin"})
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert retrieve.main(["search", "DT patterns", "--log", str(draft)]) == 0
        logged = (dossier.dossier_dir(draft) / "retrieval.md").read_text()
        row = logged.rstrip().splitlines()[-1]
        assert [c.strip() for c in row.strip().strip("|").split("|")][8] == "dt -> digital twin"

    def test_evidence_prints_passages(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["evidence", "architecture patterns", "--citekey", "a2024"]) == 0
        assert "patterns" in capsys.readouterr().out

    def test_evidence_on_an_unknown_citekey_exits_nonzero(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["evidence", "x", "--citekey", "nope_2024"]) == 1
        assert "not in the ledger" in capsys.readouterr().err

    def test_search_says_nothing_about_parsed_text_that_is_there(
        self, ledger_con, tmp_path, capsys
    ):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "digital twin architecture"]) == 0
        assert "ranked on their title alone" not in capsys.readouterr().err

    @pytest.mark.parametrize("extra", [[], ["--y-prev", "earlier prose about twins"]])
    def test_search_notes_a_missing_parsed_file_on_every_run(
        self, ledger_con, tmp_path, capsys, extra
    ):
        self._seed(ledger_con, tmp_path)
        add_citable(ledger_con, "b2024", title="Twin Gone")
        ledger.mark_parsed(ledger_con, "b2024", parsed_file("b2024"))  # never written
        for _ in range(2):
            assert retrieve.main(["search", "digital twin", *extra]) == 0
            captured = capsys.readouterr()
            assert "[note] 1 parsed source(s)" in captured.err
            assert "chitragupta.corpus sync" in captured.err
            assert "title alone" not in captured.out

    def test_no_ledger_exits_nonzero_with_the_fix(self, isolated_config, capsys):
        assert retrieve.main(["search", "anything"]) == 1
        assert "chitragupta.corpus sync" in capsys.readouterr().err

    def test_no_results_is_not_an_error(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "quantum chromodynamics"]) == 0
        assert "No results." in capsys.readouterr().out

    def test_a_query_of_only_short_terms_warns_why_it_is_empty(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "x y"]) == 0
        err = capsys.readouterr().err
        assert "too short to search on" in err
        assert "x" in err
        assert "y" in err

    def test_a_mixed_query_still_warns_about_its_dropped_short_terms(
        self, ledger_con, tmp_path, capsys
    ):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "x digital twin architecture"]) == 0
        err = capsys.readouterr().err
        assert "too short to search on (dropped): x" in err

    def test_a_two_character_query_word_no_longer_warns(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "AI digital twin architecture"]) == 0
        assert "too short to search on" not in capsys.readouterr().err

    def test_a_query_with_no_short_terms_does_not_warn(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "digital twin architecture"]) == 0
        assert "too short to search on" not in capsys.readouterr().err

    def test_evidence_also_warns_about_a_short_term(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        retrieve.main(["evidence", "x patterns", "--citekey", "a2024"])
        assert "too short to search on (dropped): x" in capsys.readouterr().err

    def test_evidence_with_no_matching_passage_is_not_an_error(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["evidence", "quantum chromodynamics", "--citekey", "a2024"]) == 0
        out = capsys.readouterr().out
        assert "a2024: no passage matches that query" in out
        assert "no parsed text" in out

    def test_log_records_the_call_in_the_dossier(self, ledger_con, tmp_path, capsys):
        from chitragupta.core.draft import dossier

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert retrieve.main(["search", "digital twin architecture", "--log", str(draft)]) == 0
        calls, chars = retrieval_cost(dossier.dossier_dir(draft))
        assert calls == 1
        assert chars > 0
        assert "Logged to" in capsys.readouterr().out

    def test_log_records_the_collection_the_search_was_scoped_to(
        self, ledger_con, tmp_path, capsys
    ):
        from chitragupta.core.draft import dossier
        from chitragupta.core.draft.dossier import _retrieval

        parsed = parsed_file("a2024")
        parsed.write_text("padding " * 50 + "digital twin architecture patterns catalog")
        ledger.upsert_reference(
            ledger_con,
            make_reference(citekey="a2024", title="Twin Patterns", collections=("Digital twins",)),
        )
        ledger.mark_parsed(ledger_con, "a2024", parsed)

        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert (
            retrieve.main(
                [
                    "search",
                    "digital twin architecture",
                    "--collection",
                    "Digital twins",
                    "--log",
                    str(draft),
                ]
            )
            == 0
        )
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("digital twin architecture", "Digital twins"),
        ]

    def test_evidence_log_records_no_collection(self, ledger_con, tmp_path, capsys):
        from chitragupta.core.draft import dossier
        from chitragupta.core.draft.dossier import _retrieval

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert (
            retrieve.main(["evidence", "digital twin", "--citekey", "a2024", "--log", str(draft)])
            == 0
        )
        assert _retrieval.recorded_queries_with_collection(dossier.dossier_dir(draft)) == [
            ("digital twin", ""),
        ]

    def test_log_records_the_origin_the_search_was_declared_with(self, ledger_con, tmp_path):
        from chitragupta.core.draft import dossier
        from chitragupta.core.draft.dossier import _retrieval

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert (
            retrieve.main(
                [
                    "search",
                    "digital twin architecture",
                    "--origin",
                    "declared",
                    "--log",
                    str(draft),
                ]
            )
            == 0
        )
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("digital twin architecture", "declared"),
        ]

    def test_log_records_the_section_a_search_was_run_for(self, ledger_con, tmp_path):
        from chitragupta.core.draft import dossier
        from chitragupta.core.draft.dossier import _retrieval

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")
        argv = ["search", "digital twin", "--section", "Background", "--log", str(draft)]
        assert retrieve.main(argv) == 0
        assert _retrieval.recorded_queries_with_section(dossier.dossier_dir(draft)) == {
            "digital twin": "Background"
        }

    def test_evidence_also_takes_origin(self, ledger_con, tmp_path):
        from chitragupta.core.draft import dossier
        from chitragupta.core.draft.dossier import _retrieval

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert (
            retrieve.main(
                [
                    "evidence",
                    "digital twin",
                    "--citekey",
                    "a2024",
                    "--origin",
                    "extended",
                    "--log",
                    str(draft),
                ]
            )
            == 0
        )
        assert _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft)) == [
            ("digital twin", "extended"),
        ]

    def test_an_invalid_origin_is_refused_by_argparse(self, ledger_con, tmp_path):
        with pytest.raises(SystemExit):
            retrieve.main(["search", "digital twin", "--origin", "invented"])

    def test_a_draft_outside_drafts_reports_but_does_not_fail_the_search(
        self, ledger_con, tmp_path, capsys
    ):
        self._seed(ledger_con, tmp_path)
        stray = tmp_path / "stray.md"
        stray.write_text("# s\n")
        assert retrieve.main(["search", "digital twin", "--log", str(stray)]) == 0
        captured = capsys.readouterr()
        assert "a2024" in captured.out
        assert "[not logged]" in captured.err

    def test_y_prev_widens_results_beyond_a_plain_search(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        greenhouse = parsed_file("b2024")
        greenhouse.write_text("padding " * 50 + "greenhouse actuator calibration drifted")
        add_citable(ledger_con, "b2024", title="Greenhouse Actuator")
        ledger.mark_parsed(ledger_con, "b2024", greenhouse)

        assert (
            retrieve.main(
                [
                    "search",
                    "digital twin architecture",
                    "--y-prev",
                    "the greenhouse actuator calibration drifted overnight",
                ]
            )
            == 0
        )
        out = capsys.readouterr().out
        assert "a2024" in out
        assert "b2024" in out

    def test_y_prev_truncation_is_reported(self, ledger_con, tmp_path, capsys):
        from chitragupta.core.corpus.retrieval import iterative as retrieval_iterative

        self._seed(ledger_con, tmp_path)
        long_prose = "digital twin " * 300
        assert retrieve.main(["search", "digital twin architecture", "--y-prev", long_prose]) == 0
        out = capsys.readouterr().out
        assert f"{retrieval_iterative.Y_PREV_MAX_CHARS} characters" in out

    def test_no_y_prev_flag_behaves_exactly_as_before(self, ledger_con, tmp_path, capsys):
        self._seed(ledger_con, tmp_path)
        assert retrieve.main(["search", "digital twin architecture"]) == 0
        assert "[note]" not in capsys.readouterr().out

    def test_log_records_reground_origin(self, ledger_con, tmp_path):
        from chitragupta.core.draft import dossier
        from chitragupta.core.draft.dossier import _retrieval

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        assert (
            retrieve.main(
                [
                    "search",
                    "digital twin architecture",
                    "--y-prev",
                    "hand-edited prose",
                    "--log",
                    str(draft),
                    "--origin",
                    "reground",
                ]
            )
            == 0
        )
        pairs = _retrieval.recorded_queries_with_origin(dossier.dossier_dir(draft))
        assert ("digital twin architecture", "reground") in pairs

    def test_log_records_one_row_not_two_for_a_y_prev_call(self, ledger_con, tmp_path):
        from chitragupta.core.draft import dossier

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        retrieve.main(
            [
                "search",
                "digital twin architecture",
                "--y-prev",
                "hand-edited prose",
                "--log",
                str(draft),
                "--origin",
                "reground",
            ]
        )
        calls, _ = retrieval_cost(dossier.dossier_dir(draft))
        assert calls == 1


class TestLogNeverFailsTheSearch:
    def _seed(self, con, tmp_path):
        parsed = parsed_file("a2024")
        parsed.write_text("padding " * 50 + "digital twin architecture patterns")
        add_citable(con, "a2024", title="Twin Patterns")
        ledger.mark_parsed(con, "a2024", parsed)

    def test_an_oserror_while_logging_is_reported_not_raised(
        self, ledger_con, tmp_path, capsys, monkeypatch
    ):
        from chitragupta.core.draft import dossier

        self._seed(ledger_con, tmp_path)
        draft = config.DRAFTS_DIR / "survey.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# s\n")

        def boom(*args, **kwargs):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(dossier, "log_retrieval", boom)

        assert retrieve.main(["search", "digital twin", "--log", str(draft)]) == 0
        captured = capsys.readouterr()
        assert "a2024" in captured.out, "the retrieval results must still be printed"
        assert "[not logged]" in captured.err
        assert "No space left on device" in captured.err
