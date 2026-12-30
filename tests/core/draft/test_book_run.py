import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft.book import _run
from chitragupta.core.draft.book._context import Stop
from chitragupta.core.draft.book._status import read_status, status_path
from chitragupta.core.draft.book._types import AssembleStatus
from chitragupta.core.draft.dossier import init
from chitragupta.core.draft.spec import spec_path
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.refusals import Conflict
from chitragupta.core.tokens import _log
from tests.core.draft import book_kit
from tests.core.tokens.test_launched import Session, _mark_it, _start, _totals
from tests.core.tokens.test_mark import _in_claude

BOOK_SPEC = book_kit.OUTLINE


def _folder(accepted_book):
    return book_tex(accepted_book).parent


def test_a_whole_run_reports_every_step_and_leaves_the_books_files_by_name(
    accepted_book, monkeypatch
):
    calls = book_kit.stub_toolchain(monkeypatch)
    seen = []
    payload = _run.build_book_assemble(str(accepted_book), on_event=seen.append)
    assert payload["stopped_at"] is None, payload["steps"]
    assert payload["state"] == "done"
    assert [(step["id"], step["state"]) for step in payload["steps"]] == [
        ("units", "ok"),
        ("registry", "warn"),
        ("back_matter", "ok"),
        ("fragments", "ok"),
        ("compose", "ok"),
        ("gate", "ok"),
        ("pdf", "ok"),
        ("split", "ok"),
        ("formats", "ok"),
        ("scans", "skipped"),
    ]
    assert calls == ["lualatex", "bibtexu", "lualatex", "lualatex", "lualatex"]
    kinds = {file["kind"] for file in payload["files"]}
    assert {"book_pdf", "book_tex", "book_md", "fragment", "chapter_pdf", "chapter_md"} <= kinds
    assert all(
        "/" not in file["path"] or file["path"].startswith(("pdf/", "formats/"))
        for file in payload["files"]
    )
    assert payload["pdf"] == {"path": "book.pdf", "pages": 11}
    assert [chapter["id"] for chapter in payload["chapters"]] == list(book_kit.UNITS)
    assert payload["folder"] == f"{payload['folder']}" and payload["book"].endswith("twins")


def test_every_step_is_announced_when_it_starts_and_when_it_ends(accepted_book, monkeypatch):
    book_kit.stub_toolchain(monkeypatch)
    seen = []
    _run.build_book_assemble(str(accepted_book), on_event=seen.append)
    steps = [event["step"] for event in seen if event["kind"] == "assemble_step"]
    assert [(step["id"], step["state"]) for step in steps][:4] == [
        ("units", "running"),
        ("units", "ok"),
        ("registry", "running"),
        ("registry", "warn"),
    ]
    assert len(steps) == 20
    assert {event["kind"] for event in seen} <= {"notice", "assemble_step"}


def test_the_status_file_holds_the_same_document_the_run_returns(accepted_book, monkeypatch):
    book_kit.stub_toolchain(monkeypatch)
    payload = _run.build_book_assemble(str(accepted_book))
    stored = json.loads(status_path(_folder(accepted_book)).read_text(encoding="utf-8"))
    assert stored == {key: payload[key] for key in AssembleStatus.__annotations__}
    assert read_status(_folder(accepted_book)) == stored


