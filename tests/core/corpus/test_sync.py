import contextlib
import logging
import multiprocessing
from concurrent.futures import ThreadPoolExecutor

import pytest

from chitragupta.core import config, runlock
from chitragupta.core.corpus import bib_reader, logging_setup, pdf_text, sync_decide, sync_pool
from chitragupta.core.corpus.sync import (
    EXIT_BIB_INTEGRITY,
    EXIT_PARSE_FAILURE,
    build_sync,
    sync_verdict,
)
from tests.conftest import make_reference
from tests.kits.corpus import fake_extract_text_factory, renames_bib, sync_payload


def pdf_ref(citekey, tmp_path):
    pdf = tmp_path / f"{citekey}.pdf"
    pdf.write_bytes(b"%PDF")
    return make_reference(citekey=citekey, pdf_path=str(pdf))


NO_PDF_ENTRY = "@misc{noauthor_page_nodate,\n  title = {A Page With No Author},\n}\n"


@pytest.fixture
def small_corpus(isolated_config, monkeypatch):
    monkeypatch.setattr(pdf_text, "is_available", lambda: True)
    monkeypatch.setattr(
        pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys=("doe_broken_2023",))
    )
    bib_dir = isolated_config.BIB_FILE_PATH.parent
    bib_dir.mkdir(parents=True, exist_ok=True)
    (bib_dir / "paper.pdf").write_bytes(b"%PDF-1.4 good content")
    (bib_dir / "broken.pdf").write_bytes(b"%PDF-1.4 broken content")
    isolated_config.BIB_FILE_PATH.write_text(
        renames_bib([("smith_example_2024", "paper.pdf"), ("doe_broken_2023", "broken.pdf")])
        + NO_PDF_ENTRY,
        encoding="utf-8",
    )
    return isolated_config


class TestBuildSync:
    def test_it_emits_each_progress_line_in_the_order_printed(self, small_corpus):
        found = []
        build_sync(on_event=found.append)
        kinds = [(event["kind"], event.get("citekey")) for event in found]
        assert kinds[:2] == [("bib_reading", None), ("bib_found", None)]
        assert ("no_pdf", "noauthor_page_nodate") in kinds
        assert kinds.index(("no_pdf", "noauthor_page_nodate")) < kinds.index(
            ("parsed", "smith_example_2024")
        )
        assert found[0]["path"] == str(small_corpus.BIB_FILE_PATH)
        assert found[1]["count"] == 3

    def test_the_payload_carries_the_tally_the_verdict_reads(self, small_corpus):
        payload = build_sync()
        assert (payload["found"], payload["parsed"], payload["failed"]) == (3, 1, 1)
        assert payload["no_pdf_reasons"] == {bib_reader.PDF_NO_FILE_FIELD: 1}
        assert payload["failures"] == {"deterministic": 1, "transient": 0}
        assert payload["ledger"] == str(small_corpus.LEDGER_PATH)
        assert payload["parsed_dir"] == str(small_corpus.PARSED_DIR)
        assert payload["stale_label"] == "stale (not removed)"
        assert sync_verdict(payload) == EXIT_PARSE_FAILURE

    def test_its_default_sink_drops_every_event(self, small_corpus, emitted):
        build_sync()
        assert emitted == []

    def test_a_held_lock_refuses_before_anything_is_read(self, small_corpus, monkeypatch):
        configured, found = [], []
        monkeypatch.setattr(logging_setup, "configure", lambda: configured.append(True))
        with runlock.pipeline_lock(small_corpus.PIPELINE_LOCK_PATH):
            with pytest.raises(runlock.AlreadyRunning):
                build_sync(on_event=found.append, configure_logging=True)
        assert (configured, found) == ([], [])

    def test_logging_is_configured_inside_the_lock_only_when_asked(self, small_corpus, monkeypatch):
        held = []

        def configure():
            with pytest.raises(runlock.AlreadyRunning):
                with runlock.pipeline_lock(small_corpus.PIPELINE_LOCK_PATH):
                    pass
            held.append(True)

        monkeypatch.setattr(logging_setup, "configure", configure)
        build_sync()
        assert held == []
        build_sync(configure_logging=True)
        assert held == [True]

    def test_the_summary_is_logged_file_only_at_the_verdicts_level(self, small_corpus, caplog):
        caplog.set_level(logging.INFO, logger="chitragupta.sync")
        build_sync()
        (record,) = [r for r in caplog.records if r.getMessage().startswith("Sync complete")]
        assert record.levelno == logging.WARNING
        assert record.file_only is True


