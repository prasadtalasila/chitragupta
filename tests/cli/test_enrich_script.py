import logging
import re
import sys

import pytest

from chitragupta.cli import enrich as enrich_script
from chitragupta.core import config
from chitragupta.core.corpus.enrich import corpus
from chitragupta.core.corpus.enrich._scope import CORPUS_STAGES, EXIT_BAD_SCOPE
from chitragupta.core.corpus.enrich.corpus import CorpusDoc
from chitragupta.core.corpus.enrich.run import STAGE_ORDER
from chitragupta.core.corpus.enrich.stages import STAGE_FUNCS
from tests.cli._purity import assert_renders_from_its_payload


def enrich_payload(**overrides) -> dict:
    payload = {
        "target": "host",
        "for_draft": None,
        "bib_file": "/project/papers/bibliography.bib",
        "corpus": 1,
        "enriched": 1,
        "stages": [{"name": "embed", "status": "ok", "detail": {"a": 3}}],
        "errored": [],
    }
    return {**payload, **overrides}


class TestParseArgs:
    def test_defaults(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["enrich.py"])
        args = enrich_script.parse_args()
        assert args.target == "host"
        assert args.stages is None
        assert args.for_draft is None

    def test_custom_stages(self, monkeypatch):
        monkeypatch.setattr(
            sys, "argv", ["enrich.py", "--stages", "embed,bertopic", "--target", "docker"]
        )
        args = enrich_script.parse_args()
        assert args.stages == "embed,bertopic"
        assert args.target == "docker"

    def test_help_states_both_halves_of_the_stages_default(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--help"])
        with pytest.raises(SystemExit):
            enrich_script.parse_args()
        out = re.sub(r"\s+", " ", capsys.readouterr().out)
        assert "default: all seven, or docling alone with --for-" in out


class TestMain:
    @pytest.fixture(autouse=True)
    def _isolated(self, isolated_config):
        pass

    def test_runs_only_selected_stages_and_prints_summary(self, monkeypatch, capsys):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling,embed"])

        called = []
        monkeypatch.setitem(
            STAGE_FUNCS,
            "docling",
            lambda d, a: called.append("docling") or {"status": "ok", "detail": "d"},
        )
        monkeypatch.setitem(
            STAGE_FUNCS,
            "embed",
            lambda d, a: called.append("embed") or {"status": "ok", "detail": "e"},
        )
        monkeypatch.setitem(
            STAGE_FUNCS,
            "bertopic",
            lambda d, a: called.append("bertopic") or {"status": "ok", "detail": "b"},
        )

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == 0
        assert called == ["docling", "embed"]  # bertopic not selected, never called
        assert "docling" in out
        assert "ok" in out
        assert "=== Summary ===" in out
        assert "WARNING: unknown stage" not in out  # every selected name is real

    def test_no_stages_argument_runs_every_stage(self, monkeypatch):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py"])

        called = []
        for name in STAGE_ORDER:
            monkeypatch.setitem(
                STAGE_FUNCS,
                name,
                lambda d, a, _n=name: called.append(_n) or {"status": "ok", "detail": _n},
            )

        assert enrich_script.main() == 0
        assert called == STAGE_ORDER

    def test_reports_the_corpus_size_before_any_stage_runs(self, monkeypatch, capsys):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "embed"])
        monkeypatch.setitem(
            STAGE_FUNCS,
            "embed",
            lambda d, a: {"status": "ok", "detail": "e"},
        )

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == 0
        assert "Corpus: 1 doc(s)" in out
        assert out.index("Corpus: 1 doc(s)") < out.index("=== embed ===")

    def test_warns_on_unknown_stage(self, monkeypatch, capsys):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "retired-stage,embed"])
        monkeypatch.setitem(STAGE_FUNCS, "embed", lambda d, a: {"status": "ok", "detail": "e"})

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == 0  # a bad stage name warns, it doesn't fail the run
        assert "WARNING: unknown stage(s) retired-stage" in out
        assert "embed" in out  # the valid stage alongside it still ran

    def test_whitespace_and_empty_stage_segments_are_tolerated(self, monkeypatch, capsys):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling, embed,"])

        called = []
        monkeypatch.setitem(
            STAGE_FUNCS,
            "docling",
            lambda d, a: called.append("docling") or {"status": "ok", "detail": "d"},
        )
        monkeypatch.setitem(
            STAGE_FUNCS,
            "embed",
            lambda d, a: called.append("embed") or {"status": "ok", "detail": "e"},
        )

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == 0
        assert called == ["docling", "embed"]
        assert "WARNING: unknown stage" not in out

    def test_stage_exception_does_not_abort_other_stages(self, monkeypatch, capsys):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling,embed"])

        def raise_boom(d, a):
            raise RuntimeError("stage exploded")

        monkeypatch.setitem(STAGE_FUNCS, "docling", raise_boom)
        monkeypatch.setitem(STAGE_FUNCS, "embed", lambda d, a: {"status": "ok", "detail": "e"})

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == 1
        assert "error" in out
        assert "stage exploded" in out
        assert "embed" in out  # second stage still ran despite the first raising
        assert "1 stage(s) errored: docling" in out

    def test_a_run_with_no_errored_stage_still_exits_zero(self, monkeypatch, capsys):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling,embed"])
        monkeypatch.setitem(
            STAGE_FUNCS, "docling", lambda d, a: {"status": "skipped", "detail": "d"}
        )
        monkeypatch.setitem(STAGE_FUNCS, "embed", lambda d, a: {"status": "ok", "detail": "e"})
        assert enrich_script.main() == 0
        assert "stage(s) errored" not in capsys.readouterr().out


