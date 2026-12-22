import json

import pytest

from chitragupta.core import review
from chitragupta.core.draft.authorship import Run, _diff, _store, finish, person_step, start
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _authorship_render, authorship
from chitragupta.core.review.agenda._sources import AID_NAMES
from tests.core.draft.authorship.helpers import make_draft, old_checkpoint, write

SESSION = Run("codex", "s1")
SKILL = Run("codex", "s1", skill="survey-writer")
WORDS = " ".join(f"w{number}" for number in range(14))
EQUATION = "$$\nx = a + b\n$$\n"
CODE = "```\nx = 0.0\n```\n"
FIGURE = "<!-- figure: figures/step-response -->\n"


def _run(draft, text, skill=SKILL):
    start(draft, SESSION)
    write(draft, text)
    finish(draft, skill)


def _report(draft, **options):
    return authorship.build_authorship(draft, **options)


def _second_example():
    first = f"{WORDS}\n\n{EQUATION}"
    draft = make_draft(first)
    person_step(draft)
    second = f"{first}\none two three four five six\n\n{CODE}\n{FIGURE}"
    _run(draft, second)
    write(draft, second.replace("a + b", "a - b").replace("0.0", "1.0") + "\nseven eight\n")
    person_step(draft)
    return draft


def test_shares_and_kinds(isolated_config):
    report = _report(_second_example())

    assert report["units"] == 25
    assert report["rows"] == [
        {
            "author": "person",
            "words": 16,
            "equations": 1,
            "code": 0,
            "figures": 0,
            "written": 17,
            "kept": 17,
            "share": 68,
        },
        {
            "author": "agents",
            "words": 6,
            "equations": 0,
            "code": 1,
            "figures": 1,
            "written": 8,
            "kept": 8,
            "share": 32,
        },
    ]
    assert report["notes"] == []


def test_every_run_is_in_one_row(isolated_config):
    draft = make_draft("one\n")
    _run(draft, "one two three\n")
    _run(draft, "one two four five\n")

    person, agents = _report(draft)["rows"]

    assert (person["kept"], agents["written"], agents["kept"]) == (1, 4, 3)


def test_the_two_rows():
    rows = [
        _authorship_render.AuthorRow(
            author="person", words=13, equations=0, code=0, figures=0, written=16, kept=13, share=52
        ),
        _authorship_render.AuthorRow(
            author="agents", words=12, equations=0, code=0, figures=0, written=15, kept=12, share=48
        ),
    ]
    assert _authorship_render.table(rows) == [
        "author   words  equations  code  figures  written  kept  share",
        "person      13          0     0        0       16    13    52%",
        "agents      12          0     0        0       15    12    48%",
    ]


def test_notes(isolated_config):
    draft = make_draft("one\n")
    assert _report(draft)["notes"] == [_authorship_render.NO_RUNS]

    start(draft, SESSION)
    write(draft, "one two\n")
    assert _report(draft)["notes"] == [_authorship_render.NO_RUNS, _authorship_render.RUN_OPEN]

    finish(draft, SKILL)
    write(draft, "one two three\n")
    assert _report(draft)["notes"] == []


def test_an_old_draft_reports_from_its_snapshots(isolated_config):
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, "one two three\n")
    old_checkpoint(draft, "end", "survey-writer")
    write(draft, "one two\n")

    _, agents = _report(draft)["rows"]

    assert (agents["written"], agents["kept"], agents["share"]) == (3, 2, 100)
    assert not _store.folder(draft).exists()


def test_no_word_diff_on_recorded_text(isolated_config, monkeypatch):
    draft = _second_example()

    def never(*_args, **_named):
        raise AssertionError

    monkeypatch.setattr(_diff, "SequenceMatcher", never)

    assert _report(draft)["units"] == 25


def test_tint_names_the_skill_and_marks_whole_units(isolated_config):
    draft = make_draft("mine\n")
    marked = "<!-- equation: e -->\n<!-- math -->\n```\nx = 1\n```\n"
    _run(draft, f"mine\n\nthe *twin* here\nand $a + b$\n\n{marked}\n{CODE}\n{FIGURE}")

    tint = _report(draft)["tint"]

    assert [(found["line"], found["kind"], found["text"]) for found in tint] == [
        (3, "word", "the *twin* here"),
        (4, "word", "and $a + b$"),
        (8, "equation", ""),
        (12, "code", ""),
        (16, "figure", ""),
    ]
    assert (tint[0]["start"], tint[0]["end"]) == (0, 15)
    assert {found["skill"] for found in tint} == {"survey-writer"}


def test_tint_breaks_at_the_persons_words_and_names_a_turn(isolated_config):
    draft = make_draft("mine\n")
    _run(draft, "agent mine words\n", Run("codex", "s1"))

    tint = _report(draft)["tint"]

    assert [found["text"] for found in tint] == ["agent", "words"]
    assert tint[0]["skill"] == "webapp turn (codex)"


def test_an_empty_draft_has_no_shares(isolated_config):
    draft = make_draft()
    write(draft, "")

    assert [row["share"] for row in _report(draft)["rows"]] == [0, 0]


def test_report_files_markdown_and_json(isolated_config):
    draft = _second_example()

    report = _report(draft, write=True, formats=["md"])

    text = review.report_path(draft, "authorship").read_text(encoding="utf-8")
    assert text.startswith("# Authorship: ")
    assert "agents       6          0     1        1        8     8    32%" in text
    assert _authorship_render.COUNTED in text
    assert set(report["written"]) == {"md", "json"}
    held = json.loads(review.report_path(draft, "authorship", "json").read_text(encoding="utf-8"))
    assert held["rows"] == report["rows"]


def test_a_live_draft_that_is_not_utf8_is_refused(isolated_config):
    draft = make_draft("one\n")
    draft.write_bytes(b"\xff\xfe")

    with pytest.raises(UsageRefused, match="not readable UTF-8"):
        _report(draft)


def test_a_newer_journal_is_refused(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    _store.journal_path(draft).write_text('{"v": 2, "kind": "edit"}\n', encoding="utf-8")

    with pytest.raises(_store.JournalRefused):
        _report(draft)


def test_authorship_not_in_agenda_sources():
    assert "authorship" not in AID_NAMES


def test_retention_is_gone():
    assert "retention" not in review.AIDS
