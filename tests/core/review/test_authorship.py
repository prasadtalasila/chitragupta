import json

import pytest

from chitragupta.core import config, review
from chitragupta.core.draft.authorship import (
    Claim,
    Run,
    _diff,
    _files,
    declare,
    finish,
    person_step,
    start,
)
from chitragupta.core.draft.dossier import _retrieval
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _authorship_render, authorship
from chitragupta.core.review.agenda._sources import AID_NAMES
from chitragupta.core.draft import tokens_mark
from chitragupta.core.tokens import _session
from tests.core.draft.authorship.helpers import make_draft, old_checkpoint, write, writing_as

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
            "declared": 0,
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
            "declared": 0,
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
    assert not _files.folder(draft).exists()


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

    everyone = _report(draft)["tint"]
    tint = [found for found in everyone if found["author"] == "agents"]

    assert (everyone[0]["author"], everyone[0]["skill"], everyone[0]["text"]) == (
        "person",
        "",
        "mine",
    )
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

    assert [(found["author"], found["text"]) for found in tint] == [
        ("agents", "agent"),
        ("person", "mine"),
        ("agents", "words"),
    ]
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
    _files.journal_path(draft).write_text('{"v": 2, "kind": "edit"}\n', encoding="utf-8")

    with pytest.raises(_files.JournalRefused):
        _report(draft)


def test_authorship_not_in_agenda_sources():
    assert "authorship" not in AID_NAMES


def test_retention_is_gone():
    assert "retention" not in review.AIDS


def _by_several():
    draft = make_draft()
    with writing_as("ana"):
        start(draft, SESSION)
        write(draft, "one two three four\n")
        finish(draft, SKILL)
        write(draft, "one two three four mine\n")
        person_step(draft)
    with writing_as("ben"):
        start(draft, SESSION)
        write(draft, "one two three four mine again\n")
        finish(draft, SKILL)
        write(draft, f"one two three four mine again\n\n{EQUATION}")
        person_step(draft)
    return draft


@pytest.mark.parametrize(("name", "other"), [("ana", "ben"), ("ben", "ana")])
def test_one_row_for_each_person_and_one_for_agents(isolated_config, name, other):
    draft = _by_several()
    with writing_as(name):
        rows = {row["author"]: row for row in _report(draft)["rows"]}

    assert list(rows) == [name, other, "agents"]
    assert (rows["ana"]["words"], rows["ben"]["equations"]) == (1, 1)
    assert [row["kept"] for row in rows.values()] == [1, 1, 5]