class TestEntryPoints:
    @pytest.fixture(autouse=True)
    def _isolated(self, isolated_config, monkeypatch):
        monkeypatch.setattr(corpus, "build_corpus", lambda: [])
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--not-a-flag"])

    def _embed_sees(self, monkeypatch):
        seen = []
        monkeypatch.setitem(
            STAGE_FUNCS,
            "embed",
            lambda d, a: seen.append(list(sys.argv)) or {"status": "ok", "detail": "e"},
        )
        return seen

    def test_parse_args_reads_the_arguments_it_is_given(self):
        assert enrich_script.parse_args(["--stages", "embed"]).stages == "embed"

    def test_main_runs_the_arguments_it_is_given(self, monkeypatch):
        seen = self._embed_sees(monkeypatch)
        assert enrich_script.main(["--stages", "embed"]) == 0
        assert seen == [["enrich.py", "--not-a-flag"]]

    def test_the_python_m_shim_passes_its_arguments(self, monkeypatch):
        from chitragupta import enrich as shim

        seen = self._embed_sees(monkeypatch)
        assert shim.main(["--stages", "embed"]) == 0
        assert seen == [["enrich.py", "--not-a-flag"]]

    def test_the_chitragupta_front_end_passes_its_arguments_and_leaves_sys_argv(self, monkeypatch):
        from chitragupta.cli import main as front_door

        seen = self._embed_sees(monkeypatch)
        assert front_door.main(["enrich", "--stages", "embed"]) == 0
        assert seen == [["enrich.py", "--not-a-flag"]]
        assert sys.argv == ["enrich.py", "--not-a-flag"]

    def test_the_front_ends_help_names_the_console_script(self, monkeypatch, capsys):
        from chitragupta.cli import main as front_door

        monkeypatch.setattr(sys, "argv", ["chitragupta", "enrich", "--help"])
        with pytest.raises(SystemExit):
            front_door.main()
        assert capsys.readouterr().out.startswith("Usage: chitragupta enrich ")


