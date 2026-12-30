import json
import os
import shlex
from functools import partial
from pathlib import Path

import pytest

from chitragupta.core import _file_lock, review
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.progname import shell_line
from chitragupta.core.refusals import WriterBusy
from chitragupta.core.review import agenda
from chitragupta.core.review.agenda import _accept
from tests.conftest import content_draft

SENTENCE = "Digital twins are widely deployed in industry."


@pytest.fixture
def draft(isolated_config, monkeypatch):
    return _a_draft(isolated_config, monkeypatch, "drafts/t/survey.md")


def _a_draft(isolated_config, monkeypatch, name):
    path = content_draft(isolated_config, name)
    path.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
    monkeypatch.setattr(
        agenda._sources.style_check,
        "check",
        lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
    )
    filed = review.write_json(
        path, "uncited", {"findings": [{"id": "u1", "line": 3, "sentence": SENTENCE}]}
    )
    os.utime(filed, (1_000_000, 1_000_000))
    return path


def _only_id(draft):
    return agenda.collect_agenda(draft).items[0].id


def test_unaccept_round_trip(draft):
    item_id = _only_id(draft)
    agenda.build_agenda(draft, accept=[item_id], formats=["md"])
    assert agenda.collect_agenda(draft).items == []
    payload = agenda.build_agenda(draft, unaccept=[item_id], formats=["md"])
    assert payload["unaccepted_now"] == [
        f"un-accepted `{item_id}`: the agenda raises it again while its words are unchanged"
    ]
    assert [item.id for item in agenda.collect_agenda(draft).items] == [item_id]
    record = json.loads(_accept.accepted_path(draft).read_text(encoding="utf-8"))
    assert record["accepted"] == []
    assert record["command"].endswith(f"--unaccept {item_id}")


def test_an_id_not_in_the_record_is_refused_and_nothing_is_written(draft):
    item_id = _only_id(draft)
    agenda.build_agenda(draft, accept=[item_id], formats=["md"])
    before = _accept.accepted_path(draft).read_text(encoding="utf-8")
    with pytest.raises(
        _accept.NotAcceptable, match="not in this draft's acceptance record"
    ) as raised:
        agenda.build_agenda(draft, unaccept=[item_id, "deadbeef0000"], formats=["md"])
    assert raised.value.exit_code == 2
    assert _accept.accepted_path(draft).read_text(encoding="utf-8") == before


