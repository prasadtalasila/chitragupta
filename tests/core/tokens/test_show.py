import json

import pytest

from chitragupta.core import config
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.tokens import _show

A = "x/a.md"
B = "x/b.md"


def _line(second, total, kind="checkpoint", draft=None, skill=None, session="s1", **extra):
    usage = {"fresh": total - 20, "cache_read": 4, "cache_write": 6, "output": 10}
    return {
        "v": 1,
        "ts": f"2026-12-11T10:00:{second:02d}Z",
        "kind": kind,
        "harness": extra.pop("harness", "claude-code"),
        "session": session,
        "model": "m1",
        "draft": draft,
        "skill": skill,
        "usage": {**usage, "reasoning": None, "cost_usd": extra.pop("cost", None)},
        **extra,
    }


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "content" / "drafts")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    target = tmp_path / "content" / "tokens.jsonl"
    target.parent.mkdir(parents=True)

    def write(*lines, raw=()):
        text = "".join(json.dumps(line) + "\n" for line in lines) + "".join(raw)
        target.write_text(text, encoding="utf-8")

    return write


def _rows(payload):
    return {row["key"]: row for row in payload["rows"]}


def test_two_drafts_in_one_session(log):
    log(
        _line(1, 100, "mark", A, "s-a"),
        _line(2, 250),
        _line(3, 400, "mark", B, "s-b"),
        _line(4, 450),
    )
    payload = _show.build_tokens_show(None, "draft")
    rows = _rows(payload)
    assert (rows[A]["total"], rows[B]["total"]) == (100, 350)
    assert rows[A]["input"] == 90
    assert rows[A]["output"] == 10
    assert payload["unattributed"] is None
    assert [row["key"] for row in payload["rows"]] == [B, A]
    assert rows[B]["lower_bound"] is False


def test_session_without_marks_is_unattributed(log):
    log(_line(1, 100), _line(2, 300))
    payload = _show.build_tokens_show(None, "draft")
    assert payload["rows"] == []
    assert payload["unattributed"]["total"] == 300
    assert payload["unattributed"]["key"] == "unattributed"


def test_last_line_a_mark_is_lower_bound(log):
    log(_line(1, 100, "mark", A, "s"))
    row = _rows(_show.build_tokens_show(None, "draft"))[A]
    assert row["lower_bound"] is True


def test_falling_total_counts_zero_and_flags_irregular(log):
    log(_line(1, 100, "mark", A, "s"), _line(2, 50), _line(3, 80))
    payload = _show.build_tokens_show(None, "draft")
    row = _rows(payload)[A]
    assert row["total"] == 100
    assert row["irregular"] is True
    assert payload["unattributed"]["total"] == 30


def test_by_harness_and_by_skill_group(log):
    log(
        _line(1, 100, "mark", A, "s-a"),
        _line(2, 70, "mark", B, "s-b", session="s2", harness="codex"),
    )
    by_harness = _rows(_show.build_tokens_show(None, "harness"))
    assert (by_harness["claude-code"]["total"], by_harness["codex"]["total"]) == (100, 70)
    by_skill = _rows(_show.build_tokens_show(None, "skill"))
    assert by_skill["s-a"]["skills"] == ["s-a"]
    assert by_skill["s-b"]["total"] == 70


def test_by_session_carries_the_detail(log):
    log(_line(1, 100, "mark", A, "s-a", cost=0.5), _line(2, 130, cost=0.75))
    row = _rows(_show.build_tokens_show(None, "session"))["s1"]
    assert (row["harness"], row["model"]) == ("claude-code", "m1")
    assert row["ended"] == "2026-12-11T10:00:02Z"
    assert row["skills"] == ["s-a"]
    assert row["cost_usd"] == 0.75
    assert row["total"] == 130


def test_draft_filter_counts_only_that_draft_in_every_grouping(log):
    log(_line(1, 100, "mark", A, "s-a"), _line(2, 400, "mark", B, "s-b"))
    by_session = _show.build_tokens_show("x/b.md", "session")
    assert [(r["key"], r["total"]) for r in by_session["rows"]] == [("s1", 300)]
    assert _show.build_tokens_show(B, "draft")["unattributed"] is None


def test_a_path_under_the_drafts_folder_is_normalised(log, tmp_path):
    log(_line(1, 100, "mark", A, "s-a"))
    given = str(tmp_path / "content" / "drafts" / "x" / "a.md")
    assert _rows(_show.build_tokens_show(given, "draft"))[A]["total"] == 100


