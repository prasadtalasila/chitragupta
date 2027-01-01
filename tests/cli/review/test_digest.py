import json
import shlex
from pathlib import Path

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import digest as digest_cli
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.corpus import ledger
from chitragupta.core.review.verbatim_digest import _match as match, _recheck as recheck
from chitragupta.core.review import verbatim_digest
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.verbatim_digest.test_review_digest import (
    DIGEST,
    KEY,
    SOURCE,
    a_digest,
    a_payload,
)
from tests.core.review.test_review_quotation import a_source
from tests.kits.review import filed_then


@pytest.fixture(autouse=True)
def _a_synced_ledger(isolated_config):
    ledger.connect().close()


class TestRecheckOutput:
    def test_payload_and_text_say_the_same_thing(self):
        draft = a_digest(DIGEST)
        stays = match.Finding("unquoted-text", 8, "Stays sentence.", (KEY,))
        comparison = recheck.compare(a_payload(draft, stays), a_payload(draft, stays))
        data = recheck.recheck_payload(draft, "b.json", comparison, command="cmd")
        text = digest_cli.render_recheck_report(data)
        assert data["aid"] == "digest" and data["baseline"] == "b.json"
        assert data["fell"] is False and "fell: no" in text
        assert "baseline: b.json" in text
        assert "persisting: 1" in text and "resolved: 0" in text and "new: 0" in text
        assert "unquoted-text: 1 -> 1" in text
        assert "unsupported fraction: 0.1 -> 0.1" in text
        assert "copied fraction: 0.0 -> 0.0" in text


class TestRegistration:
    def test_digest_is_an_aid_with_a_module_and_a_label(self):
        assert review.AIDS["digest"] == "Verbatim digest"
        assert review_main.AIDS["digest"][0] is digest_cli


