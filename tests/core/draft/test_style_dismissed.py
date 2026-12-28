import pytest

from chitragupta.core.draft import dossier, style_check, style_dismissed, style_language
from chitragupta.core.draft.dossier import _status
from chitragupta.core.draft.style_occurrences import group
from chitragupta.core.policy import scope
from chitragupta.core.refusals import UsageRefused
from tests.core.draft.test_style_occurrences import vale
from tests.fixed_day import DAY, fix_day

TEXT = "Intro line.\n\nIt is simply good. Another simply here.\n"


@pytest.fixture
def draft(survey_draft):
    survey_draft.write_text(TEXT, encoding="utf-8")
    scope = dossier.dossier_dir(survey_draft)
    scope.mkdir(parents=True, exist_ok=True)
    (scope / dossier.SCOPE_MD).write_text("# Scope\n\n- genre: survey\n", encoding="utf-8")
    return survey_draft


@pytest.fixture
def fake_check(monkeypatch):
    state = {"text": TEXT}

    def run_vale(path, language):
        state["text"] = path.read_text(encoding="utf-8")
        lines = state["text"].split("\n")
        found = []
        for number, line in enumerate(lines, 1):
            start = line.find("simply")
            while start >= 0:
                found.append(vale("simply", number, start + 1))
                start = line.find("simply", start + 1)
        return found

    monkeypatch.setattr(style_check, "run_vale", run_vale)
    monkeypatch.setattr(style_check, "PYTHON_CHECKS", ())
    monkeypatch.setattr(style_check.style_profile_check, "profile_findings", lambda _d: ([], []))
    return state


def findings(draft):
    return style_check.check(draft, "en-GB", propose=False)["findings"]


def first(draft):
    found = findings(draft)[0]
    return found, found["occurrences"][0]


def dismiss(draft, reason="deliberate"):
    found, occurrence = first(draft)
    sentence = "it is simply good."
    return style_dismissed.dismiss(draft, found, occurrence, sentence, reason)


def write_table(draft, row):
    head = "| id | rule | match | sentence | reason | date |\n|---|---|---|---|---|---|\n"
    path = dossier.dossier_dir(draft) / dossier.STYLE_DISMISSED_MD
    path.write_text(f"# Dismissed style findings\n\n{head}{row}\n", encoding="utf-8")


class TestDismiss:
    def test_the_count_drops_and_the_occurrence_carries_the_dismissal(self, draft, fake_check):
        assert findings(draft)[0]["count"] == 2
        row = dismiss(draft)
        found = findings(draft)[0]
        assert (found["count"], found["dismissed"]) == (1, 1)
        assert found["occurrences"][0]["dismissed"] == {
            "reason": "deliberate",
            "date": row["date"],
        }
        assert "dismissed" not in found["occurrences"][1]

    def test_the_date_is_today(self, draft, fake_check, monkeypatch):
        fix_day(monkeypatch, style_dismissed)
        assert dismiss(draft)["date"] == DAY

    def test_a_paragraph_inserted_elsewhere_keeps_it_dismissed(self, draft, fake_check):
        dismiss(draft)
        draft.write_text("New first.\n\n" + TEXT, encoding="utf-8")
        found = findings(draft)[0]
        assert (found["count"], found["dismissed"]) == (1, 1)

    def test_changing_the_sentence_brings_the_finding_back_and_keeps_the_row(
        self, draft, fake_check
    ):
        row = dismiss(draft)
        draft.write_text(TEXT.replace("is simply good", "is simply fine"), encoding="utf-8")
        found = findings(draft)[0]
        assert (found["count"], found["dismissed"]) == (2, 0)
        assert row["id"] in style_dismissed.read(draft)

    def test_a_second_dismissal_of_the_same_id_is_refused(self, draft, fake_check):
        dismiss(draft)
        found, occurrence = first(draft)
        with pytest.raises(UsageRefused, match="already dismissed"):
            style_dismissed.dismiss(draft, found, occurrence, "x", None)

    def test_a_draft_without_a_dossier_is_refused(self, draft, fake_check):
        found, occurrence = first(draft)
        for path in dossier.dossier_dir(draft).iterdir():
            path.unlink()
        dossier.dossier_dir(draft).rmdir()
        with pytest.raises(UsageRefused, match="no dossier"):
            style_dismissed.dismiss(draft, found, occurrence, "x", None)

    def test_a_status_on_the_dossier_does_not_report_the_file_missing(self, draft, fake_check):
        dismiss(draft)
        report = _status.status(draft)
        assert dossier.STYLE_DISMISSED_MD not in [file.name for file in report.files]


