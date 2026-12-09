import ast
import json
import os
import signal
import sys
from pathlib import Path

import pytest

from chitragupta.cli import _run
from chitragupta.core import events, verdicts
from chitragupta.core.corpus.ledger_refusals import NoLedger
from chitragupta.core.figure._commands import FigureUnreadable
from chitragupta.core.refusals import NotFound, Refusal, ToolMissing, UsageRefused


def _notice(text, channel):
    return {"kind": "notice", "channel": channel, "text": text}


def test_a_report_notice_is_a_stdout_line_and_a_note_a_stderr_line(capsys):
    _run.render_event(_notice("Wrote x.md", "report"))
    _run.render_event(_notice("[note] y", "note"))
    assert capsys.readouterr() == ("Wrote x.md\n", "[note] y\n")


def test_under_json_a_report_notice_moves_to_stderr(capsys):
    _run.render_event(_notice("accepted `a1`", "report"), as_json=True)
    _run.render_event(_notice("[note] y", "note"), as_json=True)
    assert capsys.readouterr() == ("", "accepted `a1`\n[note] y\n")


def test_an_event_kind_with_no_renderer_is_refused_loudly():
    with pytest.raises(ValueError, match="'parsed'"):
        _run.render_event({"kind": "parsed", "citekey": "k"})


@pytest.mark.parametrize("as_json", [False, True])
def test_an_interrupted_pool_is_a_stderr_line_after_a_blank_one(capsys, as_json):
    _run.render_event({"kind": "interrupted", "detail": "3/9 document(s) parsed"}, as_json=as_json)
    assert capsys.readouterr() == (
        "",
        "\n  interrupted -- 3/9 document(s) parsed. Work already finished is kept; "
        "re-run to continue.\n",
    )


def test_notices_prints_what_the_core_emits_while_it_is_installed(capsys):
    with _run.notices():
        events.emit(_notice("inside", "note"))
    events.emit(_notice("outside", "note"))
    assert capsys.readouterr() == ("", "inside\n")


def test_notices_under_json_keeps_stdout_for_the_document(capsys):
    with _run.notices(as_json=True):
        events.emit(_notice("inside", "report"))
    assert capsys.readouterr() == ("", "inside\n")


def test_a_refusal_is_printed_in_the_style_of_its_most_specific_class():
    table = {Refusal: ("[error] ", "stdout"), ToolMissing: ("[missing-binary] ", "stdout")}
    assert _run.refusal_style(ToolMissing("no pandoc"), table) == ("[missing-binary] ", "stdout")
    assert _run.refusal_style(NotFound("no draft"), table) == ("[error] ", "stdout")
    assert _run.refusal_style(NotFound("no draft"), {}) == ("", "stderr")


def test_a_path_naming_no_file_is_bare_on_stderr_whatever_the_table(capsys):
    table = {Refusal: ("[error] ", "stdout"), NotFound: ("[error] ", "stdout")}
    refused = NotFound("x: no such file: a.md", exit_code=2)
    assert _run.refusal_style(refused, table) == ("", "stderr")
    assert _run.refusal_style(NotFound("no draft", exit_code=3), table) == ("[error] ", "stdout")
    assert _run.refusal_style(FigureUnreadable("gone"), table) == ("[error] ", "stdout")
    assert _run.print_refusal(refused, table) == 2
    assert capsys.readouterr() == ("", "x: no such file: a.md\n")


def test_print_refusal_writes_the_bare_message_and_returns_its_code(capsys):
    assert _run.print_refusal(NotFound("no draft at x.md"), {}) == 1
    assert _run.print_refusal(NotFound("gone", exit_code=3), {Refusal: ("  ", "stdout")}) == 3
    assert capsys.readouterr() == ("  gone\n", "no draft at x.md\n")


def counted(payload):
    return 1 if payload["n"] else 0


@pytest.fixture
def verdict(monkeypatch):
    monkeypatch.setitem(verdicts.VERDICTS, "x run", f"{__name__}:counted")


def _render(payload):
    return f"n={payload['n']}\n"