def test_unparseable_line_is_counted_not_fatal(log):
    log(_line(1, 100, "mark", A, "s"), raw=["{not json\n", "\n", '{"v":1}\n'])
    payload = _show.build_tokens_show(None, "draft")
    assert payload["skipped_lines"] == 2
    assert _rows(payload)[A]["total"] == 100


def test_no_log_is_an_empty_answer(log):
    payload = _show.build_tokens_show(None, "draft")
    assert (payload["rows"], payload["unattributed"], payload["skipped_lines"]) == ([], None, 0)
    assert _show.render_show(payload) == "No token usage recorded.\n"
    assert payload["lines"] == 0
    assert payload["summary"]["total"] == 0
    assert payload["summary"]["key"] == "all"


def test_an_unknown_grouping_is_refused(log):
    with pytest.raises(UsageRefused):
        _show.build_tokens_show(None, "colour")


def test_text_is_a_table_with_a_lower_bound_mark_and_the_unattributed_line(log):
    log(_line(1, 1500, "mark", A, "s"), _line(1, 40, session="s2"))
    text = _show.render_show(_show.build_tokens_show(None, "draft"))
    assert text.splitlines() == [
        "key | sessions | harnesses | input | output | total",
        f"{A} | 1 | 1 | 1,490 | 10 | ≥ 1,500 *",
        "unattributed | 1 | 1 | 30 | 10 | 40",
        "all | 2 | 1 | 1,520 | 20 | ≥ 1,540 *",
        "2 lines in content/tokens.jsonl",
        f"* {_show.INCLUDES_EARLIER}",
    ]


def test_session_text_carries_what_the_session_screen_shows(log):
    log(
        _line(1, 100, "mark", A, "s-a"),
        _line(2, 130),
        _line(3, 70, "mark", B, "s-b", session="s2", harness="codex"),
    )
    text = _show.render_show(_show.build_tokens_show(None, "session"))
    assert text.splitlines()[:4] == [
        "key | sessions | harnesses | input | output | total"
        " | ended | harness | model | effort | skills",
        "s2 | 1 | 1 | 60 | 10 | ≥ 70 * † | 2026-12-11 10:00 | codex | m1 | not recorded | s-b",
        "s1 | 1 | 1 | 120 | 10 | 130 * | 2026-12-11 10:00 | claude-code | m1 | not recorded | s-a",
        "all | 2 | 2 | 180 | 20 | ≥ 200 * † |  |  |  |  | s-a, s-b",
    ]


def test_sessions_are_listed_newest_first(log):
    log(
        _line(1, 900, "mark", A, "s", session="old"),
        _line(5, 10, "mark", A, "s", session="new"),
        _line(5, 20, "mark", A, "s", session="b-tie"),
        _line(3, 500, "mark", A, "s", session="mid"),
    )
    rows = _show.build_tokens_show(None, "session")["rows"]
    assert [row["key"] for row in rows] == ["b-tie", "new", "mid", "old"]


def test_a_drafts_relative_draft_matches_from_any_directory(log, tmp_path, monkeypatch):
    log(_line(1, 100, "mark", A, "s-a"))
    elsewhere = tmp_path / "content"
    monkeypatch.chdir(elsewhere)
    assert _rows(_show.build_tokens_show(A, "draft"))[A]["total"] == 100
    given = str(tmp_path / "content" / "drafts" / A)
    assert _rows(_show.build_tokens_show(given, "draft"))[A]["total"] == 100


def test_lower_bound_marks_only_the_draft_that_gets_the_missing_tail(log):
    log(_line(1, 100, "mark", A, "s"), _line(2, 400, "mark", B, "s"))
    rows = _rows(_show.build_tokens_show(None, "draft"))
    assert (rows[A]["lower_bound"], rows[B]["lower_bound"]) == (False, True)


def test_irregular_marks_only_the_draft_where_the_fall_happened(log):
    log(_line(1, 100, "mark", A, "s"), _line(2, 50, "mark", B, "s"), _line(3, 90))
    rows = _rows(_show.build_tokens_show(None, "draft"))
    assert (rows[A]["irregular"], rows[B]["irregular"]) == (False, True)


