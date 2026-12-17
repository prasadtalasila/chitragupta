import json

import pytest

from chitragupta.core.draft.book import _run
from chitragupta.core.draft.book._context import Stop
from chitragupta.core.draft.book._status import read_status, status_path
from chitragupta.core.draft.book._types import AssembleStatus
from chitragupta.core.draft.spec import spec_path
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.refusals import Conflict
from tests.core.draft import book_kit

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
