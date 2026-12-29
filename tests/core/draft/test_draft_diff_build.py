import json
import subprocess

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier, render_output
from chitragupta.core.draft.dossier import _versions
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.core.draft.draft_diff import _redline
from chitragupta.core.draft.draft_diff._command import (
    REDLINE,
    REPORT,
    DiffRefused,
    build_diff,
)
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.draft.render_output._gate import UngatedDraft
from chitragupta.core.draft.render_output._math import MathMappingError
from tests.core.draft.test_render import failing
from tests.kits.draft import (
    diff_draft,
    DIFF_NEW,
    DIFF_OLD,
    diff_review_dir,
    fake_tex_render,
    seed_diff_keys,
    snapshotted_draft,
)


def filed(stem="survey"):
    return json.loads((diff_review_dir() / f"{stem}.diff.json").read_text(encoding="utf-8"))


class TestBuildDiff:
    def test_the_payload_is_the_filed_report_and_no_redline(self, isolated_config, ledger_con):
        path = snapshotted_draft(ledger_con)
        payload = build_diff(str(path))
        assert list(payload) == [*list(filed())[:-1], "report_file", "redline", "notes"]
        assert "report_file" not in filed()
        assert {key: payload[key] for key in filed()} == filed()
        assert payload["redline"] is None

    def test_the_report_leaves_as_an_event_before_the_redline(
        self, isolated_config, ledger_con, redlined, emitted
    ):
        path = snapshotted_draft(ledger_con)
        payload = build_diff(str(path), output_format="pdf")
        assert payload["redline"] == str(redlined)
        assert [event["kind"] for event in emitted] == [REPORT, "notice", REDLINE]
        assert emitted[0]["report"] == filed()
        assert emitted[2]["redline"] == str(redlined)

    @pytest.mark.parametrize("output_format", ["md", "pdf"])
    @pytest.mark.parametrize("changed", [True, False], ids=["changed", "unchanged"])
    def test_a_diff_names_its_report(
        self, isolated_config, ledger_con, redlined, tmp_path, monkeypatch, output_format, changed
    ):
        monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
        path = snapshotted_draft(ledger_con)
        if not changed:
            path.write_text(DIFF_OLD, encoding="utf-8")
        payload = build_diff(str(path), output_format=output_format)
        assert payload["has_changes"] is changed
        assert payload["report_file"] == "content/review/dt/survey.diff.md"
        assert (tmp_path / payload["report_file"]).is_file()

    def test_an_unchanged_draft_makes_no_redline(self, isolated_config, ledger_con, emitted):
        seed_diff_keys(ledger_con)
        path = diff_draft()
        _versions.take(path, trigger="mark-revision")
        payload = build_diff(str(path), output_format="pdf")
        assert (payload["has_changes"], payload["redline"]) == (False, None)
        assert [event["kind"] for event in emitted] == [REPORT]

    def test_against_names_the_baseline(self, isolated_config, ledger_con):
        path = snapshotted_draft(ledger_con, label="sent to supervisor")
        payload = build_diff(str(path), against="sent to supervisor")
        assert payload["old"]["label"] == "sent to supervisor"

    def test_against_a_snapshot_holding_its_dossier(self, isolated_config, ledger_con):
        seed_diff_keys(ledger_con)
        path = diff_draft()
        dossier.init(path, "survey")
        _versions.take(path, trigger="manual", label="bind", with_dossier=True)
        path.write_text(DIFF_NEW, encoding="utf-8")
        payload = build_diff(str(path), against="bind")
        assert payload["old"]["label"] == "bind"
        assert payload["has_changes"] is True

    def test_it_prints_nothing(self, isolated_config, ledger_con, redlined, capsys):
        build_diff(str(snapshotted_draft(ledger_con)), output_format="pdf")
        assert capsys.readouterr() == ("", "")


class TestRefusals:
    def test_a_missing_draft(self, isolated_config):
        path = config.DRAFTS_DIR / "dt" / "nope.md"
        with pytest.raises(DiffRefused, match="No such draft"):
            build_diff(str(path))

    def test_a_draft_outside_drafts(self, isolated_config):
        path = config.CONTENT_DIR / "notes" / "survey.md"
        path.parent.mkdir(parents=True)
        path.write_text(DIFF_OLD, encoding="utf-8")
        with pytest.raises(DiffRefused, match="is not under"):
            build_diff(str(path))

    def test_two_formats(self, isolated_config):
        path = diff_draft()
        baseline = diff_draft("\\section{Twins}\n\nText.\n", name="survey.tex")
        with pytest.raises(DiffRefused) as raised:
            build_diff(str(path), against=str(baseline))
        assert str(raised.value) == (
            "the baseline is .tex, the draft is .md; they cannot be compared"
        )
        assert raised.value.exit_code == 1

    def test_no_snapshot_is_the_store_s_own_refusal(self, isolated_config):
        with pytest.raises(VersionError):
            build_diff(str(diff_draft()))

    def test_a_cited_draft_with_no_ledger(self, isolated_config):
        path = diff_draft()
        _versions.take(path, trigger="mark-revision")
        with pytest.raises(ledger.NoLedger):
            build_diff(str(path))

    @pytest.mark.parametrize(
        "failure",
        [
            UngatedDraft("the gate refuses"),
            MathMappingError("no mapping"),
            subprocess.CalledProcessError(1, ["pandoc"]),
        ],
        ids=["gate", "math", "pandoc"],
    )
    def test_a_failed_render_is_a_refusal(self, isolated_config, ledger_con, monkeypatch, failure):
        path = snapshotted_draft(ledger_con)
        monkeypatch.setattr(render_output, "render", failing(failure))
        with pytest.raises(DiffRefused) as raised:
            build_diff(str(path), output_format="pdf")
        assert (str(raised.value), raised.value.__cause__) == (str(failure), failure)

    def test_a_failed_redline_is_a_refusal_after_the_report(
        self, isolated_config, ledger_con, monkeypatch, emitted
    ):
        path = snapshotted_draft(ledger_con)
        monkeypatch.setattr(render_output, "render", fake_tex_render([]))
        monkeypatch.setattr(_redline, "redline", failing(_redline.RedlineFailed("no pdf")))
        with pytest.raises(DiffRefused, match="^no pdf$"):
            build_diff(str(path), output_format="pdf")
        assert [event["kind"] for event in emitted] == [REPORT]

    def test_a_missing_tool_is_render_s_own_refusal(self, isolated_config, ledger_con, monkeypatch):
        path = snapshotted_draft(ledger_con)
        monkeypatch.setattr(render_output, "render", failing(MissingBinary("no pandoc")))
        with pytest.raises(MissingBinary):
            build_diff(str(path), output_format="pdf")