def test_interleaved_sessions_are_attributed_independently(log):
    log(
        _line(1, 100, "mark", A, "s", session="s1"),
        _line(2, 10, "mark", "x/x.md", "s", session="s2"),
        _line(3, 450, "mark", B, "s", session="s1"),
        _line(4, 460, session="s1"),
        _line(5, 35, "mark", "x/y.md", "s", session="s2"),
        _line(6, 40, session="s2"),
    )
    payload = _show.build_tokens_show(None, "draft")
    totals = {key: row["total"] for key, row in _rows(payload).items()}
    assert totals == {A: 100, B: 360, "x/x.md": 10, "x/y.md": 30}
    assert payload["unattributed"] is None


def test_summary_sums_rows_and_unattributed(log):
    log(
        _line(1, 100, "mark", A, "s-a", cost=0.5),
        _line(2, 400, "mark", B, "s-b", cost=1.0),
        _line(3, 40, session="s2"),
    )
    payload = _show.build_tokens_show(None, "draft")
    summary = payload["summary"]
    assert summary["key"] == "all"
    assert (summary["input"], summary["output"], summary["total"]) == (420, 20, 440)
    assert summary["lower_bound"] is True
    assert summary["skills"] == ["s-a", "s-b"]
    assert summary["cost_usd"] == 1.0
    assert (summary["harness"], summary["model"], summary["ended"]) == (None, None, None)
    assert summary["total"] == sum(r["total"] for r in payload["rows"]) + 40


def test_summary_counts_distinct_sessions_and_harnesses(log):
    log(
        _line(1, 100, "mark", A, "s"),
        _line(2, 400, "mark", B, "s"),
        _line(3, 70, "mark", A, "s", session="s2", harness="codex"),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert (payload["summary"]["sessions"], payload["summary"]["harnesses"]) == (2, 2)
    rows = _rows(payload)
    assert (rows[A]["sessions"], rows[A]["harnesses"]) == (2, 2)
    assert (rows[B]["sessions"], rows[B]["harnesses"]) == (1, 1)


def test_by_skill_summary_counts_a_session_spanning_rows_once(log):
    log(
        _line(1, 100, "mark", A, "s-a"),
        _line(2, 300, "mark", B, "s-b"),
        _line(3, 80, "mark", A, "s-a", session="s2"),
    )
    payload = _show.build_tokens_show(None, "skill")
    rows = _rows(payload)
    assert (rows["s-a"]["sessions"], rows["s-b"]["sessions"]) == (2, 1)
    assert payload["summary"]["sessions"] == 2
    assert payload["summary"]["total"] == 380


def test_summary_irregular_if_any_part_is(log):
    log(_line(1, 100, "mark", A, "s"), _line(2, 50, "mark", B, "s"))
    assert _show.build_tokens_show(None, "draft")["summary"]["irregular"] is True


def test_lines_counts_non_blank_lines(log):
    log(_line(1, 100, "mark", A, "s"), raw=["{not json\n", "\n", "  \n"])
    payload = _show.build_tokens_show(None, "draft")
    assert (payload["lines"], payload["skipped_lines"]) == (2, 1)


def test_the_all_row_of_a_filtered_show_covers_only_that_draft(log):
    log(_line(1, 100, "mark", A, "s-a"), _line(2, 400, "mark", B, "s-b"))
    assert _show.build_tokens_show(B, "skill")["summary"]["total"] == 300


def test_names_the_log_and_the_drafts_folder_from_the_project_root(log):
    log(_line(1, 100, "mark", A, "s"))
    payload = _show.build_tokens_show(None, "draft")
    assert (payload["log"], payload["drafts_dir"]) == ("content/tokens.jsonl", "content/drafts")
    assert "\n1 line in content/tokens.jsonl\n" in _show.render_show(payload)


def test_a_number_that_is_not_an_integer_skips_the_line(log):
    bad = _line(2, 100, "mark", B, "s", session="s2")
    bad["usage"]["output"] = True
    log(_line(1, 100, "mark", A, "s"), bad)
    payload = _show.build_tokens_show(None, "draft")
    assert payload["skipped_lines"] == 1
    assert _show.render_show(payload).endswith("1 unreadable log lines skipped.\n")


@pytest.mark.parametrize("field", ["model", "draft", "skill"])
@pytest.mark.parametrize("value", [["a"], 5, {"x": 1}])
@pytest.mark.parametrize("by", _show.GROUPINGS)
def test_a_line_whose_text_field_is_not_text_is_skipped(log, field, value, by):
    bad = _line(2, 300, "mark", B, "s-b", session="s2")
    bad[field] = value
    log(_line(1, 100, "mark", A, "s-a"), bad, _line(3, 200, "mark", "x/c.md", "s-c", session="s3"))
    payload = _show.build_tokens_show(None, by)
    assert payload["skipped_lines"] == 1
    assert payload["summary"]["total"] == 300


def test_a_log_outside_the_project_root_is_named_in_full(log, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "elsewhere")
    payload = _show.build_tokens_show(None, "draft")
    assert payload["log"] == str(tmp_path / "content" / "tokens.jsonl")


def test_by_session_carries_the_last_effort(log):
    log(_line(1, 100, "mark", A, "s-a", effort="low"), _line(2, 130, effort="high"))
    payload = _show.build_tokens_show(None, "session")
    assert _rows(payload)["s1"]["effort"] == "high"
    assert " | m1 | high | s-a" in _show.render_show(payload)
    assert _rows(_show.build_tokens_show(None, "draft"))[A]["effort"] is None


@pytest.mark.parametrize("extra", [{}, {"effort": None}, {"effort": 3}])
def test_a_line_without_a_usable_effort_still_counts(log, extra):
    log(_line(1, 100, "mark", A, "s-a", **extra))
    payload = _show.build_tokens_show(None, "session")
    assert (payload["skipped_lines"], _rows(payload)["s1"]["effort"]) == (0, None)


def _own(total):
    return {"fresh": total - 10, "cache_read": 4, "cache_write": 6, "output": 0}


def _in_agent(
    second, session_total, own_total, kind="mark", draft=None, skill=None, agent="g1", **extra
):
    own = _own(own_total)
    return _line(second, session_total, kind, draft, skill, agent=agent, own=own, **extra)


def _totals(payload):
    found = {key: row["total"] for key, row in _rows(payload).items()}
    if payload["unattributed"]:
        found["unattributed"] = payload["unattributed"]["total"]
    return found


def test_a_turn_after_draftless_turns_is_charged_alone(log):
    log(_line(1, 500), _line(2, 500, "start"), _line(3, 520, "mark", B))
    assert _totals(_show.build_tokens_show(None, "draft")) == {B: 20, "unattributed": 500}


def test_work_after_the_turn_of_the_last_mark_is_not_tied_to_a_draft(log):
    log(_line(1, 100, "mark", A, "s"), _line(2, 150), _line(3, 400))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 150, "unattributed": 250}
    assert payload["summary"]["total"] == 400
    assert _rows(payload)[A]["lower_bound"] is False


