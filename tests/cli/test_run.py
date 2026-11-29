import pytest

from chitragupta.cli import _run
from chitragupta.core import events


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


def test_notices_prints_what_the_core_emits_while_it_is_installed(capsys):
    with _run.notices():
        events.emit(_notice("inside", "note"))
    events.emit(_notice("outside", "note"))
    assert capsys.readouterr() == ("", "inside\n")


def test_notices_under_json_keeps_stdout_for_the_document(capsys):
    with _run.notices(as_json=True):
        events.emit(_notice("inside", "report"))
    assert capsys.readouterr() == ("", "inside\n")
