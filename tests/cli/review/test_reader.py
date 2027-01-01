import json

import pytest

from chitragupta import review as review_main
from chitragupta.core.review import report_path
from tests.cli._same_dict import assert_same_dict
from tests.core.review.reader_kit import (
    draft,
    DRAFT,
    correction,
    described,
    hand_over,
    read_as,
    wording,
)


def ran(*argv, code=0):
    assert review_main.main(["reader", *map(str, argv)]) == code


def test_the_text_gives_the_counts_what_was_left_out_and_the_report(draft, capsys):
    hand_over(draft, [wording(), correction(), wording("nowhere")])
    ran(draft, "--card", "mine", "--formats", "md")
    lines = capsys.readouterr().out.split("\n")
    assert lines[0] == f"Reader read-through: {draft}"
    assert lines[1] == "  mine: 1 wording, 1 correction"
    assert "Finding 3 of those given was left out" in lines[4]
    assert lines[-2] == f"Report: {report_path(draft, 'reader')}"
    draft.write_text(DRAFT.replace("926", "927"), encoding="utf-8")
    ran(draft)
    out = capsys.readouterr().out
    assert "mine: 1 wording, 0 corrections; stale: the draft changed since" in out
    assert "not shown: 1 finding on changed words" in out


def test_an_empty_hand_over_says_what_it_replaced(draft, capsys):
    hand_over(draft, [wording(), correction()])
    ran(draft, "--card", "mine", "--formats", "md")
    hand_over(draft, [])
    ran(draft, "--card", "mine", "--formats", "md")
    assert "The hand-over held no findings. It replaces 2 earlier ones." in capsys.readouterr().out
    ran(draft)
    assert "held no findings" not in capsys.readouterr().out


def test_a_hand_over_left_out_whole_is_refused_with_its_reasons(draft, capsys):
    hand_over(draft, [wording("nowhere")])
    ran(draft, "--card", "mine", "--formats", "md", code=2)
    captured = capsys.readouterr()
    assert "nothing was filed" in captured.err and "Finding 1 of those given" in captured.err
    assert "0 wording" not in captured.out
    hand_over(draft, [wording("nowhere")])
    ran(draft, "--card", "mine", "--formats", "md", "--json", code=2)
    refusal = json.loads(capsys.readouterr().out)["refusal"]
    assert refusal["reason"] == "usage"
    assert "its quote is not in the draft as written" in refusal["message"]


def test_the_text_stays_short_with_two_hundred_corrections(capsys, draft):
    long = " ".join(["word"] * 100)
    draft.write_text("\n\n".join(f"N{n} is {long}." for n in range(200)), encoding="utf-8")
    found = [correction(f"N{n}", why=long, fix=long) for n in range(200)]
    hand_over(draft, [*found, *(wording(f"no {n} {long}") for n in range(60))])
    ran(draft, "--card", "mine", "--formats", "md")
    out = capsys.readouterr().out
    assert "0 wording, 200 corrections" in out and "and 40 more" in out
    assert len(out) < 12_000


def test_the_glossary_lines_are_printed_and_cut(draft, capsys):
    from chitragupta.cli.review.reader import MAX_LINE, render_text

    line = {"term": "log", "title": "One", "definition": "x" * 500, "unit": "a", "sentence": "s"}
    empty = {
        "states": [],
        "findings": [],
        "gone": [],
        "settled": {},
        "dropped": [],
        "found": None,
        "replaced": None,
    }
    out = render_text({"draft": str(draft), **empty, "glossary": [line]})
    (shown,) = [each for each in out.split("\n") if "log (One): xxx" in each]
    assert shown.endswith("...") and len(shown) == MAX_LINE + 5