def test_words_from_before_the_name_have_their_own_row(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    with writing_as("ana"):
        write(draft, "one two\n")
        person_step(draft)
        assert [row["author"] for row in _report(draft)["rows"]] == ["ana", "person", "agents"]
    assert [row["author"] for row in _report(draft)["rows"]] == ["person", "ana", "agents"]


def test_only_the_configured_person_has_a_row_at_zero(isolated_config):
    draft = make_draft()
    _run(draft, "one\n")
    with writing_as("ana"):
        rows = _report(draft)["rows"]

    assert [(row["author"], row["written"]) for row in rows] == [("ana", 0), ("agents", 1)]


def test_someone_whose_words_are_all_gone_still_has_a_row(isolated_config):
    draft = _by_several()
    write(draft, "new\n")
    person_step(draft)

    rows = {row["author"]: (row["written"], row["kept"]) for row in _report(draft)["rows"]}
    assert (rows["ana"], rows["ben"]) == ((1, 0), (1, 0))


def test_with_no_name_the_markdown_is_unchanged(isolated_config):
    report = _report(_second_example())

    assert _authorship_render.render_markdown(report, "the command").split("```text\n")[1] == (
        "author   words  equations  code  figures  written  kept  share\n"
        "person      16          1     0        0       17    17    68%\n"
        "agents       6          0     1        1        8     8    32%\n"
        "```\n"
        "\n"
        "Units written and kept, not contribution: a word, a displayed equation, a code block "
        "and a figure each count as one, and an equation, code block or figure stays with "
        "whoever created it. A change is an agent's only when its run's start and end were "
        "both recorded; everything else counts as the person's, including agent edits made "
        "outside a skill. Text typed in another editor while a run is open counts as that "
        "run's. Text with no record counts as the person's until its author is declared.\n"
    )


def test_with_a_name_the_text_says_which_person(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    with writing_as("ana"):
        report = _report(draft)

    here = "counts as written by the person at this machine"
    assert f"everything else {here}, including" in report["counted"]
    assert f"since it started {here} until it ends." in report["notes"][-1]


def test_every_author_has_ranges(isolated_config):
    tint = _report(_by_several())["tint"]

    assert [(found["author"], found["skill"], found["kind"], found["text"]) for found in tint] == [
        ("agents", "survey-writer", "word", "one two three four"),
        ("ana", "", "word", "mine"),
        ("agents", "survey-writer", "word", "again"),
        ("ben", "", "equation", ""),
    ]


def test_a_long_name_keeps_the_table_aligned():
    counts = {"words": 1, "equations": 0, "code": 0, "figures": 0}
    counts |= {"written": 1, "kept": 1, "share": 50}
    names = ["a" * 32, "agents"]
    rows = [_authorship_render.AuthorRow(author=name, **counts) for name in names]

    heading, *lines = _authorship_render.table(rows)
    assert {len(line) for line in lines} == {len(heading)}
    assert heading.index("words") + len("words") == lines[0].index("1") + 1


def _declared_by_ben():
    draft = make_draft("one two\n")
    person_step(draft)
    with writing_as("ben"):
        write(draft, "one two three four\n")
        person_step(draft)
    write(draft, "one two three four five six\n")
    declare(draft, Claim("ben", unrecorded=True))
    return draft


def _declared_agents():
    draft = _declared_by_ben()
    take(draft, trigger=MANUAL, label="mine", with_dossier=True)
    write(draft, "one two three four five six seven eight nine\n")
    declare(draft, Claim("agents", unrecorded=True))
    return draft


def test_declared_and_recorded_words_make_one_row(isolated_config):
    rows = {row["author"]: row for row in _report(_declared_by_ben())["rows"]}

    assert rows["ben"]["words"] == 4
    assert rows["ben"]["declared"] == 2
    assert rows["agents"]["declared"] == 0
    assert "declared:ben" not in rows


def test_declared_agents_share_the_agents_row(isolated_config):
    report = _report(_declared_agents())
    rows = {row["author"]: row for row in report["rows"]}

    assert (rows["agents"]["words"], rows["agents"]["declared"]) == (3, 3)
    assert (rows["ben"]["words"], rows["ben"]["declared"]) == (4, 2)
    assert "No agent run is on record" in report["notes"][0]


def test_the_line_names_who_declared_what():
    def row(author, declared):
        counts = {"words": 1, "equations": 0, "code": 0, "figures": 0}
        counts |= {"written": 1, "kept": 1, "share": 50, "declared": declared}
        return _authorship_render.AuthorRow(author=author, **counts)

    line = _authorship_render.declared_line
    assert line([row("ben", 40), row("agents", 1200)]) == (
        "Declared, not recorded: 40 of ben's units, 1200 of agents'."
    )
    assert line([row("ben", 40), row("agents", 0)]) == "Declared, not recorded: 40 of ben's units."
    assert line([row("ross", 3)]) == "Declared, not recorded: 3 of ross's units."
    assert line([row("ben", 0), row("agents", 0)]) is None


def test_the_line_stands_under_the_table(isolated_config):
    report = _report(_declared_by_ben())
    line = "Declared, not recorded: 2 of ben's units."

    markdown = _authorship_render.render_markdown(report, "the command")
    assert f"```\n\n{line}\n\nUnits written" in markdown
    assert line not in _report(_second_example())["counted"]


def test_the_line_names_declared_people_then_declared_agents(isolated_config):
    markdown = _authorship_render.render_markdown(_report(_declared_agents()), "the command")

    assert "\nDeclared, not recorded: 2 of ben's units, 3 of agents'.\n" in markdown


def test_no_line_when_nothing_is_declared(isolated_config):
    markdown = _authorship_render.render_markdown(_report(_second_example()), "c")

    assert "Declared" not in markdown


def test_a_declared_range_says_so(isolated_config):
    tint = _report(_declared_agents())["tint"]

    assert [(found["author"], found["skill"], found["declared"]) for found in tint] == [
        ("person", "", False),
        ("ben", "", False),
        ("ben", "", True),
        ("agents", "", True),
    ]


def test_counted_names_no_corpus_reviser():
    assert "corpus-reviser" not in _authorship_render.COUNTED
    assert _authorship_render.COUNTED.endswith(
        "Text with no record counts as the person's until its author is declared."
    )


def test_a_name_replaces_the_person_in_the_new_sentence(isolated_config):
    with writing_as("ana"):
        counted = _report(make_draft("one\n"))["counted"]

    assert counted.endswith(
        "Text with no record counts as written by the person at this machine "
        "until its author is declared."
    )


def test_a_corpus_reviser_run_is_the_agents(isolated_config, monkeypatch):
    where = ("codex", "s1")
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    monkeypatch.setattr(_retrieval, "run_session", lambda environ=None: where)
    monkeypatch.setattr(_session, "current", lambda environ, root: _session.Lost(*where))
    draft = make_draft("one two\n")
    person_step(draft)

    _retrieval.mark_revision(draft, "whole corpus")
    write(draft, "one two three four five\n")
    tokens_mark.build_tokens_mark(str(draft), "corpus-reviser")

    rows = {row["author"]: row for row in _report(draft)["rows"]}
    assert (rows["person"]["words"], rows["agents"]["words"]) == (2, 3)