class TestRun:
    def test_files_md_and_json_and_prints_the_summary(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        assert review_main.main(["digest", str(draft), "--formats", "md"]) == 0
        out = capsys.readouterr().out
        md = config.REVIEW_DIR / "dt" / "notes.digest.md"
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        assert md.is_file() and js.is_file()
        assert str(md) in out and str(js) in out
        data = json.loads(js.read_text(encoding="utf-8"))
        expected = ["python", "-m", "chitragupta.review", "digest", str(draft), "--formats", "md"]
        assert data["command"] == shlex.join([*expected, "--json"])
        assert data["counts"]["unquoted-text"] == 2
        assert data["counts"]["unsupported-text"] == 2
        assert data["words_copied"] == 17 and data["words_flagged"] == 12
        assert data["unsupported_fraction"] == round(12 / data["words_total"], 3)
        assert "Unsupported fraction" in md.read_text(encoding="utf-8")

    def test_json_goes_to_stdout_and_the_summary_to_stderr(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        assert review_main.main(["digest", str(draft), "--json", "--formats", "md"]) == 0
        captured = capsys.readouterr()
        assert json.loads(captured.out)["aid"] == "digest"
        assert "notes.digest.json" in captured.err

    def test_json_is_the_filed_document_then_what_was_written(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        assert review_main.main(["digest", str(draft), "--json", "--formats", "md"]) == 0
        filed = review.report_path(draft, "digest", "json")
        written = {"md": str(review.report_path(draft, "digest")), "json": str(filed)}
        assert capsys.readouterr().out == filed_then(
            filed.read_text(encoding="utf-8"), written=written
        )

    def test_a_digest_with_no_prose_exits_zero(self, capsys):
        draft = a_digest("# Only a heading\n")
        assert review_main.main(["digest", str(draft), "--json", "--formats", "md"]) == 0
        assert json.loads(capsys.readouterr().out)["unsupported_fraction"] == 0.0

    def test_a_draft_outside_content_exits_one(self, tmp_path, capsys):
        outside = tmp_path / "notes.md"
        outside.write_text("x\n", encoding="utf-8")
        assert review_main.main(["digest", str(outside)]) == 1
        assert "content" in capsys.readouterr().err

    def test_a_missing_draft_exits_one(self, capsys):
        assert review_main.main(["digest", str(config.DRAFTS_DIR / "nope.md")]) == 1

    def test_a_bad_baseline_exits_two_before_reading_the_ledger(
        self, tmp_path, capsys, monkeypatch
    ):
        draft = a_digest(DIGEST)
        bad = tmp_path / "notes.agenda.json"
        bad.write_text(json.dumps({"aid": "agenda", "items": []}), encoding="utf-8")
        monkeypatch.setattr(
            verbatim_digest, "build_report", lambda *_: pytest.fail("built a report")
        )
        assert review_main.main(["digest", str(draft), "--baseline", str(bad)]) == 2
        assert "not a digest payload" in capsys.readouterr().err

    def test_baseline_prints_the_comparison_and_refiles_the_report(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        review_main.main(["digest", str(draft), "--formats", "md"])
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        draft.write_text(DIGEST.replace("And a closing thought of mine.\n", ""), encoding="utf-8")
        assert (
            review_main.main(["digest", str(draft), "--baseline", str(js), "--formats", "md"]) == 0
        )
        out = capsys.readouterr().out
        assert "resolved: 2" in out and "new: 0" in out and "fell: yes" in out
        assert json.loads(js.read_text(encoding="utf-8"))["counts"]["unquoted-text"] == 1

    def test_baseline_with_json_prints_the_comparison_payload(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        review_main.main(["digest", str(draft), "--formats", "md"])
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        capsys.readouterr()
        argv = ["digest", str(draft), "--baseline", str(js), "--json", "--formats", "md"]
        assert review_main.main(argv) == 0
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert data["baseline"] == str(js) and data["fell"] is False
        assert data["command"].endswith("--json")
        assert list(data)[-2:] == ["written", "notes"]
        assert data["written"] == {
            "md": str(review.report_path(draft, "digest")),
            "json": str(review.report_path(draft, "digest", "json")),
        }
        assert "notes.digest.md" in captured.err

    def test_the_filed_command_is_the_bare_one_even_under_baseline(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        review_main.main(["digest", str(draft), "--formats", "md"])
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        review_main.main(["digest", str(draft), "--baseline", str(js), "--formats", "md"])
        assert "--baseline" not in json.loads(js.read_text(encoding="utf-8"))["command"]

    def test_a_report_filed_with_the_old_command_still_serves_as_a_baseline(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        review_main.main(["digest", str(draft), "--formats", "md"])
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        old = json.loads(js.read_text(encoding="utf-8"))
        old["command"] = shlex.join(["python", "-m", "chitragupta.review", "digest", str(draft)])
        js.write_text(json.dumps(old, indent=2), encoding="utf-8")
        capsys.readouterr()
        argv = ["digest", str(draft), "--formats", "md", "--baseline", str(js), "--json"]
        assert review_main.main(argv) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["persisting"] == old["items"] and data["resolved"] == data["new"] == []

    def test_main_with_default_formats_files_the_bare_command(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        assert digest_cli.main([str(draft)]) == 0
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        assert json.loads(js.read_text(encoding="utf-8"))["command"] == shlex.join(
            ["python", "-m", "chitragupta.review", "digest", str(draft), "--json"]
        )
        assert "notes.digest.md" in capsys.readouterr().out

    def test_the_standalone_parser_carries_the_same_defaults(self):
        parser = digest_cli.build_parser()
        args = parser.parse_args(["x.md"])
        assert (args.formats, args.json, args.baseline) == ("md,tex,pdf", False, None)


class TestRenderText:
    def test_it_renders_from_its_payload(self, tmp_path, monkeypatch):
        a_source(KEY, (4, SOURCE))
        payload = verbatim_digest.build_digest(a_digest(DIGEST), formats=["md"])
        assert_renders_from_its_payload(digest_cli.render_text, payload, tmp_path, monkeypatch)
        assert digest_cli.render_text(payload).startswith("  md   ")

    def test_the_recheck_renders_from_its_payload(self, tmp_path, monkeypatch):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        baseline = verbatim_digest.build_digest(draft, formats=["md"])["written"]["json"]
        payload = verbatim_digest.build_digest_recheck(draft, baseline, formats=["md"])
        assert_renders_from_its_payload(digest_cli.render_recheck, payload, tmp_path, monkeypatch)

    def test_the_recheck_is_what_a_baseline_run_prints(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        baseline = verbatim_digest.build_digest(draft, formats=["md"])["written"]["json"]
        payload = verbatim_digest.build_digest_recheck(draft, baseline, formats=["md"])
        assert digest_cli.main([str(draft), "--baseline", baseline, "--formats", "md"]) == 0
        assert capsys.readouterr().out == digest_cli.render_recheck(payload)


class TestTextAndJsonAreOneDict:
    def test_the_report(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        document = assert_same_dict("review digest", [str(draft), "--formats", "md"], capsys)
        assert document["verb"] == "review digest"
        assert list(document)[5:9] == ["version", "draft_digest", "view", "unsupported_fraction"]
        assert document["view"] == "report"
        filed = json.loads(Path(document["written"]["json"]).read_text(encoding="utf-8"))
        assert filed["view"] == "report"

    def test_the_comparison(self, capsys):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        baseline = verbatim_digest.build_digest(draft, formats=["md"])["written"]["json"]
        argv = [str(draft), "--baseline", baseline, "--formats", "md"]
        document = assert_same_dict("review digest", argv, capsys, key="recheck")
        assert document["verb"] == "review digest"
        assert list(document)[5:9] == ["version", "draft_digest", "view", "baseline"]
        assert document["view"] == "recheck"
        filed = json.loads(Path(document["written"]["json"]).read_text(encoding="utf-8"))
        assert filed["view"] == "report"
        assert document["baseline"] == baseline