class TestSyncVerdict:
    @pytest.mark.parametrize(
        ("overrides", "expected"),
        [
            ({}, 0),
            ({"failed": 1}, EXIT_PARSE_FAILURE),
            ({"backend_unavailable": 1}, EXIT_PARSE_FAILURE),
            ({"failures": {"deterministic": 1, "transient": 0}}, EXIT_PARSE_FAILURE),
            ({"failures": {"deterministic": 0, "transient": 2}}, 0),
            ({"suspicious": True}, EXIT_BIB_INTEGRITY),
            ({"no_pdf_reasons": {bib_reader.PDF_PATH_GONE: 1}}, EXIT_BIB_INTEGRITY),
            ({"no_pdf_reasons": {bib_reader.PDF_NO_FILE_FIELD: 4}}, 0),
            ({"bib_problems": {"1 entry dropped": 1}}, EXIT_BIB_INTEGRITY),
            ({"bib_problems": {"1 entry dropped": 1}, "failed": 1}, EXIT_PARSE_FAILURE),
        ],
    )
    def test_it_reads_the_payload_alone(self, overrides, expected):
        assert sync_verdict(sync_payload(**overrides)) == expected


class TestLostPdfReason:
    @pytest.mark.parametrize(
        "exc, expected",
        [
            (FileNotFoundError(2, "No such file or directory"), bib_reader.PDF_PATH_GONE),
            (NotADirectoryError(20, "Not a directory"), bib_reader.PDF_PATH_GONE),
            (PermissionError(13, "Permission denied"), bib_reader.PDF_UNREADABLE),
            (OSError(5, "Input/output error"), bib_reader.PDF_UNREADABLE),
            (OSError("no errno at all"), bib_reader.PDF_UNREADABLE),
        ],
    )
    def test_it_classifies_on_the_exception_type(self, exc, expected):
        assert sync_decide._lost_pdf_reason(exc) == expected

    def test_an_errno_built_oserror_lands_where_its_subclass_does(self):
        built = OSError(2, "No such file or directory", "/nope.pdf")
        assert isinstance(built, FileNotFoundError)
        assert sync_decide._lost_pdf_reason(built) == bib_reader.PDF_PATH_GONE

    def test_every_reason_it_can_return_has_a_label_and_gates_the_exit(self):
        returnable = {bib_reader.PDF_PATH_GONE, bib_reader.PDF_UNREADABLE}
        assert returnable <= set(bib_reader.PDF_RESOLUTION_LABELS)
        assert returnable <= set(bib_reader.PDF_LOST_REASONS)
        assert bib_reader.PDF_OUTSIDE_PAPERS in bib_reader.PDF_LOST_REASONS
        assert bib_reader.PDF_OUTSIDE_PAPERS in bib_reader.PDF_RESOLUTION_LABELS


class TestExecutorChoice:
    def test_docling_gets_processes(self, monkeypatch):
        from concurrent.futures import ProcessPoolExecutor

        monkeypatch.setattr(config, "PARSER", "docling")
        with sync_pool._executor_for(2) as ex:
            assert isinstance(ex, ProcessPoolExecutor)

    def test_pdftotext_gets_threads(self, monkeypatch):
        from concurrent.futures import ThreadPoolExecutor

        monkeypatch.setattr(config, "PARSER", "pdftotext")
        with sync_pool._executor_for(2) as ex:
            assert isinstance(ex, ThreadPoolExecutor)


class TestPdfSize:
    def test_reports_the_file_size(self, tmp_path):
        pdf = tmp_path / "a.pdf"
        pdf.write_bytes(b"x" * 321)
        assert sync_pool._pdf_size(str(pdf)) == 321

    def test_unreadable_file_sorts_last_instead_of_raising(self, tmp_path):
        assert sync_pool._pdf_size(str(tmp_path / "gone.pdf")) == 0


def _ignore(*_result):
    pass


class TestParseSerial:
    def test_yields_a_triple_per_reference(self, isolated_config, monkeypatch, tmp_path):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        refs = [pdf_ref("a", tmp_path), pdf_ref("b", tmp_path)]
        assert [(k, e) for k, _, e in sync_pool._parse_serial(refs, _ignore)] == [
            ("a", None),
            ("b", None),
        ]

    def test_a_failure_becomes_the_third_slot_not_a_raise(
        self, isolated_config, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"b"})
        )
        refs = [pdf_ref("a", tmp_path), pdf_ref("b", tmp_path)]
        results = list(sync_pool._parse_serial(refs, _ignore))
        assert results[0][2] is None
        assert isinstance(results[1][2], pdf_text.ExtractionError)


class TestParseProgress:
    def test_each_landed_document_is_a_progress_event_with_its_outcome(
        self, isolated_config, monkeypatch, emitted
    ):
        landed = {
            "a": None,
            "b": pdf_text.ExtractionError("bad"),
            "c": pdf_text.BackendUnavailable("gone"),
        }

        def extract_one(job):
            exc = landed[job[1]]
            return job[1], None if exc else "a.txt", exc

        monkeypatch.setattr(pdf_text, "extract_one", extract_one)
        jobs = [("x.pdf", citekey, None) for citekey in landed]
        sync_pool._drain_pool(ThreadPoolExecutor(max_workers=1), jobs, [], _ignore)
        progress = [event for event in emitted if event["kind"] == "progress"]
        assert [(event["done"], event["total"]) for event in progress] == [(1, 3), (2, 3), (3, 3)]
        assert {event["citekey"]: event["outcome"] for event in progress} == {
            "a": "parsed",
            "b": "failed",
            "c": "backend_unavailable",
        }