def test_the_status_file_is_written_after_each_step_so_a_reload_sees_the_run(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    during = []

    def watch(event):
        if event["kind"] == "assemble_step" and event["step"]["state"] != "running":
            during.append(
                read_status(_folder(accepted_book))["steps"][event["step"]["number"] - 1]["state"]
            )

    _run.build_book_assemble(str(accepted_book), on_event=watch)
    assert during == ["ok", "warn", "ok", "ok", "ok", "ok", "ok", "ok", "ok", "skipped"]


def test_an_unsigned_outline_blocks_at_the_first_step_and_runs_no_other(accepted_book, monkeypatch):
    calls = book_kit.stub_toolchain(monkeypatch)
    spec_path(accepted_book).write_text(book_kit.OUTLINE + "\nChanged.\n", encoding="utf-8")
    payload = _run.build_book_assemble(str(accepted_book))
    assert payload["state"] == "blocked"
    assert payload["stopped_at"] == {
        "step": "units",
        "message": "The outline changed after it was signed. Sign it on the Outline stage.",
        "stage": "outline",
    }
    assert [step["state"] for step in payload["steps"]] == ["failed"] + ["pending"] * 9
    assert calls == [] and _run.book_assemble_verdict(payload) == 1


def test_a_chapter_edited_after_it_was_accepted_blocks_the_run_at_the_chapters_stage(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    (accepted_book / "ch-cost.md").write_text(
        "# c\n\nCites @smith_example_2024 again.\n", encoding="utf-8"
    )
    payload = _run.build_book_assemble(str(accepted_book))
    assert payload["state"] == "blocked" and payload["stopped_at"]["stage"] == "chapters"
    assert (
        "Chapter not accepted: What a twin costs (ch-cost): stale" in payload["steps"][0]["lines"]
    )


def test_a_failure_the_run_cannot_go_past_is_a_failed_run_with_its_stage(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)

    def refuse(ctx):
        raise Stop("book.tex cites a key", "chapters", ["Line 1: k"])

    monkeypatch.setitem(_run._STEPS, "gate", refuse)
    payload = _run.build_book_assemble(str(accepted_book))
    assert payload["state"] == "failed"
    assert payload["stopped_at"] == {
        "step": "gate",
        "message": "book.tex cites a key",
        "stage": "chapters",
    }
    assert payload["steps"][5]["lines"] == ["Line 1: k"]
    assert [step["state"] for step in payload["steps"][6:]] == ["pending"] * 4
    assert {"book_tex", "fragment"} <= {file["kind"] for file in payload["files"]}


def test_a_refusal_or_an_os_error_from_a_core_function_stops_with_its_first_line(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)

    def refuse(ctx):
        raise Conflict("first line\nsecond line")

    monkeypatch.setitem(_run._STEPS, "compose", refuse)
    payload = _run.build_book_assemble(str(accepted_book))
    assert (
        payload["stopped_at"]["message"] == "first line" and payload["stopped_at"]["stage"] is None
    )

    def broken(ctx):
        raise OSError()

    monkeypatch.setitem(_run._STEPS, "compose", broken)
    assert _run.build_book_assemble(str(accepted_book))["stopped_at"]["message"] == "OSError"


def test_a_step_that_only_reports_failing_does_not_stop_the_run(accepted_book, monkeypatch):
    book_kit.stub_toolchain(monkeypatch)

    def refuse(ctx):
        raise Conflict("pandoc is not installed")

    monkeypatch.setitem(_run._STEPS, "formats", refuse)
    payload = _run.build_book_assemble(str(accepted_book))
    assert payload["state"] == "done"
    assert (payload["steps"][8]["state"], payload["steps"][8]["summary"]) == (
        "failed",
        "pandoc is not installed",
    )
    assert payload["steps"][9]["state"] == "skipped"


def test_an_interrupt_leaves_an_interrupted_status_and_is_not_swallowed(accepted_book, monkeypatch):
    book_kit.stub_toolchain(monkeypatch)

    def stop(ctx):
        raise KeyboardInterrupt

    monkeypatch.setitem(_run._STEPS, "pdf", stop)
    with pytest.raises(KeyboardInterrupt):
        _run.build_book_assemble(str(accepted_book))
    stored = read_status(_folder(accepted_book))
    assert stored["state"] == "interrupted" and stored["ended"]
    assert stored["steps"][6]["state"] == "running"


def test_a_verbatim_scan_that_was_not_passed_in_stops_the_call_before_anything_is_written(
    accepted_book,
):
    with pytest.raises(ValueError, match="scan_verbatim"):
        _run.build_book_assemble(str(accepted_book), verbatim=True)
    assert not _folder(accepted_book).exists()


def test_the_scan_passed_in_runs_on_every_chapter_and_its_findings_are_counted(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    for name in book_kit.UNITS:
        init(book_kit.draft(accepted_book, name), "textbook-chapter", False)
    scanned = []

    def scan(draft):
        scanned.append(draft)
        return {"findings": [{}, {}]}

    payload = _run.build_book_assemble(str(accepted_book), verbatim=True, scan_verbatim=scan)
    assert payload["steps"][9]["lines"] == [
        f"Verbatim: {name}: 2 finding(s)" for name in book_kit.UNITS
    ]
    assert scanned == [book_kit.draft(accepted_book, name) for name in book_kit.UNITS]


def test_the_options_of_this_build_are_recorded_and_the_author_is_this_builds_only(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    before = spec_path(accepted_book).read_text(encoding="utf-8")
    payload = _run.build_book_assemble(str(accepted_book), author="Guest", pdf=False, style=False)
    assert payload["options"] == {
        "author": "Guest",
        "pdf": False,
        "style": False,
        "verbatim": False,
    }
    assert "\\newcommand{\\BookAuthor}{Guest}" in (_folder(accepted_book) / "book.tex").read_text(
        "utf-8"
    )
    assert spec_path(accepted_book).read_text(encoding="utf-8") == before
    assert payload["pdf"] is None
    assert [step["state"] for step in payload["steps"][6:8]] == ["skipped", "skipped"]


def test_a_second_run_reads_the_first_runs_status_and_leaves_unchanged_chapters_alone(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    _run.build_book_assemble(str(accepted_book))
    again = _run.build_book_assemble(str(accepted_book))
    assert "5 unchanged since the last assembly" in again["steps"][8]["summary"]


def test_a_status_file_of_another_shape_is_no_status(accepted_book):
    folder = _folder(accepted_book)
    folder.mkdir(parents=True, exist_ok=True)
    assert read_status(folder) is None
    status_path(folder).write_text("not json", encoding="utf-8")
    assert read_status(folder) is None
    status_path(folder).write_text('{"steps": []}', encoding="utf-8")
    assert read_status(folder) is None
    status_path(folder).write_text("[1]", encoding="utf-8")
    assert read_status(folder) is None


def test_the_files_the_assembly_left_are_listed_by_name_with_their_unit(accepted_book, monkeypatch):
    book_kit.stub_toolchain(monkeypatch)
    payload = _run.build_book_assemble(str(accepted_book))
    listed = {file["path"]: file for file in payload["files"]}
    assert listed["book.tex"]["kind"] == "book_tex" and listed["book.tex"]["unit"] is None
    assert listed["ch-cost.tex"]["unit"] == "ch-cost"
    assert listed["pdf/02-ch-cost.pdf"]["kind"] == "chapter_pdf"
    assert listed["formats/ch-cost.docx"]["kind"] == "chapter_docx"
    assert listed["formats/ch-cost.md"]["unit"] == "ch-cost"
    assert not any(file["path"].startswith("/") for file in payload["files"])


def _stub_formats(monkeypatch):
    from pathlib import Path

    from chitragupta.core.draft.book import _formats

    rendered = []
    real = _formats.render_draft

    def record(request):
        rendered.append((Path(request.input_path).stem, request.output_format))
        return real(request)

    monkeypatch.setattr(_formats, "render_draft", record)
    return rendered


def test_a_chapter_edited_before_a_run_that_stopped_early_is_rendered_by_the_next_run(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    _run.build_book_assemble(str(accepted_book))
    book_kit.draft(accepted_book, "ch-cost").write_text(
        "# c\n\nCites @smith_example_2024 again.\n", encoding="utf-8"
    )
    book_kit.accept_units(accepted_book, ["ch-cost"])

    def stop(ctx):
        raise Stop("pdf stopped")

    real = _run._STEPS["pdf"]
    monkeypatch.setitem(_run._STEPS, "pdf", stop)
    assert _run.build_book_assemble(str(accepted_book))["state"] == "failed"
    monkeypatch.setitem(_run._STEPS, "pdf", real)
    rendered = _stub_formats(monkeypatch)
    again = _run.build_book_assemble(str(accepted_book))
    assert rendered == [("ch-cost", "md"), ("ch-cost", "docx")]
    assert "1 rendered, 4 unchanged" in again["steps"][8]["summary"]


def test_a_chapter_whose_word_file_was_refused_is_rendered_again_though_its_inputs_are_the_same(
    accepted_book, monkeypatch
):
    from chitragupta.core.draft.book import _formats

    book_kit.stub_toolchain(monkeypatch)
    real = _formats.render_draft

    def refuse_word(request):
        if request.output_format == "docx":
            raise Conflict("no word")
        return real(request)

    monkeypatch.setattr(_formats, "render_draft", refuse_word)
    first = _run.build_book_assemble(str(accepted_book))
    assert "5 failed" in first["steps"][8]["summary"]
    monkeypatch.setattr(_formats, "render_draft", real)
    rendered = _stub_formats(monkeypatch)
    _run.build_book_assemble(str(accepted_book))
    assert len(rendered) == 10


def test_a_run_without_a_pdf_leaves_no_pdf_from_an_earlier_run_presented_as_current(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    first = _run.build_book_assemble(str(accepted_book))
    assert {"book_pdf", "chapter_pdf"} <= {file["kind"] for file in first["files"]}
    again = _run.build_book_assemble(str(accepted_book), pdf=False)
    kinds = {file["kind"] for file in again["files"]}
    assert not {"book_pdf", "chapter_pdf"} & kinds and again["pdf"] is None
    assert not (_folder(accepted_book) / "book.pdf").exists()
    assert list((_folder(accepted_book) / "pdf").glob("*.pdf")) == []
    assert all(chapter["pdf"] is None for chapter in again["chapters"])


def test_a_run_that_fails_at_the_gate_leaves_the_old_pdf_out_of_the_listing(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    _run.build_book_assemble(str(accepted_book))

    def refuse(ctx):
        raise Stop("book.tex cites a key")

    monkeypatch.setitem(_run._STEPS, "gate", refuse)
    again = _run.build_book_assemble(str(accepted_book))
    assert "book_pdf" not in {file["kind"] for file in again["files"]}
    assert not (_folder(accepted_book) / "book.pdf").exists()


def test_a_blocked_run_keeps_the_chapters_the_files_and_the_pdf_of_the_last_build(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    built = _run.build_book_assemble(str(accepted_book))
    spec_path(accepted_book).write_text(book_kit.OUTLINE + "\nChanged.\n", encoding="utf-8")
    blocked = _run.build_book_assemble(str(accepted_book))
    assert blocked["state"] == "blocked"
    assert blocked["chapters"] == built["chapters"] and len(blocked["chapters"]) == 5
    assert blocked["files"] == built["files"] and blocked["pdf"] == built["pdf"]
    assert read_status(_folder(accepted_book))["chapters"] == built["chapters"]


def test_a_second_run_on_the_same_book_is_refused_while_one_holds_the_book(
    accepted_book, monkeypatch
):
    from chitragupta.core import _file_lock
    from chitragupta.core.refusals import WriterBusy

    book_kit.stub_toolchain(monkeypatch)
    folder = _folder(accepted_book)
    folder.mkdir(parents=True, exist_ok=True)
    with _file_lock.held(folder / _run.LOCK):
        with pytest.raises(WriterBusy, match="another assembly of this book is running"):
            _run.build_book_assemble(str(accepted_book))
    assert read_status(folder) is None
    assert _run.build_book_assemble(str(accepted_book))["state"] == "done"


def test_a_chapter_that_is_not_text_ends_the_run_failed_with_a_reason_not_a_traceback(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)
    monkeypatch.setitem(_run._STEPS, "units", lambda ctx: _run.Outcome())
    book_kit.draft(accepted_book, "ch-cost").write_bytes(b"\xff\xfe\x00bad")
    payload = _run.build_book_assemble(str(accepted_book))
    assert payload["state"] == "failed"
    assert "ch-cost.md is not UTF-8 text" in payload["stopped_at"]["message"]
    stored = read_status(_folder(accepted_book))
    assert (stored["state"], bool(stored["ended"])) == ("failed", True)
    assert _run.book_assemble_verdict(payload) == 1


def test_an_error_no_step_expected_ends_that_step_failed_and_the_run_failed(
    accepted_book, monkeypatch
):
    book_kit.stub_toolchain(monkeypatch)

    def broken(ctx):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setitem(_run._STEPS, "fragments", broken)
    payload = _run.build_book_assemble(str(accepted_book))
    assert payload["state"] == "failed"
    assert payload["stopped_at"]["message"].startswith("UnicodeDecodeError: 'utf-8' codec")
    assert read_status(_folder(accepted_book))["state"] == "failed"


def test_an_error_outside_every_step_still_ends_the_status_failed(accepted_book, monkeypatch):
    book_kit.stub_toolchain(monkeypatch)

    def broken(ctx):
        raise RuntimeError("listing failed")

    monkeypatch.setattr(_run, "built_files", broken)
    with pytest.raises(RuntimeError):
        _run.build_book_assemble(str(accepted_book))
    assert read_status(_folder(accepted_book))["state"] != "running"


def test_a_terminate_signal_ends_the_status_interrupted_and_restores_the_handler(
    accepted_book, monkeypatch
):
    import signal

    book_kit.stub_toolchain(monkeypatch)
    before = signal.getsignal(signal.SIGTERM)

    def terminate(ctx):
        signal.raise_signal(signal.SIGTERM)

    monkeypatch.setitem(_run._STEPS, "pdf", terminate)
    with pytest.raises(KeyboardInterrupt):
        _run.build_book_assemble(str(accepted_book))
    assert read_status(_folder(accepted_book))["state"] == "interrupted"
    assert signal.getsignal(signal.SIGTERM) is before


def test_a_run_off_the_main_thread_leaves_the_signal_handler_alone(accepted_book, monkeypatch):
    import signal
    import threading

    book_kit.stub_toolchain(monkeypatch)
    before = signal.getsignal(signal.SIGTERM)
    seen = []
    worker = threading.Thread(
        target=lambda: seen.append(_run.build_book_assemble(str(accepted_book))["state"])
    )
    worker.start()
    worker.join()
    assert seen == ["done"] and signal.getsignal(signal.SIGTERM) is before


@pytest.fixture
def blocked_book(accepted_book, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    book_kit.stub_toolchain(monkeypatch)
    spec_path(accepted_book).write_text(book_kit.OUTLINE + "\nChanged.\n", encoding="utf-8")
    return accepted_book


def test_assemble_starts_a_run_naming_the_books_tex(blocked_book, tmp_path, monkeypatch):
    _in_claude(tmp_path, monkeypatch)
    payload = _run.build_book_assemble(str(blocked_book))
    assert payload["stopped_at"]["step"] == "units"
    tex = book_tex(blocked_book)
    assert not tex.exists()
    (row,) = _log.rows()
    assert (row["kind"], row["session"]) == ("start", "cc1")
    assert row["draft"] == f"content/rendered/{blocked_book.name}/book.tex"


def test_a_second_assembly_adds_no_start(blocked_book, tmp_path, monkeypatch):
    _in_claude(tmp_path, monkeypatch)
    for _ in range(2):
        _run.build_book_assemble(str(blocked_book))
    assert [row["kind"] for row in _log.rows()] == ["start"]


def test_assemble_outside_a_session_writes_no_start(blocked_book):
    _run.build_book_assemble(str(blocked_book))
    assert not _log.path().exists()


def test_a_subagents_assembly_leaves_the_main_agents_draft_its_spend(
    blocked_book, tmp_path, monkeypatch
):
    draft = config.DRAFTS_DIR / "x" / "y.md"
    draft.parent.mkdir()
    draft.write_text("text\n", encoding="utf-8")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    session = Session(tmp_path / "claude")
    _start(session, "main")
    session.spend("main", 100)
    command = f"python -m chitragupta.draft book assemble content/drafts/{blocked_book.name}"
    call_id = session.call("sub", command)
    _run.build_book_assemble(str(blocked_book))
    session.answer("sub", call_id)
    session.spend("main", 10)
    _mark_it(session, "main")
    assert [(row["kind"], row["agent"]) for row in _log.rows()] == [
        ("start", None),
        ("start", "sub"),
        ("mark", None),
    ]
    assert _totals() == {"x/y.md": 110}
