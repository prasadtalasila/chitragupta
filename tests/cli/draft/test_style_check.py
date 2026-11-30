import json
from pathlib import Path

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft import style
from chitragupta.core.draft import dossier
from chitragupta.core.draft import style_check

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
        self, isolated_config, monkeypatch, capsys
    ):
        monkeypatch.setattr(style_check.programs, "resolve_program", lambda _: "/usr/bin/vale")

        def _raise(*_args, **_kwargs):
            raise OSError("no such file")

        monkeypatch.setattr(style_check, "_run", _raise)
        assert style.main(["content/drafts/gone.md"]) == 0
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


def style_payload(draft="content/drafts/s.md"):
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
            }
        ],
        "proposed_language": None,
        "vale_error": None,
    }
    return {"notice": "Review aid, not a gate.", "drafts": [checked], "warnings": ["w: x"]}


class TestRenderText:
    def test_renders_from_its_payload(self, tmp_path, monkeypatch):
        assert_renders_from_its_payload(style.render_text, style_payload(), tmp_path, monkeypatch)

    def test_each_draft_then_each_warning(self):
        assert style.render_text(style_payload()) == (
            f"{Path('content/drafts/s.md')}\n"
            "  dialect: en-GB (from scope.md)\n"
            "      3  warning    'simply' is a defect marker. (x2)\n"
            "  1 finding(s). A review aid, not a gate: nothing here blocks the draft.\n"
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