def test_a_models_words_cannot_drive_the_terminal(draft):
    from chitragupta.cli.review.reader import render_marked, render_text

    said = "log\x1b[2J\x07"
    standing = {"draft": str(draft), "states": [], "findings": [], "gone": [], "settled": {}}
    line = {"term": said, "title": said, "definition": said, "unit": "a", "sentence": "s"}
    text = {**standing, "dropped": [said], "found": None, "replaced": None, "glossary": [line]}
    marked = {"card": "mine", "term": said, "knows": True, "changed": True}
    for out in (render_text(text), render_marked({**standing, "marked": marked})):
        assert "\\x1b[2J\\x07" in out and all(c.isprintable() or c == "\n" for c in out)


def test_the_text_and_the_json_are_one_dict(draft, capsys):
    hand_over(draft, [wording()])
    ran(draft, "--card", "mine", "--formats", "md")
    capsys.readouterr()
    assert assert_same_dict("review reader", [str(draft)], capsys)["view"] == "report"
    argv = [str(draft), "--card", "mine", "--brief"]
    found = assert_same_dict("review reader", argv, capsys, key="brief")
    assert (found["view"], found["command"].count("--brief")) == ("brief", 1)


def test_the_brief_is_printed_and_files_nothing(draft, capsys):
    ran(draft, "--card", "mine", "--brief")
    out = capsys.readouterr().out
    assert out.startswith("# Mine\n") and "# Taught in earlier chapters" in out
    ran(draft, "--card", "mine", "--brief", "--json")
    said = json.loads(capsys.readouterr().out)
    assert (said["card"], said["taught"]["terms"]) == ("mine", [])
    assert not report_path(draft, "reader").exists()


def test_alone_is_no_option(draft, capsys):
    hand_over(draft, [wording()])
    with pytest.raises(SystemExit):
        review_main.main(["reader", str(draft), "--card", "mine", "--alone"])
    assert "--alone" in capsys.readouterr().err
    assert not report_path(draft, "reader", "json").exists()


def test_a_word_is_marked_and_taken_off(draft, capsys):
    described(draft)
    one = read_as(draft, [wording(), wording("state machine", term=None)])["findings"][0]["id"]
    for argv, said in (
        (("--knows", one), "broker is known to mine in this draft."),
        (("--knows", one), "broker is known to mine in this draft, as it was before."),
        (("--forgets", "Broker"), "Broker is no longer known to mine in this draft."),
    ):
        ran(draft, "--card", "mine", *argv)
        out = capsys.readouterr().out
        assert f"\n  {said}\n" in out and "  mine: " in out
    ran(draft, "--card", "mine", "--forgets", "broker", code=1)
    assert "not among the words" in capsys.readouterr().err
    argv = [str(draft), "--card", "mine", "--knows", one]
    ran(*argv)
    capsys.readouterr()
    assert assert_same_dict("review reader", argv, capsys, key="known")["marked"]["knows"] is True


def test_a_reading_that_did_not_find_an_earlier_one_again_says_so(draft, capsys):
    read_as(draft, [wording(), correction()])
    hand_over(draft, [correction()])
    ran(draft, "--card", "mine", "--formats", "md")
    assert "\n  It replaces 1 earlier one it did not find again.\n" in capsys.readouterr().out


def test_refusals_are_one_line_and_a_code(draft, capsys):
    ran(draft, code=1)
    assert "No reader has read" in capsys.readouterr().err
    ran(draft, "--brief", "--json", code=2)
    captured = capsys.readouterr()
    assert json.loads(captured.out)["refusal"]["reason"] == "usage"
    assert "--brief needs --card" in captured.err
    for flag in ("--knows", "--forgets"):
        ran(draft, "--card", "mine", flag, "x", "--formats", "md", code=2)
        assert f"--formats does not go with {flag}" in capsys.readouterr().err
    ran(draft, "--knows", "x", code=2)
    assert "need --card" in capsys.readouterr().err
    hand_over(draft, [wording()], section=3)
    ran(draft, "--card", "mine", code=2)
    assert "`section`" in capsys.readouterr().err
