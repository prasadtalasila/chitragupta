import json
import shutil
from pathlib import Path

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft import style
from chitragupta.core.draft import dossier
from chitragupta.core.draft import style_check, style_dismissed

from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.test_style_check import fake_run, finding


class TestMain:
    def test_it_exits_zero_with_findings(self, survey_draft, monkeypatch, capsys):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
        monkeypatch.setattr(style_check, "_run", fake_run({str(survey_draft): [finding()] * 3}))
        assert style.main([str(survey_draft)]) == 0
        assert "not a gate" in capsys.readouterr().out

    def test_it_exits_zero_with_no_findings(self, survey_draft, monkeypatch, capsys):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
        monkeypatch.setattr(style_check, "_run", fake_run({}))
        assert style.main([str(survey_draft)]) == 0
        assert "no findings" in capsys.readouterr().out

    def test_a_missing_binary_warns_and_still_exits_zero(self, survey_draft, monkeypatch, capsys):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: None)
        assert style.main([str(survey_draft)]) == 0
        assert "WARNING" in capsys.readouterr().out

    def test_a_missing_binary_stops_after_the_first_draft(self, survey_draft, monkeypatch, capsys):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: None)
        style.main([str(survey_draft), str(survey_draft)])
        assert capsys.readouterr().out.count("WARNING") == 1

    def test_an_unreadable_draft_warns_and_still_exits_zero(
        self, survey_draft, monkeypatch, capsys
    ):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")

        def _raise(*_args, **_kwargs):
            raise OSError("permission denied")

        monkeypatch.setattr(style_check, "_run", _raise)
        assert style.main([str(survey_draft)]) == 0
        assert "WARNING" in capsys.readouterr().out

    def test_a_broken_exceptions_file_is_a_usage_error_not_a_finding(
        self, survey_draft, monkeypatch, capsys
    ):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
        monkeypatch.setattr(style_check, "_run", fake_run({}))

        def _broken(*_args, **_kwargs):
            raise ValueError("style_exceptions.toml: malformed TOML")

        monkeypatch.setattr(style_check, "check", _broken)
        assert style.main([str(survey_draft)]) == 2
        captured = capsys.readouterr()
        assert "style_exceptions.toml" in captured.err
        assert captured.out == ""

    def test_json_carries_the_findings_and_the_not_a_verdict_notice(
        self, survey_draft, monkeypatch, capsys
    ):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
        monkeypatch.setattr(style_check, "_run", fake_run({str(survey_draft): [finding()]}))
        assert style.main([str(survey_draft), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert "not a gate" in payload["notice"]
        assert payload["drafts"][0]["findings"][0]["match"] == "simply"

    def test_the_text_is_rendered_from_the_printed_document(
        self, survey_draft, monkeypatch, capsys
    ):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
        monkeypatch.setattr(style_check, "_run", fake_run({str(survey_draft): [finding()]}))
        document = assert_same_dict("draft style", [str(survey_draft)], capsys)
        assert document["drafts"][0]["findings"][0]["match"] == "simply"

    def test_json_reports_a_missing_binary_as_a_warning_not_an_empty_result(
        self, survey_draft, monkeypatch, capsys
    ):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: None)
        style.main([str(survey_draft), "--json"])
        assert json.loads(capsys.readouterr().out)["warnings"]


def style_payload(draft="content/drafts/s.md", view="live"):
    checked = {
        "draft": draft,
        "language": "en-GB",
        "language_source": "scope.md",
        "findings": [
            {
                "rule": "chitragupta.DefectMarkers",
                "match": "simply",
                "line": 3,
                "message": "'simply' is a defect marker.",
                "severity": "warning",
                "count": 2,
                "dismissed": 1,
                "id": "3fa9c21",
                "occurrences": [
                    {"id": "3fa9c21.a7b2", "line": 3},
                    {"id": "3fa9c21.0c11", "line": 9},
                    {
                        "id": "3fa9c21.77e0",
                        "line": 12,
                        "dismissed": {"reason": "on purpose", "date": "2026-12-14"},
                    },
                ],
            },
            {
                "rule": "chitragupta.Just",
                "match": "just",
                "line": 5,
                "message": "Drop 'just'.",
                "severity": "warning",
                "count": 0,
                "dismissed": 1,
                "id": "b9ca401",
                "occurrences": [
                    {
                        "id": "b9ca401.db34",
                        "line": 5,
                        "dismissed": {"reason": None, "date": "2026-12-13"},
                    }
                ],
            },
        ],
        "proposed_language": None,
        "vale_error": None,
        "lapsed": [
            {
                "id": "0d0d0d0.1111",
                "rule": "chitragupta.Just",
                "match": "just",
                "sentence": "it was just so.",
                "reason": "quoted",
                "date": "2026-12-01",
            }
        ],
    }
    return {
        "notice": "Review aid, not a gate.",
        "view": view,
        "drafts": [checked],
        "warnings": ["w: x"],
    }


class TestRenderText:
    def test_renders_from_its_payload(self, tmp_path, monkeypatch):
        assert_renders_from_its_payload(style.render_text, style_payload(), tmp_path, monkeypatch)

    def test_each_draft_then_each_warning(self):
        assert style.render_text(style_payload()) == (
            f"{Path('content/drafts/s.md')}\n"
            "  dialect: en-GB (from scope.md)\n"
            "      3  warning    'simply' is a defect marker. (x2) 3fa9c21 (1 dismissed)\n"
            "           line 3  3fa9c21.a7b2   line 9  3fa9c21.0c11\n"
            "  1 finding(s). A review aid, not a gate: nothing here blocks the draft.\n"
            "WARNING: w: x\n"
        )

    def test_the_dismissed_view_lists_reason_date_and_the_lapsed(self):
        assert style.render_text(style_payload(view="dismissed")) == (
            f"{Path('content/drafts/s.md')}\n"
            "  dialect: en-GB (from scope.md)\n"
            "      3  warning    'simply' is a defect marker. 3fa9c21\n"
            "           line 12  3fa9c21.77e0  dismissed 2026-12-14: on purpose\n"
            "      5  warning    Drop 'just'. b9ca401\n"
            "           line 5  b9ca401.db34  dismissed 2026-12-13\n"
            "  0d0d0d0.1111  chitragupta.Just 'just': no longer in the draft"
            " (dismissed 2026-12-01: quoted)\n"
            "  3 dismissed. `draft style restore <draft> <id>` brings one back.\n"
            "WARNING: w: x\n"
        )

    @pytest.mark.parametrize("flags", [[], ["--json"]])
    def test_the_output_is_what_the_payload_renders(self, survey_draft, monkeypatch, capsys, flags):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
        monkeypatch.setattr(style_check, "_run", fake_run({str(survey_draft): [finding()]}))

        assert style.main([str(survey_draft), *flags]) == 0
        printed = capsys.readouterr().out

        payload = style_check.build_style([str(survey_draft)])
        expected = json.dumps(payload, indent=2) + "\n" if flags else style.render_text(payload)
        assert printed == expected


@pytest.fixture
def draft(survey_draft):
    return survey_draft


class TestSetLanguageRoundTrip:
    def test_the_cli_reports_what_it_wrote(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["set-language", str(draft), "en-GB"]) == 0
        assert "en-GB" in capsys.readouterr().out

    def test_the_cli_exits_one_on_a_bad_tag_without_a_traceback(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["set-language", str(draft), "nonsense!"]) == 1
        assert "BCP-47" in capsys.readouterr().err


ACTION = {"Name": "remove", "Params": None}
AGENTS_CHOICE = "Recorded as an agent's choice, so it does not count towards a preference."


@pytest.fixture
def vale_draft(survey_draft, monkeypatch):
    survey_draft.write_text("It is simply wrong.\n\nAnd simply so.\n", encoding="utf-8")
    dossier.init(survey_draft, "survey")
    found = [
        {**finding(line=1), "Span": [7, 12], "Action": ACTION},
        {**finding(line=3), "Span": [5, 10], "Action": ACTION},
    ]
    monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")
    monkeypatch.setattr(style_check, "_run", fake_run({str(survey_draft): found}))
    return survey_draft


def ids(draft):
    (report,) = style_check.build_style([str(draft)])["drafts"]
    (group,) = [f for f in report["findings"] if f["match"] == "simply"]
    return group["id"], [o["id"] for o in group["occurrences"]]


class TestVerbs:
    def test_the_listing_shows_every_occurrence_id_under_its_group(self, vale_draft, capsys):
        group, occurrences = ids(vale_draft)
        assert style.main([str(vale_draft)]) == 0
        out = capsys.readouterr().out
        assert group in out
        assert f"line 1  {occurrences[0]}" in out and f"line 3  {occurrences[1]}" in out

    def test_fix_writes_the_draft_and_prints_what_changed(self, vale_draft, capsys):
        group, _ = ids(vale_draft)
        assert style.main(["fix", str(vale_draft), group]) == 0
        assert vale_draft.read_text(encoding="utf-8") == "It is wrong.\n\nAnd so.\n"
        out = capsys.readouterr().out
        assert "- It is simply wrong." in out and "+ It is wrong." in out
        assert "gate:" in out

    def test_fix_of_an_unknown_id_is_refused(self, vale_draft, capsys):
        assert style.main(["fix", str(vale_draft), "nope.0000"]) == 2
        assert "No style finding" in capsys.readouterr().err

    @pytest.mark.parametrize("verb", ["fix", "dismiss"])
    def test_a_broken_exceptions_file_is_a_json_refusal(
        self, vale_draft, verb, isolated_config, capsys
    ):
        isolated_config.STYLE_DIR.mkdir()
        isolated_config.STYLE_EXCEPTIONS_PATH.write_text("terms = 3\n", encoding="utf-8")
        assert style.main([verb, str(vale_draft), "abc123.0000", "--json"]) == 2
        out = capsys.readouterr().out
        assert json.loads(out)["refusal"]["reason"] == "usage"

    def test_exceptions_in_their_old_place_leave_the_json_valid(
        self, vale_draft, isolated_config, monkeypatch, capsys
    ):
        monkeypatch.setattr(isolated_config, "PROJECT_ROOT", isolated_config.CONTENT_DIR.parent)
        isolated_config.OLD_STYLE_EXCEPTIONS_PATH.write_text(
            'terms = ["simply"]\n', encoding="utf-8"
        )
        assert style.main([str(vale_draft), "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert document["drafts"][0]["findings"] == []
        assert document["notes"] == [
            "[note] content/style_exceptions.toml is read, but its place is now "
            "content/style/style_exceptions.toml. Move it there."
        ]

    @pytest.mark.parametrize("verb", ["fix", "dismiss"])
    def test_a_missing_draft_is_a_json_refusal(self, vale_draft, verb, capsys):
        missing = str(vale_draft.with_name("gone.md"))
        assert style.main([verb, missing, "abc123.0000", "--json"]) == 2
        assert json.loads(capsys.readouterr().out)["refusal"]["reason"] == "usage"

    def test_dismiss_then_restore(self, vale_draft, capsys):
        _, occurrences = ids(vale_draft)
        assert style.main(["dismiss", str(vale_draft), occurrences[0], "--reason", "meant"]) == 0
        assert "dismissed" in capsys.readouterr().out
        assert style.main([str(vale_draft)]) == 0
        listed = capsys.readouterr().out
        assert "(1 dismissed)" in listed and occurrences[0] not in listed
        assert style.main([str(vale_draft), "--dismissed"]) == 0
        assert f"{occurrences[0]}  dismissed" in capsys.readouterr().out
        assert style.main(["restore", str(vale_draft), occurrences[0]]) == 0
        assert "restored" in capsys.readouterr().out
        assert style.main([str(vale_draft)]) == 0
        assert occurrences[0] in capsys.readouterr().out

    @pytest.mark.parametrize("verb", ["fix", "dismiss"])
    def test_an_agents_choice_is_said_not_to_count(self, vale_draft, verb, monkeypatch, capsys):
        _, (mine, agents) = ids(vale_draft)
        assert style.main([verb, str(vale_draft), mine]) == 0
        assert AGENTS_CHOICE not in capsys.readouterr().out
        monkeypatch.setenv("CLAUDECODE", "1")
        assert style.main([verb, str(vale_draft), agents]) == 0
        assert capsys.readouterr().out.endswith(f"{AGENTS_CHOICE}\n")

    def test_an_agents_fix_that_was_not_recorded_says_nothing_of_it(
        self, vale_draft, monkeypatch, capsys
    ):
        group, _ = ids(vale_draft)
        shutil.rmtree(dossier.dossier_dir(vale_draft))
        monkeypatch.setenv("CLAUDECODE", "1")
        assert style.main(["fix", str(vale_draft), group, "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert (len(payload["changed"]), payload["by"]) == (2, None)
        assert "Recorded" not in style.render_fix(payload)

    def test_fix_text_is_rendered_from_its_document(self, vale_draft, capsys):
        group, _ = ids(vale_draft)
        before = vale_draft.read_text(encoding="utf-8")
        shutil.rmtree(dossier.dossier_dir(vale_draft))
        document = assert_same_dict(
            "draft style fix",
            [str(vale_draft), group],
            capsys,
            between=lambda: vale_draft.write_text(before, encoding="utf-8"),
        )
        assert document["verb"] == "draft style fix"

    def test_dismiss_finds_an_id_only_the_language_given_lists(self, vale_draft, monkeypatch):
        _, (ident, _other) = ids(vale_draft)
        ran = style_check.run_vale
        monkeypatch.setattr(
            style_check, "run_vale", lambda draft, tag: ran(draft, tag) if tag == "en-US" else []
        )
        assert style.main(["dismiss", str(vale_draft), ident]) == 2
        assert style.main(["dismiss", str(vale_draft), ident, "--language", "en-US"]) == 0
        assert list(style_dismissed.read(vale_draft)) == [ident]

    def test_dismiss_text_is_rendered_from_its_document(self, vale_draft, capsys):
        _, occurrences = ids(vale_draft)
        document = assert_same_dict(
            "draft style dismiss",
            [str(vale_draft), occurrences[0]],
            capsys,
            between=lambda: style_dismissed.restore(vale_draft, occurrences[0]),
        )
        assert document["dismissed"]["id"] == occurrences[0]

    def test_restore_text_is_rendered_from_its_document(self, vale_draft, capsys):
        _, occurrences = ids(vale_draft)
        style.main(["dismiss", str(vale_draft), occurrences[0]])
        capsys.readouterr()
        document = assert_same_dict(
            "draft style restore",
            [str(vale_draft), occurrences[0]],
            capsys,
            between=lambda: (
                style.main(["dismiss", str(vale_draft), occurrences[0]]),
                capsys.readouterr(),
            ),
        )
        assert document["restored"]["id"] == occurrences[0]