class TestFile:
    def test_it_is_a_readable_markdown_table(self, draft, fake_check):
        dismiss(draft)
        text = (dossier.dossier_dir(draft) / dossier.STYLE_DISMISSED_MD).read_text()
        assert "| id | rule | match | sentence | reason | date | by |" in text.splitlines()
        assert "deliberate" in text

    def test_the_sentence_is_cut_at_80_and_pipes_are_escaped(self, draft, fake_check):
        found, occurrence = first(draft)
        sentence = "a | b " * 30
        row = style_dismissed.dismiss(draft, found, occurrence, sentence, "x | y")
        assert len(row["sentence"]) in (79, 80)
        back = style_dismissed.read(draft)[row["id"]]
        assert back == row

    def test_a_missing_reason_reads_back_as_none(self, draft, fake_check):
        row = dismiss(draft, reason=None)
        assert style_dismissed.read(draft)[row["id"]]["reason"] is None

    def test_no_file_reads_as_empty(self, draft):
        assert style_dismissed.read(draft) == {}

    def test_a_draft_outside_the_drafts_directory_reads_as_empty(self, tmp_path):
        assert style_dismissed.read(tmp_path / "loose.md") == {}


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


class TestWhoDismissed:
    def test_a_persons_row_has_the_six_cells_an_earlier_release_reads_and_an_agents_seven(
        self, draft, fake_check, monkeypatch
    ):
        mine = dismiss(draft)
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
        found = findings(draft)[0]
        agents = style_dismissed.dismiss(draft, found, found["occurrences"][1], "So.", None)
        table = (dossier.dossier_dir(draft) / dossier.STYLE_DISMISSED_MD).read_text("utf-8")
        header, _, *rows = [cells(line) for line in table.splitlines() if line.startswith("|")]
        assert header == ["id", "rule", "match", "sentence", "reason", "date", "by"]
        assert rows == [
            [mine["id"], mine["rule"], mine["match"], mine["sentence"], "deliberate", mine["date"]],
            [agents["id"], agents["rule"], agents["match"], "So.", "", agents["date"], "agent"],
        ]
        assert style_dismissed.read(draft) == {mine["id"]: mine, agents["id"]: agents}

    def test_a_dismissal_outside_any_session_is_the_persons(self, draft, fake_check):
        row = dismiss(draft)
        assert row["by"] == "person"
        assert style_dismissed.read(draft)[row["id"]] == row

    def test_a_dismissal_in_an_agent_session_is_the_agents(self, draft, fake_check, monkeypatch):
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
        row = dismiss(draft)
        assert row["by"] == "agent"
        assert style_dismissed.read(draft)[row["id"]] == row

    @pytest.mark.parametrize(
        "name, value",
        [
            ("OPENCODE", "1"),
            ("CODEX_THREAD_ID", "gone"),
            ("CLAUDE_CODE_SESSION_ID", "gone"),
            ("CLAUDECODE", "1"),
            ("CHITRAGUPTA_WRITE_SCOPE_FILE", "gone"),
        ],
    )
    def test_an_agent_whose_session_cannot_be_found_is_still_the_agent(
        self, draft, fake_check, monkeypatch, name, value
    ):
        monkeypatch.setenv(name, value)
        assert dismiss(draft)["by"] == "agent"

    @pytest.mark.parametrize(
        "name", ["OPENCODE", "CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "CHITRAGUPTA_WRITE_SCOPE_FILE"]
    )
    def test_a_click_in_a_server_started_by_an_agent_is_the_persons(
        self, draft, fake_check, monkeypatch, name
    ):
        monkeypatch.setenv(name, "1")
        with scope.override(scope.UNRESTRICTED):
            assert dismiss(draft)["by"] == "person"

    def test_an_agent_the_server_limits_to_reading_is_still_the_agent(
        self, draft, fake_check, monkeypatch
    ):
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
        with scope.override(scope.READ):
            assert dismiss(draft)["by"] == "agent"

    def test_a_row_of_six_columns_is_the_persons(self, draft):
        write_table(draft, "| a.1 | r.Very | very | it is very so. | | 2026-12-01 |")
        assert style_dismissed.read(draft) == {
            "a.1": {
                "id": "a.1",
                "rule": "r.Very",
                "match": "very",
                "sentence": "it is very so.",
                "reason": None,
                "date": "2026-12-01",
                "by": "person",
            }
        }

    @pytest.mark.parametrize("by", ["", "Person", "someone"])
    def test_a_choice_whose_maker_cannot_be_read_is_not_the_persons(self, draft, by):
        write_table(draft, f"| a.1 | r.Very | very | it is. | why | 2026-12-01 | {by} |")
        assert style_dismissed.read(draft)["a.1"]["by"] == "agent"

    def test_a_row_of_any_other_length_is_left_out(self, draft):
        write_table(draft, "| a.1 | r.Very | very |")
        assert style_dismissed.read(draft) == {}

    def test_a_new_dismissal_keeps_an_older_row_and_its_maker(self, draft, fake_check, monkeypatch):
        write_table(draft, "| a.1 | r.Very | very | it is very so. | | 2026-12-01 |")
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
        row = dismiss(draft)
        rows = style_dismissed.read(draft)
        assert {key: value["by"] for key, value in rows.items()} == {
            "a.1": "person",
            row["id"]: "agent",
        }


class TestRestore:
    def test_it_removes_the_row_and_brings_the_finding_back(self, draft, fake_check):
        row = dismiss(draft)
        assert style_dismissed.restore(draft, row["id"]) == row
        assert style_dismissed.read(draft) == {}
        assert findings(draft)[0]["count"] == 2

    def test_an_absent_id_is_refused(self, draft, fake_check):
        with pytest.raises(UsageRefused, match="not dismissed"):
            style_dismissed.restore(draft, "abc.1234")


class TestFind:
    def test_it_returns_the_group_and_occurrence(self, draft, fake_check):
        found, occurrence = first(draft)
        assert style_dismissed.find(findings(draft), occurrence["id"]) == (found, occurrence)

    def test_an_unknown_id_is_refused(self, draft, fake_check):
        with pytest.raises(UsageRefused, match="No style finding"):
            style_dismissed.find(findings(draft), "nope")

    def test_a_shared_id_is_refused_naming_the_collision(self):
        grouped = group([vale("simply", 1, 1), vale("simply", 3, 1)], "simply\n\nsimply\n")
        grouped[0]["occurrences"][1]["id"] = grouped[0]["occurrences"][0]["id"]
        with pytest.raises(UsageRefused, match="collision"):
            style_dismissed.find(grouped, grouped[0]["occurrences"][0]["id"])


class TestLapsed:
    def test_a_dismissal_whose_sentence_changed_is_lapsed(self, draft, fake_check):
        row = dismiss(draft)
        draft.write_text(TEXT.replace("is simply good", "is simply fine"), encoding="utf-8")
        assert [r["id"] for r in style_check.check(draft, "en-GB", propose=False)["lapsed"]] == [
            row["id"]
        ]

    def test_a_dialect_rule_this_check_did_not_run_leaves_none_lapsed(self):
        row = {"id": "a.1", "rule": "chitragupta.DialectUS"}
        rows = {"a.1": row, "b.1": {"id": "b.1", "rule": "chitragupta.Just"}}
        left_out = style_language.rules_left_out("en-GB")
        assert [each["id"] for each in style_dismissed.lapsed([], rows, left_out)] == ["b.1"]
        in_us = style_language.rules_left_out("en-US")
        assert row in style_dismissed.lapsed([], rows, in_us)

    def test_nothing_is_lapsed_when_vale_did_not_run(self, draft, fake_check, monkeypatch):
        dismiss(draft)

        def missing(path, language):
            raise style_check.MissingBinary("no vale")

        monkeypatch.setattr(style_check, "run_vale", missing)
        assert style_check.check(draft, "en-GB", propose=False)["lapsed"] == []
