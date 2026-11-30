import argparse
import json

import pytest

from chitragupta.cli.review import _emit
from chitragupta.core import config, events, review
from chitragupta.core.refusals import ToolMissing, UsageRefused
from tests.conftest import content_draft, with_appended


def _build(report, written, notice=None):
    def build(path):
        if notice is not None:
            events.emit(notice)
        review.show({**report, "draft": str(path)})
        return {**report, "draft": str(path), "written": written}

    return build


def test_formats_splits_strips_and_drops_empties():
    assert _emit.formats(argparse.Namespace(formats=" md, pdf ,,tex")) == ["md", "pdf", "tex"]


def test_written_lines_keep_the_fixed_order_and_the_padded_label():
    assert _emit.written_lines({"json": "a.json", "md": "a.md", "pdf": "a.pdf"}) == (
        "  md   a.md\n  pdf  a.pdf\n  json a.json\n"
    )


def test_a_missing_draft_is_refused_before_the_build_runs(isolated_config, capsys):
    called = []
    missing = config.DRAFTS_DIR / "nope.md"
    assert _emit.run(str(missing), called.append, lambda r: "", as_json=False) == 1
    assert called == []
    assert capsys.readouterr().err == f"No such draft: {missing}\n"


def test_the_text_prints_when_shown_then_the_summary(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    build = _build({"aid": "demo"}, {"md": "d.demo.md"})
    assert _emit.run(str(draft), build, lambda r: f"report on {r['draft']}\n", as_json=False) == 0
    captured = capsys.readouterr()
    assert captured.out == f"report on {draft}\n  md   d.demo.md\n"
    assert captured.err == ""


def test_json_prints_the_report_then_what_was_written(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    build = _build({"aid": "demo"}, {"md": "d.demo.md"})
    assert _emit.run(str(draft), build, lambda r: "unused", as_json=True) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {
        "aid": "demo",
        "draft": str(draft),
        "written": {"md": "d.demo.md"},
    }
    assert captured.err == "  md   d.demo.md\n"


def test_the_json_is_the_shown_report_with_written_appended(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    build = _build({"aid": "demo"}, {"md": "d.demo.md"})
    _emit.run(str(draft), build, lambda r: "unused", as_json=True)
    shown = json.dumps({"aid": "demo", "draft": str(draft)}, indent=2)
    assert capsys.readouterr().out == with_appended(shown, written={"md": "d.demo.md"})


def test_any_other_event_is_rendered_as_a_notice(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    notice = events.Notice(kind="notice", channel="report", text="a note")
    build = _build({"aid": "demo"}, {}, notice)
    assert _emit.run(str(draft), build, lambda r: "the report\n", as_json=True) == 0
    captured = capsys.readouterr()
    assert captured.err == "a note\n"
    assert json.loads(captured.out)["aid"] == "demo"


def test_a_listed_refusal_before_the_report_shows_is_printed_with_its_style(
    isolated_config, capsys
):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")

    def build(_path):
        raise ToolMissing("no model", exit_code=0)

    table = {ToolMissing: ("demo: not run -- ", "stderr")}
    assert _emit.run(str(draft), build, lambda r: "", as_json=False, refusals=table) == 0
    assert capsys.readouterr() == ("", "demo: not run -- no model\n")


def test_a_listed_refusal_after_the_report_shows_is_raised(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")

    def build(path):
        review.show({"aid": "demo", "draft": str(path)})
        raise UsageRefused("too late")

    with pytest.raises(UsageRefused):
        _emit.run(
            str(draft),
            build,
            lambda r: "shown\n",
            as_json=False,
            refusals={UsageRefused: ("", "stderr")},
        )
    assert capsys.readouterr().out == "shown\n"


def test_a_failure_after_the_report_shows_still_prints_it_under_json(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")

    def build(path):
        review.show({"aid": "demo", "draft": str(path)})
        raise RuntimeError("filing failed")

    with pytest.raises(RuntimeError):
        _emit.run(str(draft), build, lambda r: "unused", as_json=True)
    assert capsys.readouterr().out == (
        json.dumps({"aid": "demo", "draft": str(draft)}, indent=2) + "\n"
    )


def test_an_unlisted_refusal_is_not_caught(isolated_config):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")

    def build(_path):
        raise UsageRefused("not listed")

    with pytest.raises(UsageRefused):
        _emit.run(str(draft), build, lambda r: "", as_json=False)


def test_the_draft_check_names_the_noun_it_was_given(isolated_config, capsys):
    missing = config.DRAFTS_DIR / "book.tex"
    assert (
        _emit.run(str(missing), list, lambda r: "", as_json=False, what="assembled document") == 1
    )
    assert capsys.readouterr().err == f"No such assembled document: {missing}\n"


def test_fields_not_yet_printed_stay_off_the_json(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    build = _build({"aid": "demo", "extra": 1}, {})
    assert _emit.run(str(draft), build, lambda r: "", as_json=True, not_yet_printed=("extra",)) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed == {"aid": "demo", "draft": str(draft), "written": {}}