def test_a_start_line_leaves_earlier_session_work_unattributed(log):
    log(_line(1, 100), _line(2, 300, "start", A), _line(3, 450, "mark", A, "s"), _line(4, 460))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 160, "unattributed": 300}
    assert _rows(payload)[A]["includes_earlier"] is False


def test_a_first_mark_with_no_start_includes_earlier_work(log):
    log(_line(1, 100), _line(2, 300, "mark", A, "s"), _line(3, 500, "mark", B, "s"))
    payload = _show.build_tokens_show(None, "draft")
    rows = _rows(payload)
    assert (rows[A]["includes_earlier"], rows[B]["includes_earlier"]) == (True, False)
    assert payload["summary"]["includes_earlier"] is True
    assert _totals(payload) == {A: 300, B: 200}


def test_a_session_with_only_a_start_line_is_unattributed(log):
    log(_line(1, 100, "start", A))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {"unattributed": 100}


def test_a_subagent_mark_takes_only_what_its_own_transcript_added(log):
    log(
        _line(1, 1000),
        _in_agent(2, 1100, 50, "start", A),
        _in_agent(3, 1500, 250, "mark", A, "s"),
        _line(4, 1600),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 200, "unattributed": 1400}
    row = _rows(payload)[A]
    assert (row["input"], row["output"], row["lower_bound"]) == (200, 0, True)
    assert row["includes_earlier"] is False


def test_a_subagent_mark_with_no_start_counts_from_its_first_reply(log):
    log(_line(1, 1000), _in_agent(2, 1500, 300, "mark", A, "s"))
    assert _totals(_show.build_tokens_show(None, "draft")) == {A: 300, "unattributed": 1200}


def test_two_marks_in_one_subagent_split_its_total(log):
    log(_in_agent(1, 500, 100, "mark", A, "s"), _in_agent(2, 900, 300, "mark", B, "s"))
    assert _totals(_show.build_tokens_show(None, "draft")) == {
        A: 100,
        B: 200,
        "unattributed": 600,
    }