class TestGpuAssignment:
    @staticmethod
    def _capture(monkeypatch):
        captured = {}

        def record(**kwargs):
            captured.update(kwargs)
            return contextlib.nullcontext()

        monkeypatch.setattr(pdf_text._pool, "ProcessPoolExecutor", record)
        return captured

    def test_docling_pool_hands_each_worker_its_own_gpu(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([0, 1, 2, 3], None))
        captured = self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert captured["initializer"] is pdf_text.init_worker
        counter, _lock, devices = captured["initargs"]
        assert devices == [0, 1, 2, 3]
        assert counter.value == 0

    def test_the_initargs_actually_work_as_init_worker_arguments(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([2, 3], None))
        captured = self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        pdf_text._reset_worker_device()
        try:
            pdf_text.init_worker(*captured["initargs"])
            assert pdf_text.worker_device() == "cuda:2"
        finally:
            pdf_text._reset_worker_device()

    def test_a_card_with_no_room_never_reaches_a_worker(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([1, 2, 3], None))
        captured = self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert captured["initargs"][2] == [1, 2, 3]

    def test_a_skipped_card_is_reported_to_the_user(self, monkeypatch, caplog):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(
            pdf_text._pool, "usable_devices", lambda docling: ([1], "  WARNING skipping cuda:0")
        )
        self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert "WARNING skipping cuda:0" in caplog.text

    def test_the_start_method_is_pdf_texts_to_choose(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([0, 1, 2, 3], None))
        chosen = multiprocessing.get_context()
        monkeypatch.setattr(pdf_text._pool, "process_pool_context", lambda: (chosen, None))
        captured = self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert captured["mp_context"] is chosen

    def test_plain_fork_is_never_used(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([0, 1, 2, 3], None))
        captured = self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert captured["mp_context"].get_start_method() != "fork"

    def test_a_start_method_complaint_reaches_stderr(self, monkeypatch, caplog):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([], None))
        monkeypatch.setattr(
            pdf_text._pool,
            "process_pool_context",
            lambda: (multiprocessing.get_context("spawn"), "  NOTE fell back"),
        )
        self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert "NOTE fell back" in caplog.text

    def test_a_cpu_only_host_still_builds_a_working_pool(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(pdf_text._pool, "usable_devices", lambda docling: ([], None))
        captured = self._capture(monkeypatch)

        with sync_pool._executor_for(2):
            pass

        assert captured["initargs"][2] == []

    def test_pdftotext_pool_has_no_gpu_initialiser(self, monkeypatch):
        from concurrent.futures import ThreadPoolExecutor

        monkeypatch.setattr(config, "PARSER", "pdftotext")
        with sync_pool._executor_for(2) as ex:
            assert isinstance(ex, ThreadPoolExecutor)


class _ScriptedWait:
    def __init__(self, script):
        self.script = list(script)
        self.timeouts = []

    def __call__(self, pending, timeout=None, return_when=None):
        self.timeouts.append(timeout)
        ordered = sorted(pending)
        n = self.script.pop(0)
        return set(ordered[:n]), set(ordered[n:])


class _RecordingExecutor:
    def __init__(self):
        self.calls = []

    def shutdown(self, wait=True, *, cancel_futures=False):
        self.calls.append(("shutdown", cancel_futures))


class TestTheWatchdogClock:
    @pytest.fixture(autouse=True)
    def _record_terminate(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 10.0)
        monkeypatch.setattr(
            pdf_text._stall, "terminate_workers", lambda ex: ex.calls.append(("terminate",))
        )

    @staticmethod
    def _run(monkeypatch, script):
        wait = _ScriptedWait(script)
        monkeypatch.setattr(pdf_text._stall, "wait", wait)
        executor, stalled = _RecordingExecutor(), []
        landed = list(pdf_text.as_they_land(range(6), executor, stalled, sync_pool.logger.warning))
        return landed, executor, stalled, wait

    def test_a_completion_after_the_warning_resets_it(self, monkeypatch, caplog):
        landed, executor, stalled, wait = self._run(monkeypatch, [0, 1, 0, 1, 0, 4])
        assert sorted(landed) == list(range(6))
        assert stalled == [] and executor.calls == []
        assert wait.timeouts == [5.0] * 6
        assert caplog.text.lower().count("no completions in") == 3

    def test_two_silent_windows_in_a_row_stall_the_pool(self, monkeypatch, caplog):
        landed, executor, stalled, _ = self._run(monkeypatch, [1, 0, 0])
        assert landed == [0]
        assert stalled == [True]
        assert executor.calls == [("terminate",), ("shutdown", True)]
        assert "giving up on the 5 still outstanding" in caplog.text

    def test_a_run_that_finishes_between_warning_and_kill_is_not_killed(self, monkeypatch):
        landed, executor, stalled, _ = self._run(monkeypatch, [0, 6])
        assert sorted(landed) == list(range(6))
        assert stalled == [] and executor.calls == []