def test_run_prints_the_text_and_exits_with_the_verdict(capsys, verdict):
    assert _run.run("x run", lambda: {"n": 2}, _render) == 1
    assert _run.run("x run", lambda: {"n": 0}, _render) == 0
    assert capsys.readouterr() == ("n=2\nn=0\n", "")


def test_run_prints_what_the_builder_returned_as_json(capsys, verdict):
    payload = {"n": 1, "b": ["é"]}
    assert _run.run("x run", lambda: payload, _render, as_json=True) == 1
    sorted_out = _run.run(
        "x run", lambda: payload, _render, as_json=True, json_options={"sort_keys": True}
    )
    assert sorted_out == 1
    out = capsys.readouterr().out
    assert (
        out
        == json.dumps(payload, indent=2)
        + "\n"
        + json.dumps(payload, indent=2, sort_keys=True)
        + "\n"
    )


def test_run_renders_the_builders_events_while_it_works(capsys):
    def build():
        events.emit(_notice("working", "report"))
        return {"n": 0}

    assert _run.run("x run", build, _render) == 0
    assert _run.run("x run", build, _render, as_json=True) == 0
    assert capsys.readouterr() == ('working\nn=0\n{\n  "n": 0\n}\n', "working\n")


def test_run_prints_its_own_event_kinds_as_they_arrive_and_the_rest_as_notices(capsys):
    def build():
        events.emit({"kind": "step", "n": 1})
        events.emit(_notice("a note", "note"))
        return {"n": 2}

    def step(event):
        print(f"step {event['n']}")

    assert _run.run("x run", build, _render, progress={"step": step}) == 0
    assert capsys.readouterr() == ("step 1\nn=2\n", "a note\n")


def test_run_prints_a_refusal_and_nothing_on_stdout(capsys):
    def build():
        raise UsageRefused("flags do not combine")

    assert _run.run("x run", build, _render) == 2
    assert _run.run("x run", build, _render, refusals={Refusal: ("[error] ", "stderr")}) == 2
    assert capsys.readouterr() == ("", "flags do not combine\n[error] flags do not combine\n")


def test_run_lets_anything_but_a_refusal_through():
    def build():
        raise KeyError("a bug")

    with pytest.raises(KeyError):
        _run.run("x run", build, _render)


def test_run_catches_only_the_refusals_it_is_told_to(capsys):
    def build():
        raise ToolMissing("pandoc")

    assert _run.run("x run", build, _render, catch=(ToolMissing,)) == 1
    with pytest.raises(ToolMissing):
        _run.run("x run", build, _render, catch=(NotFound, UsageRefused))
    assert capsys.readouterr() == ("", "pandoc\n")


def test_run_keeps_the_not_yet_printed_keys_off_the_json(capsys, verdict):
    payload = {"n": 1, "later": "x"}
    assert _run.run("x run", lambda: payload, _render, as_json=True, not_yet_printed=("later",))
    assert _run.run("x run", lambda: payload, _render, not_yet_printed=("later",)) == 1
    assert capsys.readouterr().out == json.dumps({"n": 1}, indent=2) + "\nn=1\n"


def test_the_runner_imports_only_the_standard_library_and_the_core():
    tree = ast.parse(Path(_run.__file__).read_text(encoding="utf-8"))
    names = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    names |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    outside = {name for name in names if name.split(".")[0] not in sys.stdlib_module_names}
    assert outside
    assert all(
        name == "chitragupta.core" or name.startswith("chitragupta.core.") for name in outside
    )


@pytest.fixture
def enveloped_refusal():
    exc = NotFound("no draft at x.md", exit_code=3)
    exc.envelope = {
        "verb": "x run",
        "command": "python -m chitragupta.x run --json",
        "version": "v",
    }
    exc.notes = ("[note] one",)
    return exc


def test_under_json_a_refusal_is_its_sentence_on_stderr_and_its_document_on_stdout(
    capsys, enveloped_refusal
):
    table = {Refusal: ("[error] ", "stdout")}
    assert _run.print_refusal(enveloped_refusal, table, as_json=True) == 3
    out, err = capsys.readouterr()
    assert err == "[error] no draft at x.md\n"
    assert json.loads(out) == {
        **enveloped_refusal.envelope,
        "refusal": {"reason": "not_found", "message": "no draft at x.md", "exit_code": 3},
        "notes": ["[note] one"],
    }


