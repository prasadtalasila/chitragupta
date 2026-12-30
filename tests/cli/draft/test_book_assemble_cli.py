import json
import shlex

import pytest

from chitragupta.cli import main as front
from chitragupta.cli.draft import book as book_cli
from chitragupta.core.draft.book._run import AssembleEvent
from chitragupta.core.draft.book._status import status_path
from chitragupta.core.draft.dossier import init
from chitragupta.core.draft.spec._pipeline import book_tex
from tests.cli._same_dict import assert_same_lines, assert_stream
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


@pytest.fixture
def book(signed_book, monkeypatch):
    book_kit.write_units(signed_book)
    book_kit.accept_units(signed_book)
    book_kit.stub_toolchain(monkeypatch)
    return signed_book


def _forget(book):
    folder = book_tex(book).parent
    status_path(folder).unlink()
    for path in (folder / "formats").glob("*"):
        path.unlink()


def test_a_run_prints_each_step_as_it_ends_and_one_closing_line(book, capsys):
    assert front.main(["draft", "book", "assemble", str(book)]) == 0
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines[0].startswith("  [1/10] ok      Outline signed, every chapter accepted: 5 of 5")
    assert any(line.startswith("  [2/10] warn    Registry check: ") for line in lines)
    assert "  [10/10] skipped Style check and verbatim scan: not selected" in lines
    assert lines[-1].startswith("Assembled. Everything is under ")
    assert "running" not in out


def test_the_json_lines_are_the_same_run_and_render_to_the_same_text(book, capsys):
    lines = assert_same_lines(
        "draft book assemble", [str(book)], capsys, between=lambda: _forget(book)
    )
    assert_stream(lines, "result", AssembleEvent)
    assert lines[-1]["state"] == "done"
    assert lines[0]["command"].endswith(f"assemble {shlex.quote(str(book))} --json")


def test_the_options_reach_the_builder_and_the_command_names_them(book, capsys):
    code = front.main(
        ["draft", "book", "assemble", str(book), "--author", "Guest", "--no-pdf", "--json"]
    )
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert code == 0 and lines[0]["command"].split()[-4:-1] == ["--author", "Guest", "--no-pdf"]
    assert lines[-1]["options"] == {
        "author": "Guest",
        "pdf": False,
        "style": False,
        "verbatim": False,
    }


@pytest.mark.parametrize("json_flag", [[], ["--json"]], ids=["text", "json"])
def test_verbatim_runs_the_review_layers_own_scan_on_every_chapter(book, capsys, json_flag):
    for name in book_kit.UNITS:
        init(book_kit.draft(book, name), "textbook-chapter", False)
    argv = ["draft", "book", "assemble", str(book), "--no-pdf", "--verbatim", *json_flag]
    assert front.main(argv) == 0
    out = capsys.readouterr().out
    assert [f"Verbatim: {name}: 0 finding(s)" in out for name in book_kit.UNITS] == [True] * 5


def test_a_blocked_run_says_where_and_exits_1(signed_book, monkeypatch, capsys):
    book_kit.stub_toolchain(monkeypatch)
    book_kit.write_units(signed_book)
    assert front.main(["draft", "book", "assemble", str(signed_book)]) == 1
    out = capsys.readouterr().out
    assert (
        "  [1/10] FAILED  Outline signed, every chapter accepted: 5 chapter(s) are not accepted."
        in out
    )
    assert out.splitlines()[-1].startswith(
        "Stopped at step 1, Outline signed, every chapter accepted: "
    )


def test_a_book_with_no_outline_is_one_line_on_stderr_in_text_mode(isolated_config, capsys):
    book = isolated_config.DRAFTS_DIR / "nothing"
    assert front.main(["draft", "book", "assemble", str(book)]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err.startswith("[error] No spec at ")


def test_a_book_with_no_outline_is_a_refusal_line_under_json(isolated_config, capsys):
    book = isolated_config.DRAFTS_DIR / "nothing"
    assert front.main(["draft", "book", "assemble", str(book), "--json"]) == 1
    start, refusal = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert start["kind"] == "start" and refusal["kind"] == "refusal"
    assert refusal["refusal"]["reason"] == "outside_project"


def test_a_step_that_is_still_running_prints_nothing_until_it_ends():
    assert book_cli._step_lines({"step": {"state": "running", "number": 1, "title": "t"}}) == ""
    assert book_cli._step_lines({"step": {"state": "pending", "number": 1, "title": "t"}}) == ""


def test_the_help_names_every_option():
    parser = book_cli.build_parser()
    text = parser.parse_args(
        ["assemble", "b", "--no-pdf", "--style", "--verbatim", "--author", "A"]
    )
    assert (text.pdf, text.style, text.verbatim, text.author) == (False, True, True, "A")
    assert parser.parse_args(["assemble", "b"]).pdf is True


def test_status_says_when_nothing_was_assembled_and_exits_0(signed_book, capsys):
    assert front.main(["draft", "book", "status", str(signed_book)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("No assembly has run for ") and out.replace("\\", "/").endswith(
        "content/drafts/twins.\n"
    )


def test_status_prints_the_last_run_by_step_and_by_file_name(book, capsys):
    front.main(["draft", "book", "assemble", str(book)])
    capsys.readouterr()
    assert front.main(["draft", "book", "status", str(book)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("Assembly done: started 20")
    assert "  [1/10] ok      Outline signed, every chapter accepted: 5 of 5" in lines[1]
    assert "  book.pdf" in lines and "  pdf/01-preface.pdf" in lines


def test_status_of_a_stopped_run_says_where(signed_book, monkeypatch, capsys):
    book_kit.stub_toolchain(monkeypatch)
    book_kit.write_units(signed_book)
    front.main(["draft", "book", "assemble", str(signed_book)])
    capsys.readouterr()
    front.main(["draft", "book", "status", str(signed_book)])
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("Assembly blocked: started 20")
    assert "Stopped at units: 5 chapter(s) are not accepted." in out


def test_status_json_is_the_one_document(book, capsys):
    front.main(["draft", "book", "assemble", str(book), "--no-pdf"])
    capsys.readouterr()
    assert front.main(["draft", "book", "status", str(book), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["verb"] == "draft book status"
    assert document["assembly"]["options"]["pdf"] is False


def test_status_renders_its_text_from_its_document(book, capsys):
    from tests.cli._same_dict import assert_same_dict

    front.main(["draft", "book", "assemble", str(book)])
    capsys.readouterr()
    document = assert_same_dict("draft book status", [str(book)], capsys)
    assert document["assembly"]["state"] == "done"


def test_status_of_a_book_outside_the_drafts_folder_is_one_line(isolated_config, capsys):
    assert (
        front.main(["draft", "book", "status", str(isolated_config.CONTENT_DIR.parent / "x")]) == 1
    )
    assert capsys.readouterr().err.startswith("[error] ")


def test_a_notice_from_a_step_prints_as_any_command_prints_it(capsys):
    book_cli.render_event({"kind": "notice", "channel": "report", "text": "a line"})
    assert capsys.readouterr().out == "a line\n"