def test_two_subagents_in_one_session_are_charged_apart(log):
    log(
        _in_agent(1, 400, 120, "mark", A, "s", agent="g1"),
        _in_agent(2, 900, 210, "mark", B, "s", agent="g2"),
    )
    assert _totals(_show.build_tokens_show(None, "draft")) == {
        A: 120,
        B: 210,
        "unattributed": 570,
    }


def test_a_main_agent_mark_does_not_take_a_draft_a_subagent_marked_inside_it(log):
    log(
        _line(1, 100, "start", A),
        _in_agent(2, 600, 300, "mark", B, "s-b"),
        _line(3, 1000, "mark", A, "s-a"),
        _line(4, 1010),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 610, B: 300, "unattributed": 100}
    assert payload["summary"]["total"] == 1010


def test_a_subagent_run_spanning_a_main_mark_comes_out_of_both_intervals(log):
    log(
        _in_agent(1, 100, 20, "start", B),
        _line(2, 500, "mark", A, "s-a"),
        _in_agent(3, 700, 420, "mark", B, "s-b"),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 300, B: 400}
    assert payload["summary"]["total"] == 700


def test_a_subagent_figure_larger_than_the_session_never_goes_below_zero(log):
    log(_line(1, 100, "mark", A, "s-a"), _in_agent(2, 150, 400, "mark", B, "s-b"))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 10, B: 400}


def test_the_all_row_never_counts_a_subagent_mark_twice(log):
    log(
        _line(1, 50),
        _in_agent(2, 300, 90, "start", A, agent="g1"),
        _in_agent(3, 700, 290, "mark", A, "s", agent="g1"),
        _in_agent(4, 900, 150, "mark", B, "s", agent="g2"),
        _line(5, 1000, "mark", "x/c.md", "s"),
        _line(6, 1100),
    )
    payload = _show.build_tokens_show(None, "draft")
    totals = _totals(payload)
    assert payload["summary"]["total"] == 1100 == sum(totals.values())
    assert (totals[A], totals[B]) == (200, 150)


def test_a_subagent_cost_is_charged_and_taken_from_the_session(log):
    own = {**_own(300), "cost_usd": 0.25}
    log(
        _line(1, 1000, cost=1.0),
        _line(2, 1500, "mark", A, "s", cost=2.0, agent="g1", own=own),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert _rows(payload)[A]["cost_usd"] == 0.25
    assert payload["unattributed"]["cost_usd"] == 1.75


def test_a_new_log_read_without_its_new_meaning_still_answers(log):
    lines = [
        _line(1, 100),
        _in_agent(2, 300, 40, "start", A),
        _in_agent(3, 700, 240, "mark", A, "s"),
        _line(4, 900, "start", B),
        _line(5, 1300, "mark", B, "s"),
        _line(6, 1350),
    ]
    old = []
    for line in lines:
        bare = {k: v for k, v in line.items() if k not in ("agent", "own")}
        old.append({**bare, "kind": "checkpoint" if bare["kind"] == "start" else bare["kind"]})
    log(*old)
    payload = _show.build_tokens_show(None, "draft")
    assert payload["skipped_lines"] == 0
    assert _totals(payload) == {A: 700, B: 650}


@pytest.mark.parametrize(
    "extra",
    [{"agent": 5}, {"agent": "g1", "own": "x"}, {"agent": "g1", "own": {"fresh": 1}}],
)
def test_a_line_with_a_bad_agent_or_own_is_skipped(log, extra):
    log(_line(1, 100, "mark", A, "s"), _line(2, 300, "mark", B, "s", **extra))
    payload = _show.build_tokens_show(None, "draft")
    assert payload["skipped_lines"] == 1


def test_a_line_naming_no_agent_is_session_wide(log):
    log(_line(1, 100, "mark", A, "s", agent=None, own=None))
    assert _totals(_show.build_tokens_show(None, "draft")) == {A: 100}


def test_text_marks_a_figure_that_includes_earlier_work_and_says_why(log):
    log(_line(1, 1500, "mark", A, "s"), _line(2, 300, "start", B, session="s2"))
    text = _show.render_show(_show.build_tokens_show(None, "draft"))
    assert text.splitlines() == [
        "key | sessions | harnesses | input | output | total",
        f"{A} | 1 | 1 | 1,490 | 10 | ≥ 1,500 *",
        "unattributed | 1 | 1 | 290 | 10 | 300",
        "all | 2 | 1 | 1,780 | 20 | ≥ 1,800 *",
        "2 lines in content/tokens.jsonl",
        f"* {_show.INCLUDES_EARLIER}",
    ]


def test_a_start_right_after_a_mark_adds_no_empty_row(log):
    log(_line(1, 100, "mark", A, "s"), _line(2, 100, "start", B))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 100}