class TestForDraftScope:
    @pytest.fixture(autouse=True)
    def _isolated(self, isolated_config):
        pass

    def test_only_the_cited_papers_reach_docling(
        self, enrich_corpus_of_three, recorded_enrich_stages, cited_draft, monkeypatch
    ):
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(cited_draft)])

        assert enrich_script.main() == 0
        assert recorded_enrich_stages["docling"] == ["a2024", "c2026"]  # b2025 is uncited

    def test_the_count_says_what_was_left_out_not_only_what_was_kept(
        self, enrich_corpus_of_three, recorded_enrich_stages, cited_draft, monkeypatch, capsys
    ):
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(cited_draft)])

        enrich_script.main()
        out = capsys.readouterr().out

        assert "Corpus: 2 of 3 doc(s)" in out
        assert f"scoped to {cited_draft}" in out

    def test_a_bare_for_draft_runs_docling_alone(
        self, enrich_corpus_of_three, recorded_enrich_stages, cited_draft, monkeypatch
    ):
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(cited_draft)])

        assert enrich_script.main() == 0
        assert set(recorded_enrich_stages) == {"docling"}

    @pytest.mark.parametrize("stage", ["embed", "bertopic"])
    def test_scoping_a_whole_corpus_stage_is_refused(
        self, recorded_enrich_stages, cited_draft, monkeypatch, capsys, stage
    ):
        def never(*_a, **_k):
            raise AssertionError("the corpus must not be built for a refused run")

        monkeypatch.setattr(corpus, "build_corpus", never)
        monkeypatch.setattr(
            sys, "argv", ["enrich.py", "--for-draft", str(cited_draft), "--stages", stage]
        )

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == EXIT_BAD_SCOPE
        assert f"--for-draft cannot scope {stage}" in out
        assert f"--stages {stage}" in out  # the corpus-wide command to run instead
        assert recorded_enrich_stages == {}

    def test_refusing_names_every_offending_stage_at_once(self, cited_draft, monkeypatch, capsys):
        monkeypatch.setattr(
            sys,
            "argv",
            ["enrich.py", "--for-draft", str(cited_draft), "--stages", "docling,embed,bertopic"],
        )

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == EXIT_BAD_SCOPE
        assert "cannot scope bertopic or embed" in out

    def test_a_cited_citekey_the_ledger_lacks_is_named(
        self, enrich_corpus_of_three, recorded_enrich_stages, monkeypatch, tmp_path, capsys
    ):
        draft = tmp_path / "stale.md"
        draft.write_text("Cited [@a2024] and [@gone2019].\n", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(draft)])

        assert enrich_script.main() == 0
        out = capsys.readouterr().out

        assert "1 cited citekey(s) are not in the ledger" in out
        assert "gone2019" in out
        assert recorded_enrich_stages["docling"] == ["a2024"]  # the rest still ran

    def test_a_scope_matching_nothing_stops_before_the_stage(
        self, enrich_corpus_of_three, recorded_enrich_stages, monkeypatch, tmp_path, capsys
    ):
        draft = tmp_path / "stale.md"
        draft.write_text("Nothing here is in the ledger [@gone2019].\n", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(draft)])

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == EXIT_BAD_SCOPE
        assert "nothing to enrich" in out
        assert "python -m chitragupta.corpus sync" in out
        assert recorded_enrich_stages == {}

    def test_every_stage_now_reads_the_corpus_so_an_empty_scope_always_stops(
        self, enrich_corpus_of_three, recorded_enrich_stages, monkeypatch, tmp_path, capsys
    ):
        assert set(CORPUS_STAGES) == set(STAGE_ORDER)

        draft = tmp_path / "stale.md"
        draft.write_text("Nothing here is in the ledger [@gone2019].\n", encoding="utf-8")
        monkeypatch.setattr(
            sys,
            "argv",
            ["enrich.py", "--for-draft", str(draft), "--stages", "docling"],
        )

        assert enrich_script.main() == EXIT_BAD_SCOPE
        assert "nothing to enrich" in capsys.readouterr().out
        assert recorded_enrich_stages == {}

    def test_an_unreadable_draft_stops_before_the_lock(
        self, recorded_enrich_stages, monkeypatch, tmp_path, capsys
    ):
        def never(*_a, **_k):
            raise AssertionError("the corpus must not be built for an unreadable draft")

        monkeypatch.setattr(corpus, "build_corpus", never)
        missing = tmp_path / "does-not-exist.md"
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(missing)])

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == EXIT_BAD_SCOPE
        assert f"cannot read --for-draft {missing}" in out

    def test_a_draft_that_is_not_utf8_stops_instead_of_raising(
        self, recorded_enrich_stages, monkeypatch, tmp_path, capsys
    ):
        def never(*_a, **_k):
            raise AssertionError("the corpus must not be built for an undecodable draft")

        monkeypatch.setattr(corpus, "build_corpus", never)
        draft = tmp_path / "latin1.md"
        draft.write_bytes("Caf\xe9 in latin-1, then [@a2024].\n".encode("latin-1"))
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(draft)])

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == EXIT_BAD_SCOPE
        assert f"cannot read --for-draft {draft} as UTF-8" in out
        assert "re-save it in that encoding" in out

    def test_a_draft_with_no_citations_stops_and_says_how_to_proceed(
        self, recorded_enrich_stages, monkeypatch, tmp_path, capsys
    ):
        def never(*_a, **_k):
            raise AssertionError("the corpus must not be built for an uncited draft")

        monkeypatch.setattr(corpus, "build_corpus", never)
        draft = tmp_path / "uncited.md"
        draft.write_text("# A chapter that cites nothing at all.\n", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--for-draft", str(draft)])

        rc = enrich_script.main()
        out = capsys.readouterr().out

        assert rc == EXIT_BAD_SCOPE
        assert "no citations found" in out
        assert "Drop --for-draft" in out


class TestLogging:
    @pytest.fixture
    def _cleanup_root_handlers(self):
        root = logging.getLogger()
        before = list(root.handlers)
        yield
        for handler in root.handlers[:]:
            if handler not in before:
                root.removeHandler(handler)
                handler.close()
        logging.getLogger("chitragupta").setLevel(logging.NOTSET)

    def _run_one_stage(self, monkeypatch, **kwargs):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "embed"])
        monkeypatch.setitem(
            STAGE_FUNCS,
            "embed",
            lambda d, a: {"status": "ok", "detail": "e"},
        )
        return enrich_script.main(**kwargs)

    def test_the_run_is_logged_when_the_entrypoint_asks_for_it(
        self, isolated_config, monkeypatch, _cleanup_root_handlers
    ):
        assert self._run_one_stage(monkeypatch, configure_logging=True) == 0

        log_text = (config.LOGS_DIR / "pipeline.log").read_text(encoding="utf-8")
        assert "chitragupta.enrich" in log_text
        assert "=== embed ===" in log_text
        assert "Corpus: 1 doc(s)" in log_text

    def test_a_dict_stage_detail_is_one_record_not_one_per_json_line(
        self, isolated_config, monkeypatch, _cleanup_root_handlers
    ):
        docs = [CorpusDoc(citekey="a", title="t", pdf_path=None)]
        monkeypatch.setattr(corpus, "build_corpus", lambda: docs)
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "embed"])
        monkeypatch.setitem(
            STAGE_FUNCS,
            "embed",
            lambda d, a: {"status": "ok", "detail": {"a": 3, "b": {"c": 1}}},
        )

        assert enrich_script.main(configure_logging=True) == 0

        for line in (config.LOGS_DIR / "pipeline.log").read_text(encoding="utf-8").splitlines():
            assert re.match(r"^\d{4}-\d{2}-\d{2} ", line), (
                f"every record must start its own timestamped line: {line!r}"
            )
        assert '[ok] {"a": 3, "b": {"c": 1}}' in (config.LOGS_DIR / "pipeline.log").read_text(
            encoding="utf-8"
        )

    def test_calling_main_directly_leaves_no_handler_or_logs_directory(
        self, isolated_config, monkeypatch, _cleanup_root_handlers
    ):
        handlers_before = list(logging.getLogger().handlers)
        assert self._run_one_stage(monkeypatch) == 0

        assert logging.getLogger().handlers == handlers_before
        assert not config.LOGS_DIR.exists()


