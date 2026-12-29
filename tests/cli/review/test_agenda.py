import json
import re
import os
import shlex
import sqlite3
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from chitragupta.cli.review import agenda as agenda_cli
from chitragupta.cli.review._registry import AIDS
from chitragupta.core import config, review
from chitragupta.core.draft import dossier
from chitragupta.core.refusals import ToolMissing, UsageRefused
from chitragupta.core.review import _aids, agenda
from chitragupta.core.review.agenda import _accept, _recheck, _refresh, _render, _sources
from scripts import gen_schemas
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.conftest import content_draft, filed_then
from tests.kits.review import agenda_item_dict as _item_dict


@pytest.fixture
def refreshable(ledger_con):
    return ledger_con


class TestBuildAgendaAndCli:
    def _draft_with_no_dossier(self, isolated_config, monkeypatch):
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        return draft

    def test_run_writes_md_tex_pdf_and_json(self, isolated_config, monkeypatch):
        draft = self._draft_with_no_dossier(isolated_config, monkeypatch)
        args = agenda_cli.build_parser().parse_args([str(draft)])
        exit_code = agenda_cli.run(args)
        assert exit_code == 0

        written = review.report_path(draft, "agenda", "md")
        assert written.is_file()
        json_path = review.report_path(draft, "agenda", "json")
        payload = json.loads(json_path.read_text())
        assert payload["aid"] == "agenda"
        assert payload["items"] == []

    def test_no_write_flag_exists(self):
        parser = agenda_cli.build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["draft.md", "--write"])

    def test_json_flag_prints_payload_to_stdout(
        self, isolated_config, monkeypatch, capsys, aid_stubs
    ):
        draft = self._draft_with_no_dossier(isolated_config, monkeypatch)
        exit_code = agenda_cli.main([str(draft), "--json"])
        assert exit_code == 0
        out = capsys.readouterr()
        payload = json.loads(out.out)
        assert payload["aid"] == "agenda"
        assert "json" in out.err  # written-files summary moved to stderr
        assert all(stub.calls == [] for stub in aid_stubs.values())

    def test_json_is_the_filed_worklist_then_written_and_accepted_now(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft_with_no_dossier(isolated_config, monkeypatch)
        assert agenda_cli.main([str(draft), "--json"]) == 0
        out = capsys.readouterr().out
        filed = review.report_path(draft, "agenda", "json")
        written = json.loads(out)["written"]
        assert written["md"] == str(review.report_path(draft, "agenda"))
        assert written["json"] == str(filed)
        assert out == filed_then(
            filed.read_text(encoding="utf-8"), written=written, accepted_now=[], unaccepted_now=[]
        )

    def test_missing_draft_exits_one(self, isolated_config, capsys):
        exit_code = agenda_cli.main(["content/drafts/nope.md"])
        assert exit_code == 1

    def test_two_runs_over_unchanged_input_are_byte_identical(self, isolated_config, monkeypatch):
        draft = self._draft_with_no_dossier(isolated_config, monkeypatch)
        args = agenda_cli.build_parser().parse_args([str(draft)])
        agenda_cli.run(args)
        json_path = review.report_path(draft, "agenda", "json")
        first = json_path.read_bytes()

        agenda_cli.run(args)
        second = json_path.read_bytes()
        assert first == second


class TestRecheckPayloadAndText:
    def _groups(self):
        return (
            [_item_dict("r")],
            [_item_dict("p")],
            [_item_dict("n")],
            [_item_dict("a", cls="uncited-claim", unattended=False)],
        )

    def _text(self, groups, counts, failed=(), errors=None):
        payload = _recheck.recheck_payload(
            Path("content/drafts/t/s.md"),
            "b.json",
            groups,
            counts,
            list(failed),
            errors,
            command="cmd",
        )
        return agenda_cli.render_recheck_report(payload)

    def test_text_names_every_group_and_the_objective_line(self):
        text = self._text(self._groups(), (3, 1))
        assert "baseline: b.json" in text
        assert "resolved (1)" in text
        assert "persisting (1)" in text
        assert "new (1)" in text
        assert "accepted (1)" in text
        assert "`r` [prose]: a finding" in text
        assert "3 -> 1 (-2)" in text

    def test_text_states_the_unattended_arrivals(self):
        groups = ([_item_dict("r")], [], [_item_dict("n")], [])
        text = self._text(groups, (1, 1))
        assert "1 -> 1 (+0), 1 new" in text

    def test_text_marks_an_empty_group(self):
        text = self._text(([], [], [], []), (0, 0))
        assert text.count("      -") == 4

    def test_text_names_the_aids_that_were_not_refreshed(self):
        text = self._text(self._groups(), (3, 1), ["verbatim", "support"])
        assert "not refreshed: verbatim, support" in text

    def test_text_says_nothing_about_refreshing_when_every_aid_was(self):
        assert "not refreshed" not in self._text(self._groups(), (3, 1))

    def test_text_names_a_raised_aids_reason(self):
        text = self._text(
            self._groups(), (3, 1), ["verbatim", "support"], {"verbatim": "OSError: gone"}
        )
        assert "not refreshed: verbatim (raised: OSError: gone), support --" in text


@pytest.mark.usefixtures("refreshable")
class TestBaselineCli:
    def _draft(self, isolated_config, monkeypatch) -> Path:
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        return draft

    def _baseline_file(self, tmp_path, items) -> Path:
        path = tmp_path / "baseline.agenda.json"
        path.write_text(json.dumps({"aid": "agenda", "items": items}))
        return path

    def test_baseline_defaults_to_none(self):
        assert agenda_cli.build_parser().parse_args(["d.md"]).baseline is None

    def test_baseline_is_parsed(self):
        args = agenda_cli.build_parser().parse_args(["d.md", "--baseline", "b.json"])
        assert args.baseline == "b.json"

    def test_a_bad_baseline_returns_two_without_refreshing(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        missing = tmp_path / "nope.json"
        exit_code = agenda_cli.main([str(draft), "--baseline", str(missing)])
        assert exit_code == 2
        assert str(missing) in capsys.readouterr().err
        assert all(stub.calls == [] for stub in aid_stubs.values())

    def test_a_missing_draft_still_returns_one(self, isolated_config, capsys, aid_stubs):
        assert agenda_cli.main(["content/drafts/nope.md", "--baseline", "b.json"]) == 1
        assert all(stub.calls == [] for stub in aid_stubs.values())

    def test_json_prints_the_recheck_payload_not_the_agenda(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline_file(tmp_path, [_item_dict("gone")])
        exit_code = agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"])
        assert exit_code == 0
        out = capsys.readouterr()
        payload = json.loads(out.out)
        assert payload["resolved"] == [_item_dict("gone")]
        assert payload["persisting"] == []
        assert payload["new"] == []
        assert payload["objective_before"] == 1
        assert payload["objective_after"] == 0
        assert payload["objective_delta"] == -1
        assert payload["baseline"] == str(baseline)
        assert "--baseline" in payload["command"]
        assert list(payload)[-2:] == ["written", "notes"]
        assert payload["written"]["json"] == str(review.report_path(draft, "agenda", "json"))
        assert "accepted_now" not in payload
        assert "json" in out.err  # the written-files summary is still on stderr
        assert all(len(stub.calls) == 1 for stub in aid_stubs.values() if stub.calls)

    def test_a_baseline_filed_before_759_validates_and_an_item_without_id_does_not(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        old = [
            {
                "id": "prose-old",
                "class": "prose",
                "section": "Survey",
                "citekey": None,
                "line": 3,
                "unattended": True,
                "summary": "a finding",
                "detail": {"message": "a message", "severity": "warning", "count": 1},
            },
            {
                "id": "candidate-old",
                "class": "candidate",
                "section": None,
                "citekey": None,
                "line": None,
                "unattended": False,
                "summary": "a retired class",
                "detail": {"queries": ["digital twin"]},
            },
        ]
        baseline = self._baseline_file(tmp_path, old)
        assert agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        schema = json.loads(
            gen_schemas.ROOT.joinpath("review", "agenda.schema.json").read_text(encoding="utf-8")
        )
        check = Draft202012Validator(schema)
        assert payload["resolved"] == old
        assert check.is_valid(payload)
        current = {**_item_dict("now"), "page": None, "end_page": None}
        current |= {"paragraph": None, "end_paragraph": None}
        current["detail"] = {"message": "a message", "severity": "warning", "count": 1}
        assert check.is_valid({**payload, "persisting": [current]})
        del current["id"]
        assert not check.is_valid({**payload, "resolved": [current]})

    def test_json_reports_a_swap_as_one_new_objective_item(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        finding = {"rule": "chitragupta.DefectMarkers", "match": "prose", "line": 3, "count": 1}
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [finding], "vale_error": None},
        )
        baseline = self._baseline_file(tmp_path, [_item_dict("gone")])
        assert agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert [item["id"] for item in payload["resolved"]] == ["gone"]
        assert payload["objective_delta"] == 0
        assert payload["objective_new"] == 1

    def test_json_stdout_is_only_the_payload(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        for stub in aid_stubs.values():
            stub.chatter = "WROTE A FILE"
        baseline = self._baseline_file(tmp_path, [])
        agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"])
        out = capsys.readouterr().out
        assert "WROTE A FILE" not in out
        json.loads(out)

    def test_without_json_the_text_and_the_summary_share_stdout(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline_file(tmp_path, [_item_dict("gone")])
        assert agenda_cli.main([str(draft), "--baseline", str(baseline)]) == 0
        out = capsys.readouterr()
        assert f"baseline: {baseline}" in out.out
        assert "resolved (1)" in out.out
        assert "json" in out.out
        assert "resolved" not in out.err

    def test_the_agenda_report_is_still_filed_under_baseline(
        self, isolated_config, monkeypatch, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline_file(tmp_path, [])
        agenda_cli.main([str(draft), "--baseline", str(baseline)])
        assert review.report_path(draft, "agenda", "md").is_file()
        payload = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert payload["aid"] == "agenda"

    def test_the_filed_json_records_the_bare_command_so_it_can_serve_as_a_baseline(
        self, isolated_config, monkeypatch, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline_file(tmp_path, [])
        agenda_cli.main([str(draft), "--baseline", str(baseline)])
        filed = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert "--baseline" not in filed["command"]
        assert filed["command"] == shlex.join(
            ["python", "-m", "chitragupta.review", "agenda", str(draft), "--json"]
        )

    def test_a_baseline_at_the_path_this_run_overwrites_is_still_compared_against(
        self, isolated_config, monkeypatch, capsys, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        own = review.write_json(draft, "agenda", {"aid": "agenda", "items": [_item_dict("gone")]})
        agenda_cli.main([str(draft), "--baseline", str(own), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert payload["resolved"] == [_item_dict("gone")]
        assert json.loads(own.read_text())["items"] == []

    def test_a_report_filed_with_the_old_command_still_serves_as_a_baseline(
        self, isolated_config, monkeypatch, capsys, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        agenda_cli.main([str(draft)])
        filed = review.report_path(draft, "agenda", "json")
        old = json.loads(filed.read_text(encoding="utf-8"))
        old["command"] = shlex.join(["python", "-m", "chitragupta.review", "agenda", str(draft)])
        old["items"] = [*old["items"], _item_dict("gone")]
        filed.write_text(json.dumps(old, indent=2), encoding="utf-8")
        capsys.readouterr()
        assert agenda_cli.main([str(draft), "--baseline", str(filed), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["resolved"] == [_item_dict("gone")]
        assert payload["command"].endswith(f"--baseline {shlex.quote(str(filed))} --json")

    def test_objective_after_equals_the_agendas_own_objective_class_count(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {
                "findings": [{"line": 3, "rule": "chitragupta.Weasel", "message": "weasel"}],
                "vale_error": None,
            },
        )
        baseline = self._baseline_file(tmp_path, [])
        agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert payload["objective_after"] == agenda.collect_agenda(draft).objective_class_count
        assert payload["objective_after"] == 1


@pytest.mark.usefixtures("refreshable")
class TestBaselineCliNotRefreshed:
    RUN = "these exact borrowed words"

    def _draft(self, isolated_config, monkeypatch) -> Path:
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text(f"# Survey\n\nSome prose with {self.RUN} in it.\n")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        dossier.log_retrieval(draft, "draft", "digital twin", 5, 3, 100)
        return draft

    def _old_sidecar(self, draft, aid, finding) -> None:
        path = review.write_json(draft, aid, {"findings": [finding]})
        os.utime(path, (1_000_000, 1_000_000))

    def _short_run(self) -> dict:
        return {
            "id": "v1",
            "citekey": "a2024",
            "line": 3,
            "span_words": 4,
            "matched_words": 4,
            "fragment": self.RUN,
            "draft_text": self.RUN,
            "severity": "short",
            "tier": "exact",
        }

    def _baseline_file(self, tmp_path, payload) -> Path:
        path = tmp_path / "baseline.agenda.json"
        path.write_text(json.dumps(payload))
        return path

    def _recheck(self, draft, baseline, capsys) -> dict:
        assert agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"]) == 0
        return json.loads(capsys.readouterr().out)

    def test_a_fully_refreshed_run_lists_nothing(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline_file(tmp_path, {"aid": "agenda", "items": []})
        assert self._recheck(draft, baseline, capsys)["not_refreshed"] == []

    @pytest.mark.parametrize(
        ("returncode", "writes"), [(1, False), (0, False)], ids=["exit-1", "exit-0-wrote-nothing"]
    )
    def test_a_failed_refresh_is_listed_and_its_items_are_not_counted(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs, returncode, writes
    ):
        draft = self._draft(isolated_config, monkeypatch)
        self._old_sidecar(draft, "verbatim", self._short_run())
        assert agenda.collect_agenda(draft).objective_class_count == 1

        aid_stubs["verbatim"].returncode = returncode
        aid_stubs["verbatim"].writes = writes
        baseline = self._baseline_file(tmp_path, {"aid": "agenda", "items": []})
        payload = self._recheck(draft, baseline, capsys)

        assert payload["not_refreshed"] == ["verbatim"]
        assert payload["objective_after"] == 0
        assert payload["new"] == []
        filed = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert filed["objective_class_count"] == 0
        assert filed["sources"]["aids"]["verbatim"]["refreshed"] is False
        assert [item["class"] for item in filed["items"]] == ["verbatim-run"]
        rendered = review.report_path(draft, "agenda", "md").read_text()
        assert "**not refreshed**" in rendered

    def test_a_stale_item_is_neither_persisting_nor_resolved(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        claim = {"id": "c1", "citekey": "a2024", "claim": "a claim", "score": 0.1, "line": 3}
        draft = self._draft(isolated_config, monkeypatch)
        self._old_sidecar(draft, "support", claim)
        agenda_cli.main([str(draft)])
        capsys.readouterr()
        baseline = review.report_path(draft, "agenda", "json")
        assert [item["class"] for item in json.loads(baseline.read_text())["items"]] == [
            "claim-support"
        ]

        aid_stubs["support"].writes = False
        payload = self._recheck(draft, baseline, capsys)
        assert payload["not_refreshed"] == ["support"]
        assert payload["persisting"] == []
        assert payload["resolved"] == []

    def test_a_baseline_marking_an_aid_not_refreshed_does_not_inflate_before(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline_file(
            tmp_path,
            {
                "aid": "agenda",
                "sources": {"aids": {"verbatim": {"refreshed": False}}},
                "items": [_item_dict("v", cls="verbatim-run")],
            },
        )
        payload = self._recheck(draft, baseline, capsys)
        assert payload["not_refreshed"] == []
        assert payload["resolved"] == []
        assert payload["objective_before"] == 0

    def test_the_text_form_names_the_aid(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        aid_stubs["verbatim"].returncode = 1
        baseline = self._baseline_file(tmp_path, {"aid": "agenda", "items": []})
        assert agenda_cli.main([str(draft), "--baseline", str(baseline)]) == 0
        assert "not refreshed: verbatim" in capsys.readouterr().out

    def test_an_aid_that_raises_is_recorded_and_the_recheck_completes(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        self._old_sidecar(draft, "verbatim", self._short_run())
        aid_stubs["verbatim"].raises = RuntimeError("scan blew up")
        baseline = self._baseline_file(tmp_path, {"aid": "agenda", "items": []})
        payload = self._recheck(draft, baseline, capsys)

        assert payload["not_refreshed"] == ["verbatim"]
        assert payload["refresh_errors"] == {"verbatim": "RuntimeError: scan blew up"}
        assert payload["objective_after"] == 0
        assert payload["new"] == []
        filed = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert filed["sources"]["aids"]["verbatim"]["refresh_error"] == (
            "RuntimeError: scan blew up"
        )
        assert filed["objective_class_count"] == 0
        rendered = review.report_path(draft, "agenda", "md").read_text()
        assert "raised: RuntimeError: scan blew up" in rendered


class TestBaselineNeedsALedger:
    def _draft(self, isolated_config, monkeypatch) -> Path:
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        return draft

    def _baseline(self, tmp_path) -> Path:
        path = tmp_path / "baseline.agenda.json"
        path.write_text(json.dumps({"aid": "agenda", "items": []}))
        return path

    def _stale_ledger(self) -> None:
        config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
        sqlite3.connect(config.LEDGER_PATH).close()

    @pytest.mark.parametrize("stale", [False, True], ids=["no-ledger", "stale-ledger"])
    def test_refuses_once_with_the_sync_instruction_and_touches_nothing(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs, stale
    ):
        draft = self._draft(isolated_config, monkeypatch)
        if stale:
            self._stale_ledger()
        argv = [str(draft), "--baseline", str(self._baseline(tmp_path))]
        assert agenda_cli.main([*argv, "--accept", "deadbeef0000"]) == 1
        err = capsys.readouterr().err
        assert err.count("python -m chitragupta.corpus sync") == 1
        assert err.startswith("[error] ")
        assert all(stub.calls == [] for stub in aid_stubs.values())
        assert not review.report_path(draft, "agenda", "json").exists()
        assert _accept.load(draft).records == []

    def test_a_bad_baseline_is_still_reported_first(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        assert agenda_cli.main([str(draft), "--baseline", str(tmp_path / "nope.json")]) == 2
        assert "sync" not in capsys.readouterr().err

    def test_the_bare_mode_still_runs_without_a_ledger(
        self, isolated_config, monkeypatch, capsys, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        assert agenda_cli.main([str(draft)]) == 0
        assert review.report_path(draft, "agenda", "json").is_file()


class TestAcceptedAgendaEndToEnd:
    SENTENCE = "Digital twins are widely deployed in industry."

    def _draft(self, isolated_config, monkeypatch, sentence: str | None = None) -> Path:
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        path = review.write_json(
            draft,
            "uncited",
            {"findings": [{"id": "u1", "line": 3, "sentence": sentence or self.SENTENCE}]},
        )
        os.utime(path, (1_000_000, 1_000_000))
        return draft

    def _only_id(self, draft: Path) -> str:
        built = agenda.collect_agenda(draft)
        assert [item.cls for item in built.items] == ["uncited-claim"]
        return built.items[0].id

    def test_accepting_takes_the_item_off_the_next_worklist(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        assert agenda_cli.main([str(draft), "--accept", item_id]) == 0
        assert f"accepted `{item_id}`" in capsys.readouterr().out

        built = agenda.collect_agenda(draft)
        assert built.items == []
        assert [item.id for item in built.suppressed] == [item_id]

    def test_a_record_that_cannot_be_written_is_a_refusal(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)

        def no_replace(*args):
            raise OSError("disk full")

        monkeypatch.setattr(os, "replace", no_replace)
        assert agenda_cli.main([str(draft), "--accept", item_id]) == 1
        assert "was not written: disk full" in capsys.readouterr().err
        assert not _accept.accepted_path(draft).exists()

    def test_the_help_names_every_class_that_may_be_accepted(self):
        text = " ".join(agenda_cli.build_parser().format_help().split())
        [named] = re.findall(r"Only ([\w ,-]+) may be accepted", text)
        assert set(re.split(r", | and ", named)) == set(_accept.ACCEPTABLE)

    def test_unaccepting_puts_the_item_back_on_the_worklist(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        assert agenda_cli.main([str(draft), "--accept", item_id]) == 0
        assert agenda_cli.main([str(draft), "--unaccept", item_id]) == 0
        assert f"un-accepted `{item_id}`" in capsys.readouterr().out
        assert [item.id for item in agenda.collect_agenda(draft).items] == [item_id]

    def test_unaccepting_an_unrecorded_id_exits_2(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        assert agenda_cli.main([str(draft), "--unaccept", "deadbeef0000"]) == 2
        assert "not in this draft's acceptance record" in capsys.readouterr().err

    def test_json_lists_what_this_run_accepted(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        assert agenda_cli.main([str(draft), "--accept", item_id, "--json"]) == 0
        captured = capsys.readouterr()
        accepted_now = json.loads(captured.out)["accepted_now"]
        assert accepted_now == [f"accepted `{item_id}` [uncited-claim]: `{self.SENTENCE}`"]
        assert captured.err.startswith(f"{accepted_now[0]}\n")

    def test_the_agenda_still_recomputes_from_the_aids(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        agenda_cli.main([str(draft), "--accept", self._only_id(draft)])
        capsys.readouterr()
        review.report_path(draft, "uncited", "json").unlink()
        built = agenda.collect_agenda(draft)
        assert (built.items, built.suppressed) == ([], [])
        assert len(built.sources.accepted.records) == 1

    def test_an_edited_span_brings_the_accepted_item_back(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        agenda_cli.main([str(draft), "--accept", self._only_id(draft)])
        capsys.readouterr()
        review.write_json(
            draft,
            "uncited",
            {"findings": [{"id": "u1", "line": 3, "sentence": "A different claim entirely."}]},
        )
        built = agenda.collect_agenda(draft)
        assert [item.cls for item in built.items] == ["uncited-claim"]
        assert built.suppressed == []

    def test_the_report_lists_the_accepted_item_so_the_record_is_auditable(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        agenda_cli.main([str(draft), "--accept", item_id])
        capsys.readouterr()
        rendered = review.report_path(draft, "agenda", "md").read_text()
        assert "## Accepted" in rendered
        assert f"- `{item_id}` [uncited-claim, suppressed]" in rendered
        assert "Accepted items: read, 1 recorded" in rendered

        payload = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert payload["accepted"] == [
            {
                "id": item_id,
                "class": "uncited-claim",
                "section": "Survey",
                "citekey": None,
                "summary": f"`{self.SENTENCE}`",
                "suppressed": True,
            }
        ]
        assert payload["sources"]["accepted"] == {"available": True, "count": 1}
        assert payload["items"] == []

    def test_a_record_that_matches_nothing_is_still_listed(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        agenda_cli.main([str(draft), "--accept", item_id])
        capsys.readouterr()
        review.report_path(draft, "uncited", "json").unlink()
        built = agenda.collect_agenda(draft)
        rendered = _render.render_markdown(built, "cmd")
        assert f"- `{item_id}` [uncited-claim, not raised by this run]" in rendered
        assert _render.agenda_payload(built, "cmd")["accepted"][0]["suppressed"] is False

    def test_accepting_an_already_accepted_id_says_so_rather_than_refusing(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        agenda_cli.main([str(draft), "--accept", item_id])
        capsys.readouterr()
        assert agenda_cli.main([str(draft), "--accept", item_id]) == 0
        assert "already accepted" in capsys.readouterr().out

    def test_a_defect_class_id_is_refused_with_the_usage_code(
        self, isolated_config, monkeypatch, capsys, ledger_con
    ):
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nA claim [@gone_2024].\n")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        directory = dossier.dossier_dir(draft)
        directory.mkdir(parents=True)
        (directory / dossier.SECTIONS_MD).write_text(
            "| Section | Citekeys |\n| --- | --- |\n| Survey | `gone_2024` |\n"
        )
        built = agenda.collect_agenda(draft)
        defects = [item for item in built.items if item.cls == "missing-citekey"]
        assert defects, "the fixture must raise a defect-class item to refuse"
        assert agenda_cli.main([str(draft), "--accept", defects[0].id]) == 2
        err = capsys.readouterr().err
        assert "cannot be accepted" in err
        assert not _accept.accepted_path(draft).is_file()

    def test_an_unknown_id_is_refused_with_the_usage_code(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        assert agenda_cli.main([str(draft), "--accept", "nosuchid"]) == 2
        assert "No agenda item `nosuchid`" in capsys.readouterr().err

    def test_accept_defaults_to_none_and_is_repeatable(self):
        assert agenda_cli.build_parser().parse_args(["d.md"]).accept is None
        args = agenda_cli.build_parser().parse_args(["d.md", "--accept", "a", "--accept", "b"])
        assert args.accept == ["a", "b"]

    def test_under_json_the_messages_stay_off_stdout(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        assert agenda_cli.main([str(draft), "--accept", item_id, "--json"]) == 0
        out = capsys.readouterr()
        json.loads(out.out)
        assert f"accepted `{item_id}`" in out.err

    def test_the_record_names_the_command_that_wrote_it(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        agenda_cli.main([str(draft), "--accept", item_id])
        capsys.readouterr()
        recorded = json.loads(_accept.accepted_path(draft).read_text())["command"]
        assert recorded == shlex.join(
            ["python", "-m", "chitragupta.review", "agenda", str(draft), "--accept", item_id]
        )

    def test_the_filed_report_still_records_a_command_that_regenerates_an_agenda(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._draft(isolated_config, monkeypatch)
        agenda_cli.main([str(draft), "--accept", self._only_id(draft)])
        capsys.readouterr()
        filed = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert "--accept" not in filed["command"]

    def test_acceptance_never_moves_the_objective_count(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        before = agenda.collect_agenda(draft).objective_class_count
        agenda_cli.main([str(draft), "--accept", self._only_id(draft)])
        capsys.readouterr()
        assert agenda.collect_agenda(draft).objective_class_count == before

    def test_baseline_reports_an_accepted_item_as_accepted_not_resolved(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs, refreshable
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        agenda_cli.main([str(draft), "--accept", item_id])
        capsys.readouterr()
        aid_stubs["uncited"].payload = json.loads(
            review.report_path(draft, "uncited", "json").read_text()
        )
        baseline = tmp_path / "baseline.agenda.json"
        baseline.write_text(
            json.dumps(
                {
                    "aid": "agenda",
                    "items": [_item_dict(item_id, cls="uncited-claim", unattended=False)],
                }
            )
        )
        assert agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["resolved"] == []
        assert [row["id"] for row in payload["accepted"]] == [item_id]

    def test_accepting_under_baseline_records_the_id_the_caller_could_see(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs, refreshable
    ):
        draft = self._draft(isolated_config, monkeypatch)
        item_id = self._only_id(draft)
        monkeypatch.setattr(
            _refresh,
            "refresh_aids",
            lambda d: (
                review.write_json(
                    d,
                    "uncited",
                    {"findings": [{"id": "u1", "line": 3, "sentence": "A quite different claim."}]},
                )
                and (dict.fromkeys(_sources.AID_NAMES, True), {})
            ),
        )
        baseline = tmp_path / "baseline.agenda.json"
        baseline.write_text(json.dumps({"aid": "agenda", "items": []}))
        assert agenda_cli.main([str(draft), "--accept", item_id, "--baseline", str(baseline)]) == 0

        assert _accept.accepted_ids(_accept.load(draft)) == {item_id}
        filed = json.loads(review.report_path(draft, "agenda", "json").read_text())
        assert filed["accepted"] == [
            {
                "id": item_id,
                "class": "uncited-claim",
                "section": "Survey",
                "citekey": None,
                "summary": f"`{self.SENTENCE}`",
                "suppressed": False,
            }
        ]
        assert [item["class"] for item in filed["items"]] == ["uncited-claim"]
        assert filed["items"][0]["id"] != item_id


@pytest.mark.usefixtures("refreshable")
class TestRendersFromItsPayload:
    def _draft(self, isolated_config, monkeypatch) -> Path:
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        return draft

    def _baseline(self, tmp_path) -> Path:
        path = tmp_path / "baseline.agenda.json"
        path.write_text(
            json.dumps({"aid": "agenda", "items": [_item_dict("gone")]}), encoding="utf-8"
        )
        return path

    def test_the_worklist_renders_from_its_payload(self, isolated_config, monkeypatch, tmp_path):
        payload = agenda.build_agenda(self._draft(isolated_config, monkeypatch), formats=["md"])
        assert_renders_from_its_payload(agenda_cli.render_text, payload, tmp_path, monkeypatch)
        written = payload["written"]
        assert (
            agenda_cli.render_text(payload) == f"  md   {written['md']}\n  json {written['json']}\n"
        )

    def test_the_recheck_renders_from_its_payload(
        self, isolated_config, monkeypatch, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        payload = agenda.build_agenda_recheck(draft, self._baseline(tmp_path), formats=["md"])
        assert_renders_from_its_payload(agenda_cli.render_recheck, payload, tmp_path, monkeypatch)

    def test_the_recheck_is_what_a_baseline_run_prints(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = self._baseline(tmp_path)
        payload = agenda.build_agenda_recheck(draft, baseline, formats=["md"])
        assert agenda_cli.main([str(draft), "--baseline", str(baseline), "--formats", "md"]) == 0
        assert capsys.readouterr().out == agenda_cli.render_recheck(payload)


@pytest.mark.usefixtures("refreshable")
class TestARefusedRefresh:
    def test_every_aid_that_can_refuse_prints_it_on_stderr(self):
        for aid, refusal in _aids.NOT_RUN.items():
            assert AIDS[aid][0].REFUSALS[refusal][1] == "stderr"

    def test_it_prints_as_the_aids_own_command_does_and_is_no_error(
        self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs
    ):
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        for aid, refusal in (("verbatim", UsageRefused("bad allowlist")), ("support", None)):
            aid_stubs[aid].writes = False
            aid_stubs[aid].raises = refusal or ToolMissing("no model", exit_code=0)
        baseline = tmp_path / "baseline.agenda.json"
        baseline.write_text(json.dumps({"aid": "agenda", "items": []}), encoding="utf-8")
        assert agenda_cli.main([str(draft), "--baseline", str(baseline), "--json"]) == 0
        out = capsys.readouterr()
        assert out.err.startswith("bad allowlist\nsupport: not run -- no model\n")
        payload = json.loads(out.out)
        assert payload["not_refreshed"] == ["verbatim", "support"]
        assert payload["refresh_errors"] == {}


class TestTextAndJsonAreOneDict:
    def _draft(self, isolated_config, monkeypatch) -> Path:
        draft = content_draft(isolated_config, "drafts/t/survey.md")
        draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
        monkeypatch.setattr(
            agenda._sources.style_check,
            "check",
            lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
        )
        return draft

    def test_the_worklist(self, isolated_config, monkeypatch, capsys):
        draft = self._draft(isolated_config, monkeypatch)
        document = assert_same_dict("review agenda", [str(draft), "--formats", "md"], capsys)
        assert document["verb"] == "review agenda"
        assert list(document)[5:8] == ["version", "view", "sources"]
        assert document["view"] == "report"
        filed = json.loads(Path(document["written"]["json"]).read_text(encoding="utf-8"))
        assert filed["view"] == "report"

    @pytest.mark.usefixtures("refreshable")
    def test_the_comparison(self, isolated_config, monkeypatch, capsys, tmp_path, aid_stubs):
        draft = self._draft(isolated_config, monkeypatch)
        baseline = tmp_path / "baseline.agenda.json"
        baseline.write_text(
            json.dumps({"aid": "agenda", "items": [_item_dict("gone")]}), encoding="utf-8"
        )
        argv = [str(draft), "--baseline", str(baseline), "--formats", "md"]
        document = assert_same_dict("review agenda", argv, capsys, key="recheck")
        assert document["verb"] == "review agenda"
        assert list(document)[5:8] == ["version", "view", "baseline"]
        assert document["view"] == "recheck"
        filed = json.loads(Path(document["written"]["json"]).read_text(encoding="utf-8"))
        assert filed["view"] == "report"
        assert [item["id"] for item in document["resolved"]] == ["gone"]
