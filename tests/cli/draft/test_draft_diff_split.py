import json

import pytest

from chitragupta.cli import draft
from chitragupta.core.results import printed
from chitragupta.cli.draft import diff
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import render_output
from chitragupta.core.draft.dossier import DossierError, _versions
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.core.draft.draft_diff import _redline
from chitragupta.core.draft.draft_diff._command import DiffRefused, build_diff
from chitragupta.core.draft.render_output._errors import MissingBinary, OutsideContentDir
from chitragupta.core.refusals import NotFound
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli.draft.test_retrieve import merged
from tests.cli.draft.test_render import refusing
from tests.document_schemas import assert_matches_schema
from tests.kits.draft import (
    diff_draft,
    diff_review_dir,
    fake_tex_render,
    seed_diff_keys,
    snapshotted_draft,
)


@pytest.fixture
def unchanged(isolated_config, ledger_con):
    seed_diff_keys(ledger_con)
    path = diff_draft()
    _versions.take(path, trigger="mark-revision")
    return path


class TestRenderText:
    @pytest.mark.parametrize("output_format", ["md", "pdf"])
    def test_it_renders_from_its_payload(
        self, isolated_config, ledger_con, redlined, tmp_path, monkeypatch, output_format
    ):
        payload = build_diff(str(snapshotted_draft(ledger_con)), output_format=output_format)
        assert_renders_from_its_payload(diff.render_text, payload, tmp_path, monkeypatch)

    def test_an_unchanged_draft_renders_from_its_payload(self, unchanged, tmp_path, monkeypatch):
        payload = build_diff(str(unchanged))
        assert_renders_from_its_payload(diff.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_the_filed_markdown_then_the_redline(self, isolated_config, ledger_con, redlined):
        payload = build_diff(str(snapshotted_draft(ledger_con)), output_format="pdf")
        markdown = (diff_review_dir() / "survey.diff.md").read_text(encoding="utf-8")
        assert diff.render_text(payload) == f"{markdown}{redlined}\n"

    @pytest.mark.parametrize("output_format", ["md", "pdf"])
    def test_main_prints_the_rendered_payload(
        self, isolated_config, ledger_con, redlined, capsys, output_format
    ):
        path = snapshotted_draft(ledger_con)
        assert diff.main([str(path), "--format", output_format]) == 0
        out = capsys.readouterr().out
        assert out == diff.render_text(build_diff(str(path), output_format=output_format))

    def test_json_prints_the_payload_but_the_redline_and_its_notes(
        self, isolated_config, ledger_con, redlined, capsys
    ):
        path = snapshotted_draft(ledger_con)
        assert diff.main([str(path), "--json", "--format", "pdf"]) == 0
        captured = capsys.readouterr()
        payload = build_diff(str(path), output_format="pdf")
        assert payload["notes"] == ["[pandoc] a note"]
        shown = {**printed(payload, ("report_file", "redline", "notes")), "notes": []}
        document = json.dumps(shown, indent=2, ensure_ascii=False)
        assert captured.out == f"{document}\n"
        filed = (diff_review_dir() / "survey.diff.json").read_text(encoding="utf-8")
        assert captured.out == filed
        assert_matches_schema(json.loads(filed), filed=True)
        assert captured.err == f"[pandoc] a note\n{redlined}\n"


class TestStreams:
    def test_the_report_then_the_notes_then_the_redline(
        self, isolated_config, ledger_con, redlined, monkeypatch
    ):
        path = snapshotted_draft(ledger_con)
        stream = merged(monkeypatch)
        assert diff.main([str(path), "--format", "pdf"]) == 0
        markdown = (diff_review_dir() / "survey.diff.md").read_text(encoding="utf-8")
        assert stream.getvalue() == f"{markdown}[pandoc] a note\n{redlined}\n"

    def test_json_then_the_notes_then_the_redline(
        self, isolated_config, ledger_con, redlined, monkeypatch
    ):
        path = snapshotted_draft(ledger_con)
        stream = merged(monkeypatch)
        assert diff.main([str(path), "--format", "pdf", "--json"]) == 0
        document = (diff_review_dir() / "survey.diff.json").read_text(encoding="utf-8")
        assert stream.getvalue() == f"{document}[pandoc] a note\n{redlined}\n"

    def test_a_failed_redline_follows_the_report(self, isolated_config, ledger_con, monkeypatch):
        path = snapshotted_draft(ledger_con)
        monkeypatch.setattr(render_output, "render", fake_tex_render([]))
        monkeypatch.setattr(_redline, "redline", refusing(_redline.RedlineFailed("no pdf")))
        stream = merged(monkeypatch)
        assert diff.main([str(path), "--format", "pdf"]) == 1
        markdown = (diff_review_dir() / "survey.diff.md").read_text(encoding="utf-8")
        assert stream.getvalue() == f"{markdown}[error] no pdf\n"

    def test_under_json_a_failed_redline_leaves_the_report_the_only_document(
        self, isolated_config, ledger_con, monkeypatch, capsys
    ):
        path = snapshotted_draft(ledger_con)
        monkeypatch.setattr(render_output, "render", fake_tex_render([]))
        monkeypatch.setattr(_redline, "redline", refusing(_redline.RedlineFailed("no pdf")))
        assert diff.main([str(path), "--format", "pdf", "--json"]) == 1
        captured = capsys.readouterr()
        assert captured.out == (diff_review_dir() / "survey.diff.json").read_text(encoding="utf-8")
        assert captured.err == "[error] no pdf\n"


class TestRefusals:
    @pytest.mark.parametrize(
        "refusal",
        [
            DiffRefused("not a draft"),
            VersionError("no snapshot"),
            DossierError("no dossier"),
            OutsideContentDir("outside content"),
            MissingBinary("no latexdiff"),
        ],
        ids=["diff", "version", "dossier", "outside", "missing-binary"],
    )
    def test_each_is_one_error_line_on_stderr_and_exit_1(self, monkeypatch, capsys, refusal):
        monkeypatch.setattr(diff, "build_diff", refusing(refusal))
        assert diff.main(["d.md"]) == 1
        captured = capsys.readouterr()
        assert (captured.out, captured.err) == ("", f"[error] {refusal}\n")

    def test_a_refusal_it_does_not_raise_escapes(self, monkeypatch):
        monkeypatch.setattr(diff, "build_diff", refusing(NotFound("elsewhere")))
        with pytest.raises(NotFound):
            diff.main(["d.md"])

    def test_no_ledger_is_left_to_the_dispatcher(self, monkeypatch, capsys):
        monkeypatch.setattr(diff, "build_diff", refusing(ledger.NoLedger("No ledger here.")))
        with pytest.raises(ledger.NoLedger):
            diff.main(["d.md"])
        assert draft.main(["diff", "d.md"]) == 1
        assert capsys.readouterr().err == "[error] No ledger here.\n"

    def test_every_flag_reaches_the_builder(self, monkeypatch, unchanged):
        seen = []

        def build(*args):
            seen.append(args)
            return build_diff(str(unchanged))

        monkeypatch.setattr(diff, "build_diff", build)
        assert diff.main(["d.md", "--against", "2", "--format", "pdf", "--json"]) == 0
        assert seen == [("d.md", "2", "pdf")]