class TestPipelineLock:
    def test_a_concurrent_run_is_refused_with_its_own_exit_code(self, monkeypatch, capsys):
        from chitragupta.core import runlock

        def refuse():
            raise runlock.AlreadyRunning("another sync or pipeline run is already running")

        monkeypatch.setattr(runlock, "pipeline_lock", lambda *a, **k: refuse())
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling"])

        assert enrich_script.main() == runlock.EXIT_ALREADY_RUNNING
        assert "already running" in capsys.readouterr().out


class TestRenderEvent:
    @pytest.mark.parametrize(
        "events, printed",
        [
            ([{"kind": "stage", "name": "embed"}], "\n=== embed ===\n"),
            (
                [{"kind": "stage_result", "name": "embed", "status": "skipped", "detail": "why"}],
                "[skipped] why\n",
            ),
            (
                [{"kind": "stage_result", "name": "embed", "status": "ok", "detail": {"a": 3}}],
                '[ok] {\n  "a": 3\n}\n',
            ),
            (
                [
                    {"kind": "embed_reached", "position": 1, "total": 2, "citekey": "a2024"},
                    {"kind": "embed_done", "outcome": "embedded", "chunks": 1},
                    {"kind": "embed_reached", "position": 2, "total": 2, "citekey": "b2024"},
                    {"kind": "embed_done", "outcome": "unchanged", "chunks": 4},
                ],
                "  [1/2] a2024 -- embedded, 1 chunk(s)\n  [2/2] b2024 -- unchanged, 4 chunk(s)\n",
            ),
            (
                [
                    {"kind": "embed_reached", "position": 1, "total": 1, "citekey": "a2024"},
                    {"kind": "embed_done", "outcome": "no_text", "chunks": 0},
                ],
                "  [1/1] a2024 -- no text to embed\n",
            ),
        ],
    )
    def test_enrich_events_print_on_stdout(self, capsys, events, printed):
        for event in events:
            enrich_script.render_event(event)
        assert capsys.readouterr() == (printed, "")

    def test_a_reached_document_is_on_stdout_before_its_outcome(self, monkeypatch):
        written = []
        monkeypatch.setattr(sys.stdout, "flush", lambda: written.append("flush"))
        enrich_script.render_event(
            {"kind": "embed_reached", "position": 1, "total": 1, "citekey": "a2024"}
        )
        assert written == ["flush"]

    def test_any_other_event_prints_as_any_command_prints_it(self, capsys):
        enrich_script.render_event({"kind": "notice", "channel": "note", "text": "a note"})
        enrich_script.render_event({"kind": "interrupted", "detail": "2 of 5 parsed"})
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith("a note\n\n  interrupted -- 2 of 5 parsed.")


class TestRenderText:
    def test_the_summary_lists_each_stage_run(self):
        payload = enrich_payload(
            stages=[
                {"name": "docling", "status": "skipped", "detail": "x"},
                {"name": "extract-keywords", "status": "ok", "detail": {}},
            ]
        )
        assert enrich_script.render_text(payload) == (
            "\n=== Summary ===\n  docling    skipped\n  extract-keywords ok\n"
        )

    def test_errored_stages_are_named_after_the_summary(self):
        payload = enrich_payload(
            stages=[{"name": "embed", "status": "error", "detail": "boom"}], errored=["embed"]
        )
        assert enrich_script.render_text(payload).endswith(
            "  embed      error\n\n1 stage(s) errored: embed\n"
        )

    @pytest.mark.parametrize("errored", [[], ["embed"]])
    def test_renders_from_its_payload(self, tmp_path, monkeypatch, errored):
        payload = enrich_payload(errored=errored)
        assert_renders_from_its_payload(enrich_script.render_text, payload, tmp_path, monkeypatch)
