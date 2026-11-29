import argparse
import json

from chitragupta.cli.review import _emit
from chitragupta.core import config, events, review
from tests.conftest import content_draft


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


def test_json_prints_the_report_without_what_was_written(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    build = _build({"aid": "demo"}, {"md": "d.demo.md"})
    assert _emit.run(str(draft), build, lambda r: "unused", as_json=True) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"aid": "demo", "draft": str(draft)}
    assert captured.err == "  md   d.demo.md\n"


def test_any_other_event_is_rendered_as_a_notice(isolated_config, capsys):
    draft = content_draft(isolated_config, "drafts/d.md")
    draft.write_text("x\n", encoding="utf-8")
    notice = events.Notice(kind="notice", channel="report", text="a note")
    build = _build({"aid": "demo"}, {}, notice)
    assert _emit.run(str(draft), build, lambda r: "the report\n", as_json=True) == 0
    captured = capsys.readouterr()
    assert captured.err == "a note\n"
    assert json.loads(captured.out)["aid"] == "demo"