def test_an_unreadable_record_is_not_rewritten(draft):
    path = _accept.accepted_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{", encoding="utf-8")
    with pytest.raises(_accept.RecordUnreadable, match="unreadable") as raised:
        agenda.build_agenda(draft, unaccept=["deadbeef0000"], formats=["md"])
    assert raised.value.REASON == "record_unreadable"
    assert isinstance(raised.value, _accept.NotAcceptable)
    assert path.read_text(encoding="utf-8") == "{"


def test_a_run_without_unaccept_says_nothing_was_unaccepted(draft):
    assert agenda.build_agenda(draft, formats=["md"])["unaccepted_now"] == []


def test_a_refused_unaccept_writes_no_accept_of_the_same_run(draft):
    with pytest.raises(_accept.NotAcceptable, match="not in this draft's acceptance record"):
        agenda.build_agenda(draft, accept=[_only_id(draft)], unaccept=["bad"], formats=["md"])
    assert not _accept.accepted_path(draft).exists()


def test_an_id_accepted_in_the_same_run_may_be_unaccepted(draft):
    item_id = _only_id(draft)
    agenda.build_agenda(draft, accept=[item_id], unaccept=[item_id], formats=["md"])
    assert _accept.load(draft).records == []


def test_a_refused_unaccept_under_baseline_writes_nothing(draft, tmp_path):
    ledger.connect().close()
    baseline = tmp_path / "baseline.agenda.json"
    baseline.write_text(json.dumps({"aid": "agenda", "items": []}), encoding="utf-8")
    with pytest.raises(_accept.NotAcceptable):
        agenda.build_agenda_recheck(
            draft, baseline, accept=[_only_id(draft)], unaccept=["bad"], formats=["md"]
        )
    assert not _accept.accepted_path(draft).exists()
    assert not review.report_path(draft, "agenda", "json").exists()


@pytest.fixture
def renders(monkeypatch):
    from chitragupta.core.draft import render_output

    made = []

    def render(request):
        fmt = request.output_format
        made.append(fmt)
        out = Path(request.output_dir) / Path(request.input_path).with_suffix(f".{fmt}").name
        out.write_text(fmt, encoding="utf-8")
        return out

    monkeypatch.setattr(render_output, "render", render)
    return made


def _earlier_renders(draft):
    paths = [review.report_path(draft, "agenda", fmt) for fmt in ("tex", "pdf")]
    paths[0].parent.mkdir(parents=True, exist_ok=True)
    for path in paths:
        path.write_text("earlier", encoding="utf-8")
    return paths


def _removed_note(draft):
    return (
        "removed this agenda's earlier tex and pdf: an accept or un-accept files only its .md "
        f"and .json, so they would no longer match it; {_rerun(draft)} to render them again"
    )


def _rerun(draft):
    again = shell_line(["chitragupta", "review", "agenda", draft_relpath(draft)])
    if again is None:
        return f"run the bare review agenda again for the draft {draft_relpath(draft)}"
    return f"run `{again}`"


def test_a_bare_run_still_renders_every_format(draft, renders):
    payload = agenda.build_agenda(draft)
    assert renders == ["tex", "pdf"]
    assert set(payload["written"]) == {"md", "tex", "pdf", "json"}


@pytest.mark.parametrize("change", ["accept", "unaccept"])
def test_an_accept_or_unaccept_files_markdown_and_json_and_drops_the_old_renders(
    draft, renders, change
):
    item_id = _only_id(draft)
    if change == "unaccept":
        agenda.build_agenda(draft, accept=[item_id], formats=["md"])
    neighbour = review.report_path(draft, "uncited", "json")
    other_pdf = review.report_path(draft, "verbatim", "pdf")
    other_pdf.write_text("kept", encoding="utf-8")
    earlier = _earlier_renders(draft)
    payload = agenda.build_agenda(draft, **{change: [item_id]})
    assert renders == []
    assert set(payload["written"]) == {"md", "json"}
    assert not any(path.exists() for path in earlier)
    assert neighbour.exists() and other_pdf.read_text(encoding="utf-8") == "kept"
    assert _removed_note(draft) in payload["notes"]
    filed = json.loads(review.report_path(draft, "agenda", "json").read_text(encoding="utf-8"))
    assert _removed_note(draft) in filed["notes"]


def test_an_accept_with_no_earlier_renders_says_nothing_of_them(draft, renders):
    payload = agenda.build_agenda(draft, accept=[_only_id(draft)])
    assert renders == []
    assert not any("earlier" in note for note in payload["notes"])


@pytest.mark.parametrize("windows", [False, True])
@pytest.mark.parametrize("name", ["drafts/t/my survey.md", "drafts/t/a;b$(touch x).md"])
def test_the_rerender_advice_is_a_safe_command_or_words(
    isolated_config, monkeypatch, name, windows
):
    monkeypatch.setattr(agenda, "shell_line", partial(shell_line, windows=windows))
    draft = _a_draft(isolated_config, monkeypatch, name)
    _earlier_renders(draft)
    payload = agenda.build_agenda(draft, accept=[_only_id(draft)], formats=["md"])
    [note] = [note for note in payload["notes"] if note.startswith("removed this agenda's")]
    rel = draft_relpath(draft)
    words = ["chitragupta", "review", "agenda", rel]
    if not windows:
        command = note.split("; run `", 1)[1].rsplit("` to render", 1)[0]
        assert shlex.split(command) == words
    elif ";" in name:
        assert f"; run the bare review agenda again for the draft {rel} to render" in note
        assert "`" not in note
    else:
        assert f'; run `chitragupta review agenda "{rel}"` to render' in note


@pytest.mark.parametrize("flag", ["accept", "unaccept"])
def test_the_record_is_held_from_reading_the_agenda_to_writing_the_answer(draft, monkeypatch, flag):
    item_id = _only_id(draft)
    if flag == "unaccept":
        agenda.build_agenda(draft, accept=[item_id], formats=["md"])
    held = []
    for name in ("load", "write"):
        real = getattr(_accept, name)

        def seen(path, *args, real=real):
            held.append(_file_lock.is_held(_accept.lock_path(path)))
            return real(path, *args)

        monkeypatch.setattr(_accept, name, seen)
    getattr(agenda, f"_{flag}_ids")(draft, [item_id])
    assert len(held) >= 2 and all(held)
    assert not _file_lock.is_held(_accept.lock_path(draft))


def test_an_answer_that_waits_too_long_is_refused(draft, monkeypatch):
    monkeypatch.setattr(_accept, "WAIT_SECONDS", 0)
    item_id = _only_id(draft)
    with _file_lock.held(_accept.lock_path(draft)):
        with pytest.raises(WriterBusy, match="run this again"):
            agenda.build_agenda(draft, accept=[item_id], formats=["md"])
    assert not _accept.accepted_path(draft).exists()