def test_a_subagent_share_never_comes_out_of_a_chunk_closed_before_its_run_began(log):
    log(
        _line(1, 100, "mark", A, "s-a"),
        _in_agent(2, 150, 0, "start", B),
        _in_agent(3, 200, 120, "mark", B, "s-b"),
    )
    assert _totals(_show.build_tokens_show(None, "draft")) == {A: 100, B: 120}


@pytest.mark.parametrize("extra", [{}, {"subagents": False}, {"subagents": "yes"}])
def test_a_codex_mark_that_did_not_count_subagent_threads_says_they_may_be_missing(log, extra):
    log(
        _line(1, 100, "mark", A, "s", harness="codex", **extra),
        _line(2, 50, "mark", B, "s", session="s2"),
        _line(3, 40, session="s3", harness="codex"),
    )
    payload = _show.build_tokens_show(None, "draft")
    rows = _rows(payload)
    assert (rows[A]["subagents_unknown"], rows[B]["subagents_unknown"]) == (True, False)
    assert payload["unattributed"]["subagents_unknown"] is False
    assert payload["summary"]["subagents_unknown"] is True
    text = _show.render_show(payload)
    assert f"{A} | 1 | 1 | 90 | 10 | ≥ 100 * †" in text.splitlines()
    assert text.splitlines()[-1] == f"† {_show.SUBAGENTS_UNKNOWN}"


def test_a_mark_that_counted_subagents_has_no_dagger_and_no_note(log):
    log(
        _line(1, 100, "mark", A, "s"),
        _line(2, 100, "mark", B, "s", session="s2", harness="codex", subagents=True),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert payload["summary"]["subagents_unknown"] is False
    assert "†" not in _show.render_show(payload)


@pytest.mark.parametrize("counted", [True, False])
def test_a_codex_subagents_mark_is_charged_its_own_total(log, counted):
    codex = {"harness": "codex", "subagents": counted}
    log(_line(1, 1000, **codex), _in_agent(2, 1500, 300, "mark", A, "s", **codex))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 300, "unattributed": 1200}
    assert _rows(payload)[A]["subagents_unknown"] is not counted


@pytest.mark.parametrize("counted", [True, False])
def test_a_checkpoint_that_missed_subagents_puts_the_dagger_on_the_last_marks_draft(log, counted):
    log(
        _line(1, 100, "mark", A, "s", harness="codex", subagents=True),
        _line(2, 150, harness="codex", subagents=counted),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 150}
    assert _rows(payload)[A]["subagents_unknown"] is not counted
    assert ("†" in _show.render_show(payload)) is not counted


@pytest.mark.parametrize("counted", [True, False])
def test_a_last_mark_no_checkpoint_follows_is_flagged_by_the_sessions_last_line(log, counted):
    log(
        _line(1, 100, "mark", A, "s", harness="codex", subagents=True),
        _in_agent(2, 150, 20, "start", B, harness="codex", subagents=counted),
    )
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 150}
    assert _rows(payload)[A]["subagents_unknown"] is not counted


@pytest.mark.parametrize("counted", [True, False])
def test_a_codex_mark_that_is_the_last_line_keeps_its_own_flag(log, counted):
    log(_line(1, 100, "mark", A, "s", harness="codex", subagents=counted))
    row = _rows(_show.build_tokens_show(None, "draft"))[A]
    assert row["subagents_unknown"] is not counted


@pytest.mark.parametrize("after, bound", [(130, True), (90, False)])
def test_a_start_with_no_checkpoint_before_it_leaves_a_lower_bound_only_if_work_was_missed(
    log, after, bound
):
    log(_line(1, 90, "mark", A, "s"), _line(2, after, "start", B))
    payload = _show.build_tokens_show(None, "draft")
    assert _rows(payload)[A]["total"] == 90
    assert _rows(payload)[A]["lower_bound"] is bound


def test_a_start_after_the_checkpoint_that_closed_the_last_mark_leaves_no_lower_bound(log):
    log(_line(1, 90, "mark", A, "s"), _line(2, 100), _line(3, 130, "start", B))
    payload = _show.build_tokens_show(None, "draft")
    assert _totals(payload) == {A: 100, "unattributed": 30}
    assert _rows(payload)[A]["lower_bound"] is False