def test_run_under_json_prints_a_caught_refusal_as_its_document(capsys, enveloped_refusal):
    def build():
        raise enveloped_refusal

    assert _run.run("x run", build, _render, as_json=True) == 3
    out, err = capsys.readouterr()
    assert json.loads(out)["refusal"]["reason"] == "not_found"
    assert err == "no draft at x.md\n"


def test_run_under_json_prints_a_missing_ledger_only_where_a_dispatcher_would(capsys):
    exc = NoLedger("No ledger here.", exit_code=3)
    exc.envelope = {"verb": "draft x", "command": "c", "version": "v"}

    def build():
        raise exc

    assert _run.run("draft x", build, _render, as_json=True, catch=(UsageRefused,)) == 1
    refusal = json.loads(capsys.readouterr().out)["refusal"]
    assert (refusal["reason"], refusal["exit_code"]) == ("no_ledger", 1)
    for verb, as_json in (("draft x", False), ("figure x", True)):
        with pytest.raises(NoLedger):
            _run.run(verb, build, _render, as_json=as_json, catch=(UsageRefused,))


def test_run_with_a_document_shown_by_an_event_prints_it_once_and_no_refusal_after(
    capsys, enveloped_refusal, verdict
):
    def build(refuse):
        events.emit({"kind": "report", "n": 3})
        if refuse:
            raise enveloped_refusal
        return {"n": 0}

    def report(event):
        print(json.dumps({"n": event["n"]}))

    options = {"as_json": True, "progress": {"report": report}, "shown_by": "report"}
    assert _run.run("x run", lambda: build(False), _render, **options) == 0
    assert _run.run("x run", lambda: build(True), _render, **options) == 3
    assert capsys.readouterr() == ('{"n": 3}\n{"n": 3}\n', "no draft at x.md\n")


START = {"kind": "start", "verb": "corpus sync", "command": "c", "version": "v"}


def test_a_line_is_written_with_sigint_held_off_and_the_mask_put_back(monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(signal, "SIG_BLOCK", "block", raising=False)
    monkeypatch.setattr(signal, "SIG_SETMASK", "set", raising=False)

    def mask(how, signals):
        seen.append((how, set(signals), capsys.readouterr().out))
        return {"before"}

    monkeypatch.setattr(signal, "pthread_sigmask", mask, raising=False)
    _run.write_line(START)
    assert seen == [("block", {signal.SIGINT}, ""), ("set", {"before"}, json.dumps(START) + "\n")]


def test_with_no_signal_mask_a_line_is_written_all_the_same(monkeypatch, capsys):
    monkeypatch.delattr(signal, "pthread_sigmask", raising=False)
    _run.write_line(START)
    assert capsys.readouterr().out == json.dumps(START) + "\n"


class _Buffered:
    def __init__(self, fd, inside):
        self.fd, self.inside, self.text, self.busy = fd, inside, "", False

    def fileno(self):
        return self.fd

    def write(self, text):
        if self.busy:
            raise RuntimeError("reentrant call inside <_io.BufferedWriter name='<stdout>'>")
        self.text += text

    def flush(self):
        if self.busy:
            raise RuntimeError("reentrant call inside <_io.BufferedWriter name='<stdout>'>")
        self.busy = True
        try:
            self.inside()
        finally:
            self.busy = False


def test_a_line_written_by_a_handler_inside_a_flush_reaches_the_descriptor(monkeypatch):
    read, write = os.pipe()
    stopped = {"kind": "interrupted", "detail": "fake pool"}
    monkeypatch.setattr(sys, "stdout", _Buffered(write, lambda: _run.write_line(stopped)))
    _run.write_line(START)
    os.close(write)
    with os.fdopen(read, encoding="utf-8") as found:
        assert found.read() == json.dumps(stopped) + "\n"
    assert sys.stdout.text == json.dumps(START) + "\n"
