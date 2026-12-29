import json
import shlex
import tarfile

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_archive import render_export, render_restore, render_rollback
from chitragupta.cli.draft._dossier_declare_author import render_declare_author
from chitragupta.cli.draft._dossier_status import render_status
from chitragupta.core import config
from chitragupta.core import acronyms
from chitragupta.core.draft import dossier
from chitragupta.core.draft.authorship import _files, person_step
from chitragupta.core.draft.dossier import _archive, _drift, _retrieval
from chitragupta.core.terminal_profile import quoted
from tests.conftest import ATTRIBUTED_DRAFT, drift_payload
from tests.conftest import RESTATED_BLOCK as _RESTATED_BLOCK
from tests.conftest import REWORDED_BLOCK as _REWORDED_BLOCK
from tests.conftest import TWO_BLOCKS as _TWO_BLOCKS
from tests.conftest import fill_dossier as _fill_dossier
from tests.conftest import prune_fixture
from tests.conftest import seed_corpus as _seed_corpus
from tests.conftest import seed_ledger_citekeys as _seed_ledger
from tests.conftest import write_glossary as _write_glossary


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


class TestSuggestAcronyms:
    def test_cli_reports_no_new_acronyms(self, draft, capsys, monkeypatch):
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        assert dossier_cli.main(["acronyms-suggest", str(draft)]) == 0
        assert "No new acronyms" in capsys.readouterr().out

    @pytest.mark.parametrize("apply", [[], ["--apply"]])
    def test_a_missing_draft_is_refused_exit_2(self, draft, capsys, apply):
        gone = draft.with_name("gone.md")
        assert dossier_cli.main(["acronyms-suggest", str(gone), *apply]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"acronyms-suggest: no such file: {gone}\n"

    def test_cli_prints_a_suggestion_and_writes_nothing(self, draft, capsys, monkeypatch):
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        vendored = config.shipped("assets", "style", "acronyms.toml")
        vocab_before = vendored.read_text()

        assert dossier_cli.main(["acronyms-suggest", str(draft)]) == 0

        out = capsys.readouterr().out
        assert "DTaaS" in out
        assert "Digital Twin as a Service" in out
        assert "Case is authoritative" in out
        assert vendored.read_text() == vocab_before


class TestApplySuggestions:
    def test_cli_apply_refuses_and_writes_nothing_when_unset(
        self, draft, tmp_path, capsys, monkeypatch
    ):
        vendored = tmp_path / "vendored.toml"
        vendored.write_text('PDF = "Portable Document Format"\n', encoding="utf-8")
        monkeypatch.setattr(config, "ACRONYMS_DEFAULT_PATH", vendored)
        monkeypatch.setattr(config, "ACRONYMS_PATH", vendored)
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        vocab_before = vendored.read_text(encoding="utf-8")

        assert dossier_cli.main(["acronyms-suggest", str(draft), "--apply"]) == 0

        out = capsys.readouterr().out
        assert "[style].acronyms is not set" in out
        assert vendored.read_text(encoding="utf-8") == vocab_before

    def test_cli_apply_reports_nothing_new_when_the_user_path_is_set(
        self, draft, tmp_path, capsys, monkeypatch
    ):
        user_path = tmp_path / "content" / "acronyms.toml"
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")

        assert dossier_cli.main(["acronyms-suggest", str(draft), "--apply"]) == 0

        assert "No new acronyms" in capsys.readouterr().out
        assert not user_path.exists()

    def test_cli_apply_reports_what_it_wrote(self, draft, tmp_path, capsys, monkeypatch):
        user_path = tmp_path / "content" / "acronyms.toml"
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        monkeypatch.setattr(config, "ACRONYMS_PATH", user_path)
        dossier.init(draft, "survey")
        _write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")

        assert dossier_cli.main(["acronyms-suggest", str(draft), "--apply"]) == 0

        out = capsys.readouterr().out
        assert "Wrote 1 new entry" in out
        assert "DTaaS" in out
        assert "Case is authoritative" in out


class TestStatus:
    def test_a_prose_file_reports_filled_in_rather_than_a_count(self, draft, capsys):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "steering.md").write_text(
            "# Steering\n\n## 2026-08-06 -- shorter\n\nCut the platform section.\n"
        )
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "steering.md   filled in" in out
        assert "steering.md   2 entries" not in out


class TestCli:
    def test_init_then_status_then_sections(self, draft, capsys):
        assert dossier_cli.main(["init", str(draft), "--genre", "survey"]) == 0
        assert dossier_cli.main(["status", str(draft)]) == 0
        assert dossier_cli.main(["sections", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "scope.md" in out
        assert "1. First" in out

    def test_status_without_a_dossier_exits_nonzero_with_the_fix(self, draft, capsys):
        assert dossier_cli.main(["status", str(draft)]) == 1
        assert "init" in capsys.readouterr().out

    def test_status_without_a_ledger_still_exits_zero(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["status", str(draft)]) == 0
        assert "unavailable" in capsys.readouterr().out

    def test_sections_on_a_missing_draft_exits_nonzero(self, isolated_config, capsys):
        assert dossier_cli.main(["sections", "content/drafts/nope.md"]) == 1
        assert "No such draft" in capsys.readouterr().err

    def test_list_with_nothing_to_list(self, isolated_config, capsys):
        assert dossier_cli.main(["list"]) == 0
        assert "No dossiers" in capsys.readouterr().out

    def test_export_then_restore_round_trip(self, draft, tmp_path, capsys):
        dossier_cli.main(["init", str(draft), "--genre", "survey"])
        archive = tmp_path / "b.tar.gz"
        assert dossier_cli.main(["export", "--out", str(archive)]) == 0
        draft.unlink()
        assert dossier_cli.main(["restore", str(archive)]) == 0
        assert not draft.exists(), "a dry run must not write"
        assert "Would restore" in capsys.readouterr().out
        assert dossier_cli.main(["restore", str(archive), "--force"]) == 0
        assert draft.is_file()

    def test_export_at_backs_up_one_version(self, draft, tmp_path, capsys):
        dossier_cli.main(["init", str(draft), "--genre", "survey"])
        dossier_cli.main(["snapshot", str(draft), "--label", "first"])
        kept = draft.read_bytes()
        draft.write_text("# later\n", encoding="utf-8")
        archive = tmp_path / "b.tar.gz"
        argv = ["export", "dt-for-engineers/survey", "--at", "first", "--out", str(archive)]
        assert dossier_cli.main(argv) == 0
        assert dossier_cli.main(["restore", str(archive), "--force"]) == 0
        assert draft.read_bytes() == kept

    @pytest.mark.parametrize(
        "argv, code, said",
        [
            (["--at", "first"], 2, "name exactly one"),
            (["dt-for-engineers", "--at", "first"], 2, "names none"),
            (["dt-for-engineers/survey", "--at", "first", "--with-rendered"], 2, "--with-rendered"),
            (["dt-for-engineers/survey", "--at", "nope"], 1, "has no version 'nope'"),
        ],
    )
    def test_export_at_refuses_in_one_line(self, draft, capsys, argv, code, said):
        dossier_cli.main(["init", str(draft), "--genre", "survey"])
        dossier_cli.main(["snapshot", str(draft), "--label", "first"])
        capsys.readouterr()
        assert dossier_cli.main(["export", *argv]) == code
        err = capsys.readouterr().err
        assert err.startswith("[error] ") and said in err and err.count("\n") == 1

    def test_rollback_is_a_dry_run_until_force(self, draft, capsys):
        dossier_cli.main(["init", str(draft), "--genre", "survey"])
        dossier_cli.main(["snapshot", str(draft), "--label", "sent"])
        capsys.readouterr()
        held = draft.read_text(encoding="utf-8")
        draft.write_text("# A rewrite\n", encoding="utf-8")

        assert dossier_cli.main(["rollback", str(draft), "sent"]) == 0
        out = capsys.readouterr().out
        assert out.startswith("Would roll back to 001-sent:\n")
        assert (
            f"python -m chitragupta.draft dossier rollback {quoted(dossier.draft_relpath(draft))} "
            "001-sent --force" in out
        )
        assert draft.read_text(encoding="utf-8") == "# A rewrite\n"

        assert dossier_cli.main(["rollback", str(draft), "sent", "--force"]) == 0
        out = capsys.readouterr().out
        assert out.startswith("Rolled back to 001-sent:\n")
        assert "002-before-rollback-" in out
        assert draft.read_text(encoding="utf-8") == held

    def test_rollback_to_a_version_with_no_dossier_exits_nonzero(self, draft, capsys):
        dossier_cli.main(["init", str(draft), "--genre", "survey"])
        plain = dossier._versions.take(draft, trigger="manual", label="old")
        capsys.readouterr()
        assert dossier_cli.main(["rollback", str(draft), plain.label]) == 1
        assert "holds no dossier" in capsys.readouterr().err

    def test_rollback_text_shortens_a_long_list_and_names_what_it_left(self):
        payload = {
            "draft": "content/drafts/s.md",
            "snapshot": "003-sent",
            "performed": True,
            "restore": [f"content/f{n:02d}.md" for n in range(12)],
            "left": ["content/drafts/figures/new.tex"],
            "saved_as": "004-before-rollback-x",
        }
        text = render_rollback(payload)
        assert "    content/f09.md\n    ... and 2 more\n" in text
        assert (
            "  1 file(s) made since, left as they are\n    content/drafts/figures/new.tex\n" in text
        )
        assert text.endswith("  The state before it is kept as 004-before-rollback-x.\n")

    def test_the_printed_force_commands_quote_a_path_with_a_space_or_a_quote(self):
        draft, archive = "content/drafts/it's a draft.md", "exports/my export.tar.gz"
        rollback = {
            "draft": draft,
            "snapshot": "001-sent",
            "performed": False,
            "restore": [],
            "left": [],
        }
        assert f"dossier rollback {quoted(draft)} 001-sent --force\n" in render_rollback(rollback)
        restore = {
            "archive": archive,
            "content_dir": "content",
            "performed": False,
            "new": [],
            "overwrite": [],
            "joined": [],
            "tokens_add": 0,
            "tokens_present": 0,
        }
        assert f"dossier restore {quoted(archive)} --force\n" in render_restore(restore)
        export = {"archive": archive, "count": 1, "size": 1024, "tokens_lines": 0}
        assert f"dossier restore {quoted(archive)} --force\n" in render_export(export)

    def test_export_with_nothing_to_export_exits_nonzero(self, isolated_config, capsys):
        assert dossier_cli.main(["export"]) == 1
        assert "Nothing to export" in capsys.readouterr().err

    def test_restore_of_a_missing_archive_exits_nonzero(self, isolated_config, capsys):
        assert dossier_cli.main(["restore", "nope.tar.gz"]) == 1
        assert "No such archive" in capsys.readouterr().err

    def test_init_on_a_draft_outside_drafts_reports_the_rule(
        self, isolated_config, tmp_path, capsys
    ):
        stray = tmp_path / "stray.md"
        stray.write_text("# x\n", encoding="utf-8")
        assert dossier_cli.main(["init", str(stray), "--genre", "survey"]) == 1
        assert "not under" in capsys.readouterr().err


class TestRetrievalLog:
    def test_status_reports_the_measured_cost(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400)
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "1 call(s) returned 2,400 characters" in out

    def test_status_says_nothing_about_retrieval_when_nothing_was_logged(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier_cli.main(["status", str(draft)])
        assert "call(s) returned" not in capsys.readouterr().out

    def test_status_flags_a_run_that_searched_and_recorded_nothing(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400)
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "searched and recorded nothing it found" in out

    def test_status_does_not_flag_a_dossier_that_recorded_what_it_found(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400)
        evidence = dossier.dossier_dir(draft) / "evidence.md"
        evidence.write_text(evidence.read_text() + "\n## ferko_architecting_2022\n")
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "1 kept, 0 rejected" in out
        assert "searched and recorded nothing" not in out


class TestRevisionMarker:
    def test_status_prints_the_breakdown_once_there_is_more_than_one_segment(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q1", 15, 15, 100)
        _retrieval.mark_revision(draft, "shorten intro")
        dossier.log_retrieval(draft, "search", "q2", 15, 15, 200)
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "by revision:" in out
        assert "initial draft" in out
        assert "shorten intro" in out
        assert "1 call(s), 100 characters" in out
        assert "1 call(s), 200 characters" in out

    def test_status_omits_the_breakdown_with_only_one_segment(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "q", 15, 15, 100)
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "by revision:" not in out

    def test_cli_mark_revision_writes_a_row(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["mark-revision", str(draft), "--label", "cli pass"]) == 0
        segments = _retrieval.retrieval_cost_by_revision(dossier.dossier_dir(draft))
        assert segments == []
        text = (dossier.dossier_dir(draft) / "retrieval.md").read_text(encoding="utf-8")
        assert "| revision | cli pass | 0 | 0 | 0 |" in text
        assert "cli pass" in capsys.readouterr().out


class TestDuplicateEvidenceBlocks:
    def test_check_evidence_names_the_duplicated_key(self, draft, doubled_evidence, capsys):
        assert dossier_cli.main(["check-evidence", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "kept_paper_2024: 2 blocks under one citekey" in out


class TestDriftCollectionScoping:
    def test_an_unresolvable_recorded_collection_is_reported_not_clean(self, draft):
        dossier.init(draft, "survey")
        target = dossier.dossier_dir(draft)
        dossier.log_retrieval(
            draft, "search", "digital twin", 15, 15, 100, collection="Digital twins > Modelling"
        )
        _seed_corpus(
            [("in_shelf_2024", "In shelf", "digital twin architecture", ("digital-twins",))]
        )
        report = _drift.drift(target)
        assert report.unresolved_collections == ["Digital twins > Modelling"]
        assert report.candidates == []
        assert report.clean is False
        assert report.as_dict()["unresolved_collections"] == ["Digital twins > Modelling"]
        out = render_status(drift_payload(report))
        assert "1 recorded collection(s) no longer resolve" in out
        assert "Digital twins > Modelling" in out


class TestStatusAllCLI:
    def test_exits_zero_and_names_the_findings(self, grounded, capsys):
        _seed_corpus(
            [
                ("other_paper_2025", "Other", "text"),
                ("fresh_twin_2026", "A fresh twin", "digital twin co-simulation"),
            ]
        )
        assert dossier_cli.main(["status", "--all"]) == 0
        out = capsys.readouterr().out
        assert "kept_paper_2024" in out  # cited, now gone
        assert "fresh_twin_2026" in out  # new, matches a logged query
        assert "1. First" in out  # the section to edit

    def test_exits_zero_with_no_dossiers_at_all(self, isolated_config, capsys):
        assert dossier_cli.main(["status", "--all"]) == 0
        assert "No dossiers" in capsys.readouterr().out

    def test_exits_zero_with_no_ledger(self, grounded, capsys):
        assert dossier_cli.main(["status", "--all"]) == 0
        assert "unavailable" in capsys.readouterr().out

    def test_an_uncheckable_dossier_is_not_reported_as_current(self, grounded, capsys):
        assert dossier_cli.main(["status", "--all"]) == 0
        out = capsys.readouterr().out
        assert "could not be checked" in out
        assert "drift is unknown" in out
        assert "Every dossier is current" not in out

    def test_a_mixed_sweep_reports_both_the_drift_and_the_unknown(self, grounded, capsys):
        stray = config.DOSSIERS_DIR / "orphan"
        stray.mkdir(parents=True)
        (stray / "scope.md").write_text("# Scope\n")
        _seed_corpus([("other_paper_2025", "Other", "text")])
        assert dossier_cli.main(["status", "--all"]) == 0
        out = capsys.readouterr().out
        assert "have drifted" in out
        assert "could not be checked" not in out

    def test_a_clean_dossier_says_so(self, grounded, capsys):
        _seed_corpus([("kept_paper_2024", "Kept", "sourdough bread")])
        assert dossier_cli.main(["status", "--all"]) == 0
        assert "no drift" in capsys.readouterr().out.lower()

    def test_json_is_machine_readable_for_the_reviser(self, grounded, capsys):
        _seed_corpus(
            [
                ("other_paper_2025", "Other", "text"),
                ("fresh_twin_2026", "A fresh twin", "digital twin co-simulation"),
            ]
        )
        assert dossier_cli.main(["status", "--all", "--json"]) == 0
        payload = __import__("json").loads(capsys.readouterr().out)
        (entry,) = payload["dossiers"]
        assert entry["missing"] == {"kept_paper_2024": ["1. First"]}
        assert entry["candidates"][0]["citekey"] == "fresh_twin_2026"
        assert entry["candidates"][0]["queries"] == ["digital twin"]

    def test_json_for_one_draft_has_the_same_shape(self, grounded, draft, capsys):
        _seed_corpus([("fresh_twin_2026", "Fresh", "digital twin")])
        assert dossier_cli.main(["status", str(draft), "--json"]) == 0
        payload = __import__("json").loads(capsys.readouterr().out)
        assert len(payload["dossiers"]) == 1

    def test_json_reports_a_missing_dossier_and_exits_1(self, draft, capsys):
        _seed_corpus([("fresh_twin_2026", "Fresh", "digital twin")])
        assert dossier_cli.main(["status", str(draft), "--json"]) == 1
        (entry,) = __import__("json").loads(capsys.readouterr().out)["dossiers"]
        assert entry["missing"] == {}
        assert entry["candidates"] == []
        assert entry["recorded"] is None, "nothing on disk recorded a fingerprint"

    def test_a_draft_and_all_together_is_refused(self, draft, capsys):
        assert dossier_cli.main(["status", str(draft), "--all"]) == 2
        assert "not both" in capsys.readouterr().err

    def test_neither_a_draft_nor_all_is_refused(self, isolated_config, capsys):
        assert dossier_cli.main(["status"]) == 2
        assert "--all" in capsys.readouterr().err

    def test_a_dossier_whose_draft_is_gone_is_flagged(self, grounded, draft, capsys):
        draft.unlink()
        _seed_corpus([("kept_paper_2024", "Kept", "text")])
        dossier_cli.main(["status", "--all"])
        assert "draft missing" in capsys.readouterr().out

    def test_the_candidate_list_is_capped_with_a_visible_remainder(self, grounded, capsys):
        _seed_corpus(
            [("kept_paper_2024", "Kept", "digital twin")]
            + [(f"fresh_{n}_2026", f"Fresh {n}", "digital twin study") for n in range(12)]
        )
        dossier_cli.main(["status", "--all"])
        assert "more" in capsys.readouterr().out

    def test_a_missing_citekey_list_is_capped_too(self, grounded, capsys):
        (grounded / "sections.md").write_text(
            "# Sections\n\n| section | citekeys |\n|---|---|\n"
            + "".join(f"| S{n} | `gone_{n}_2024` |\n" for n in range(12))
        )
        _seed_corpus([("survivor_2026", "Survivor", "sourdough")])
        dossier_cli.main(["status", "--all"])
        out = capsys.readouterr().out
        assert "13 cited citekey(s) no longer in the ledger" in out
        assert "... and 3 more" in out

    def test_missing_citations_are_reported_without_any_candidates(self, grounded, capsys):
        _seed_corpus([("survivor_2026", "Survivor", "sourdough bread")])
        dossier_cli.main(["status", "--all"])
        out = capsys.readouterr().out
        assert "no longer in the ledger" in out
        assert "new candidate(s)" not in out


class TestReconsider:
    def test_it_does_not_by_itself_make_a_dossier_drifted(self, grounded, capsys):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("turned_down_2023", "Turned down", "digital twin"),
            ]
        )
        report = _drift.drift(grounded)
        assert report.reconsider
        assert report.clean
        assert dossier_cli.main(["status", "--all"]) == 0
        out = capsys.readouterr().out
        assert "no drift" in out
        assert "turned_down_2023" not in out

    def test_it_is_printed_once_the_dossier_is_already_drifting(self, grounded, capsys):
        _seed_corpus(
            [
                ("turned_down_2023", "Turned down", "digital twin"),
                ("fresh_twin_2026", "Fresh", "digital twin"),
            ]
        )
        dossier_cli.main(["status", "--all"])
        out = capsys.readouterr().out
        assert "turned_down_2023" in out
        assert "off topic" in out

    def test_json_always_carries_it_for_the_reviser(self, grounded, capsys):
        _seed_corpus(
            [
                ("kept_paper_2024", "Kept", "digital twin"),
                ("turned_down_2023", "Turned down", "digital twin"),
            ]
        )
        dossier_cli.main(["status", "--all", "--json"])
        (entry,) = __import__("json").loads(capsys.readouterr().out)["dossiers"]
        assert entry["reconsider"] == [
            {
                "citekey": "turned_down_2023",
                "title": "Turned down",
                "queries": ["digital twin"],
                "reason": "off topic",
            }
        ]

    def test_the_reconsider_list_is_capped_with_a_visible_remainder(self, grounded, capsys):
        (grounded / "rejected.md").write_text(
            "# Rejected\n\n| citekey | query | why |\n|---|---|---|\n"
            + "".join(f"| `old_{n}_2023` | digital twin | thin |\n" for n in range(12))
        )
        _seed_corpus(
            [("fresh_twin_2026", "Fresh", "digital twin")]
            + [(f"old_{n}_2023", f"Old {n}", "digital twin study") for n in range(12)]
        )
        dossier_cli.main(["status", "--all"])
        out = capsys.readouterr().out
        assert "12 previously rejected paper(s)" in out
        assert "... and 2 more" in out

    def test_the_trailer_does_not_contradict_the_reconsider_list(self, grounded, capsys):
        _seed_corpus(
            [
                ("turned_down_2023", "Turned down", "digital twin"),
                ("fresh_twin_2026", "Fresh", "digital twin"),
            ]
        )
        dossier_cli.main(["status", "--all"])
        out = capsys.readouterr().out
        assert "turned down before" not in out
        assert "the reconsider list is" in out


class TestStatusCLIOutput:
    def test_a_dossier_that_outlived_its_draft_says_so(self, draft, capsys):
        dossier.init(draft, "survey")
        draft.unlink()
        assert dossier_cli.main(["status", str(dossier.dossier_dir(draft))]) == 0
        assert "MISSING -- the dossier outlived its draft" in capsys.readouterr().out

    def test_a_file_that_was_never_created_reads_absent(self, draft, capsys):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "steering.md").unlink()
        dossier_cli.main(["status", str(draft)])
        assert "steering.md   absent" in capsys.readouterr().out.replace("  ", "  ")

    def test_the_kept_and_rejected_tally_appears_beside_the_retrieval_cost(
        self, grounded, draft, capsys
    ):
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "1 call(s) returned" in out
        assert "1 kept, 1 rejected" in out

    def test_no_outline_md_means_no_outline_block(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier_cli.main(["status", str(draft)])
        assert "Outline:" not in capsys.readouterr().out

    def test_outline_block_reports_run_not_run_and_extended(self, draft, capsys):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## Failure modes\n\nbrief: text\n\nqueries:\n"
            "- timestep mismatch\n- solver divergence\n"
        )
        dossier.log_retrieval(draft, "search", "timestep mismatch", 5, 5, 100, origin="declared")
        dossier.log_retrieval(draft, "search", "surrogate model", 5, 5, 100, origin="extended")
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "Outline: 1 declared query run, 1 not, 1 extended, 0 regrounded." in out
        assert "not run   Failure modes: 'solver divergence'" in out
        assert "extended  'surrogate model'" in out

    def test_outline_block_names_a_declared_query_that_returned_nothing(self, draft, capsys):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## Failure modes\n\nbrief: text\n\nqueries:\n- timestep mismatch\n"
        )
        dossier.log_retrieval(draft, "search", "timestep mismatch", 5, 0, 0, origin="declared")
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert (
            "Outline: 1 declared query run (1 with no evidence), 0 not, "
            "0 extended, 0 regrounded." in out
        )
        assert "no evidence  Failure modes: 'timestep mismatch'" in out

    def test_outline_block_reports_a_regrounded_query_as_run(self, draft, capsys):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## Failure modes\n\nbrief: text\n\nqueries:\n- timestep mismatch\n"
        )
        dossier.log_retrieval(draft, "search", "timestep mismatch", 5, 5, 100, origin="reground")
        dossier_cli.main(["status", str(draft)])
        out = capsys.readouterr().out
        assert "Outline: 1 declared query run, 0 not, 0 extended, 1 regrounded." in out
        assert "regrounded  'timestep mismatch'" in out

    def test_a_dossier_with_no_fingerprint_reports_the_current_corpus_instead(self, draft, capsys):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "scope.md").write_text("# Scope\n\n- genre: survey\n")
        _seed_ledger(["a_paper_2024", "b_paper_2024"])
        assert dossier_cli.main(["status", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "scope.md records no corpus fingerprint" in out
        assert "now: 2 citekeys" in out

    def test_an_unmoved_corpus_says_the_evidence_is_current(self, draft, capsys):
        _seed_ledger(["a_paper_2024"])
        dossier.init(draft, "survey")
        assert dossier_cli.main(["status", str(draft)]) == 0
        assert "unchanged -- the dossier's evidence is current" in capsys.readouterr().out

    def test_a_moved_corpus_names_what_was_never_considered(self, draft, capsys):
        _seed_ledger(["a_paper_2024"])
        dossier.init(draft, "survey")
        _seed_ledger(["b_paper_2025", "c_paper_2025"])
        assert dossier_cli.main(["status", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "CHANGED (+2 citekeys)" in out
        assert "b_paper_2025" in out
        assert "Drift is not itself a reason to redraft" in out

    def test_the_never_considered_list_is_capped_with_a_visible_remainder(self, draft, capsys):
        _seed_ledger(["a_paper_2024"])
        dossier.init(draft, "survey")
        _seed_ledger([f"new_{n}_paper_2025" for n in range(12)])
        dossier_cli.main(["status", str(draft)])
        assert "... and 3 more" in capsys.readouterr().out


class TestSectionsCLIOutput:
    def test_a_draft_with_no_headings_says_so_and_exits_zero(self, isolated_config, capsys):
        config.DRAFTS_DIR.mkdir(parents=True)
        flat = config.DRAFTS_DIR / "prose.md"
        flat.write_text("just prose\nover two lines\n")
        assert dossier_cli.main(["sections", str(flat)]) == 0
        assert "No headings in" in capsys.readouterr().out


class TestRestoreCLIOutput:
    def test_a_corpus_that_only_shrank_reports_drift_with_nothing_to_look_at(self, draft, capsys):
        _seed_ledger(["a_paper_2024", "b_paper_2024"])
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "evidence.md").write_text(
            "# Kept evidence\n\n## `a_paper_2024`\n\nkept.\n\n## `b_paper_2024`\n\nkept.\n"
        )
        from chitragupta.core.corpus import ledger

        con = ledger.connect()
        con.execute("DELETE FROM items WHERE citekey = 'b_paper_2024'")
        con.commit()
        con.close()

        assert dossier_cli.main(["status", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "CHANGED (-1 citekeys)" in out
        assert "appear nowhere in this dossier" not in out

    def test_an_archive_that_is_not_a_tarball_is_refused_without_a_traceback(
        self, isolated_config, tmp_path, capsys
    ):
        junk = tmp_path / "not-really.tar.gz"
        junk.write_bytes(b"this is not a gzip stream")
        assert dossier_cli.main(["restore", str(junk)]) == 1
        assert "[error]" in capsys.readouterr().err

    def test_an_unsafe_member_is_refused_without_a_traceback(
        self, isolated_config, tmp_path, capsys
    ):
        archive = tmp_path / "hostile.tar.gz"
        payload = tmp_path / "payload.md"
        payload.write_text("x", encoding="utf-8")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(payload, arcname="../escaped.md")
        assert dossier_cli.main(["restore", str(archive)]) == 1
        assert "escapes the extraction directory" in capsys.readouterr().err

    def test_a_directory_member_is_carried_but_not_counted_as_a_file(
        self, isolated_config, tmp_path, capsys
    ):
        archive = tmp_path / "with-dir.tar.gz"
        staging = tmp_path / "drafts"
        staging.mkdir()
        (staging / "one.md").write_text("# one\n", encoding="utf-8")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(staging, arcname="drafts")
        assert dossier_cli.main(["restore", str(archive)]) == 0
        out = capsys.readouterr().out
        assert "1 new file(s)" in out
        assert "Dry run" in out

    def test_the_overwrite_list_is_capped_with_a_visible_remainder(
        self, isolated_config, tmp_path, capsys
    ):
        config.DRAFTS_DIR.mkdir(parents=True)
        for n in range(12):
            (config.DRAFTS_DIR / f"draft{n}.md").write_text(f"# {n}\n", encoding="utf-8")
        archive = tmp_path / "all.tar.gz"
        _archive.export([], archive)
        assert dossier_cli.main(["restore", str(archive)]) == 0
        out = capsys.readouterr().out
        assert "12 existing file(s) would be OVERWRITTEN" in out
        assert "... and 2 more" in out


class TestBriefCli:
    def test_prints_the_blocks_for_the_citekeys_asked_for(self, draft, capsys):
        _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert dossier_cli.main(["brief", str(draft), "ferko_architecting_2022"]) == 0
        out = capsys.readouterr().out
        assert "service layer" in out
        assert "composition rule" not in out

    def test_check_reports_the_count_without_the_bodies(self, draft, capsys):
        _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert dossier_cli.main(["brief", str(draft), "ferko_architecting_2022", "--check"]) == 0
        captured = capsys.readouterr()
        assert "1 of 1" in captured.err
        assert "service layer" not in captured.out + captured.err

    def test_the_dossier_directory_works_as_well_as_the_draft_path(self, draft, capsys):
        target = _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert dossier_cli.main(["brief", str(target), "ferko_architecting_2022"]) == 0
        assert "service layer" in capsys.readouterr().out

    def test_a_section_is_resolved_and_named_in_the_header(self, draft, capsys):
        _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows=("| 2. Failure modes | `ferko_architecting_2022` |\n"),
        )
        assert dossier_cli.main(["brief", str(draft), "--section", "failure modes"]) == 0
        captured = capsys.readouterr()
        assert "2. Failure modes" in captured.err, "the header names the row it matched"
        assert "service layer" in captured.out, "stdout carries only the evidence"

    def test_an_unknown_section_exits_nonzero_and_lists_the_known_ones(self, draft, capsys):
        _fill_dossier(
            draft,
            evidence=_TWO_BLOCKS,
            sections_rows=("| 2. Failure modes | `ferko_architecting_2022` |\n"),
        )
        assert dossier_cli.main(["brief", str(draft), "--section", "adoption"]) == 1
        err = capsys.readouterr().err
        assert "2. Failure modes" in err

    def test_an_unknown_section_with_no_plan_at_all_says_so(self, draft, capsys):
        _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert dossier_cli.main(["brief", str(draft), "--section", "adoption"]) == 1
        assert "sections.md" in capsys.readouterr().err

    def test_nothing_transcribed_exits_nonzero_and_names_the_cause(self, draft, capsys):
        _fill_dossier(draft)
        assert dossier_cli.main(["brief", str(draft), "ferko_architecting_2022"]) == 1
        err = capsys.readouterr().err
        assert "ferko_architecting_2022" in err
        assert "evidence.md" in err

    def test_a_partial_result_still_prints_what_it_has_and_warns(self, draft, capsys):
        _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert (
            dossier_cli.main(["brief", str(draft), "ferko_architecting_2022", "never_seen_2020"])
            == 0
        )
        captured = capsys.readouterr()
        assert "service layer" in captured.out
        assert "never_seen_2020" in captured.err

    def test_no_selector_at_all_is_an_error_rather_than_the_whole_file(self, draft, capsys):
        _fill_dossier(draft, evidence=_TWO_BLOCKS)
        assert dossier_cli.main(["brief", str(draft)]) == 1
        assert "--section" in capsys.readouterr().err

    def test_no_dossier_at_all_points_at_init(self, draft, capsys):
        assert dossier_cli.main(["brief", str(draft), "a_b_2024"]) == 1
        assert "init" in capsys.readouterr().err

    def test_a_planned_section_with_no_evidence_assigned_says_which_gap(self, draft, capsys):
        _fill_dossier(draft, evidence=_TWO_BLOCKS, sections_rows="| 4. Open questions |  |\n")
        assert dossier_cli.main(["brief", str(draft), "--section", "Open questions"]) == 1
        assert "planned but has no citekeys" in capsys.readouterr().err

    def test_a_mistyped_dossier_path_gets_the_mirroring_rule_not_init(
        self, isolated_config, capsys
    ):
        config.DRAFTS_DIR.mkdir(parents=True)
        assert dossier_cli.main(["brief", "content/dossiers/nope", "a_b_2024"]) == 1
        err = capsys.readouterr().err
        assert "is not under" in err
        assert "init" not in err


class TestSectionsCitekeysCli:
    def test_it_prints_the_table(self, draft, capsys):
        draft.write_text(ATTRIBUTED_DRAFT)
        assert dossier_cli.main(["sections", str(draft), "--citekeys"]) == 0
        out = capsys.readouterr()
        assert "| 1. Background | `a_one_2024`, `b_two_2024` |" in out.out
        assert "early_2020" in out.err, "an unattributed key must be said out loud"

    def test_write_fills_in_the_dossiers_own_file(self, draft, capsys):
        draft.write_text(ATTRIBUTED_DRAFT)
        dossier.init(draft, "survey")
        assert dossier_cli.main(["sections", str(draft), "--citekeys", "--write"]) == 0
        written = (dossier.dossier_dir(draft) / "sections.md").read_text()
        assert "| 2. Results | `c_three_2022` |" in written
        assert "sections.md" in capsys.readouterr().out

    def test_a_draft_citing_only_inside_sections_says_nothing_on_stderr(self, draft, capsys):
        draft.write_text("## 1. First\n\nA claim [@a_one_2024].\n")
        assert dossier_cli.main(["sections", str(draft), "--citekeys"]) == 0
        assert capsys.readouterr().err == ""

    def test_write_without_a_dossier_is_refused(self, draft, capsys):
        draft.write_text(ATTRIBUTED_DRAFT)
        assert dossier_cli.main(["sections", str(draft), "--citekeys", "--write"]) == 1
        assert "init" in capsys.readouterr().err

    def test_write_needs_citekeys(self, draft, capsys):
        assert dossier_cli.main(["sections", str(draft), "--write"]) == 1
        assert "--citekeys" in capsys.readouterr().err

    def test_a_draft_with_no_headings_is_an_error(self, draft, capsys):
        draft.write_text("Just prose.\n")
        assert dossier_cli.main(["sections", str(draft), "--citekeys"]) == 1
        assert "No headings" in capsys.readouterr().err


class TestCheckEvidenceCommand:
    def test_flags_a_reworded_quote_without_printing_a_score_by_default(self, draft, capsys):
        _fill_dossier(draft, evidence=_REWORDED_BLOCK)
        assert dossier_cli.main(["check-evidence", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "talasila_realising_2024" in out
        assert "%" not in out, "no score by default -- nothing to optimise against (R3)"

    def test_the_score_flag_prints_the_number(self, draft, capsys):
        _fill_dossier(draft, evidence=_REWORDED_BLOCK)
        assert dossier_cli.main(["check-evidence", str(draft), "--score"]) == 0
        assert "%" in capsys.readouterr().out

    def test_a_clean_dossier_says_so(self, draft, capsys):
        _fill_dossier(draft, evidence=_RESTATED_BLOCK)
        assert dossier_cli.main(["check-evidence", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "ferko_architecting_2022" not in out
        assert "reworded" in out

    def test_missing_dossier_is_refused_not_crashed(self, draft, capsys):
        assert dossier_cli.main(["check-evidence", str(draft)]) == 1
        assert "init" in capsys.readouterr().out


class TestSeveralQuotes:
    def test_check_evidence_names_which_quote_was_reworded(self, draft, capsys):
        _fill_dossier(draft, evidence=_REWORDED_BLOCK + "- quote: a second unrelated sentence\n")
        assert dossier_cli.main(["check-evidence", str(draft), "--score"]) == 0
        out = capsys.readouterr().out
        assert "reads like quote 1 of 2 with its words moved" in out
        assert "overlap with quote 1 of 2" in out

    def test_check_evidence_warns_on_a_repeated_claim_and_says_nothing_clean(self, draft, capsys):
        _fill_dossier(draft, evidence=_RESTATED_BLOCK + "- claim: a second claim\n")
        assert dossier_cli.main(["check-evidence", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "[warn] ferko_architecting_2022: 2 claim: lines -- only the first is read." in out
        assert "No claim: reads like" not in out


class TestStampCLI:
    def test_stamps_and_status_then_reports_unchanged(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["stamp", str(draft)]) == 0
        assert "stamped" in capsys.readouterr().out
        dossier_cli.main(["status", str(draft)])
        assert "unchanged since last stamp" in capsys.readouterr().out

    def test_missing_dossier_is_refused_not_crashed(self, draft, capsys):
        assert dossier_cli.main(["stamp", str(draft)]) == 1
        assert "init" in capsys.readouterr().out

    def test_a_missing_draft_is_reported_distinctly_from_a_missing_dossier(self, draft, capsys):
        dossier.init(draft, "survey")
        draft.unlink()
        assert dossier_cli.main(["stamp", str(draft)]) == 1
        out = capsys.readouterr().out
        assert "No such draft" in out
        assert "init" not in out


class TestInit:
    def test_digest_is_a_genre_init_records(self, isolated_config):
        draft = config.DRAFTS_DIR / "t" / "notes.md"
        draft.parent.mkdir(parents=True)
        draft.write_text("x\n", encoding="utf-8")
        assert "digest" in dossier.GENRES
        assert dossier_cli.main(["init", str(draft), "--genre", "digest"]) == 0
        scope = (dossier.dossier_dir(draft) / "scope.md").read_text(encoding="utf-8")
        assert "- genre: digest" in scope


class TestInitCLI:
    def test_a_second_init_says_the_dossier_is_already_complete(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["init", str(draft), "--genre", "survey"]) == 0
        assert "already complete" in capsys.readouterr().out

    def test_with_a_ledger_present_it_does_not_warn_about_drift_checks(self, draft, capsys):
        _seed_ledger(["talasila_composable_2025"])
        assert dossier_cli.main(["init", str(draft), "--genre", "survey"]) == 0
        out = capsys.readouterr().out
        assert "created scope.md" in out
        assert "No ledger" not in out

    def test_outline_flag_creates_outline_md(self, draft, capsys):
        assert dossier_cli.main(["init", str(draft), "--genre", "survey", "--outline"]) == 0
        assert "created outline.md" in capsys.readouterr().out
        assert (dossier.dossier_dir(draft) / "outline.md").is_file()

    def test_without_outline_flag_no_outline_md(self, draft, capsys):
        assert dossier_cli.main(["init", str(draft), "--genre", "survey"]) == 0
        assert "outline.md" not in capsys.readouterr().out


class TestListCLIOutput:
    def test_it_names_every_dossier_and_flags_an_orphan(self, draft, capsys):
        dossier.init(draft, "survey")
        orphan = config.DRAFTS_DIR / "gone.md"
        orphan.write_text("# x\n", encoding="utf-8")
        dossier.init(orphan, "survey")
        orphan.unlink()
        assert dossier_cli.main(["list"]) == 0
        out = capsys.readouterr().out
        assert "dt-for-engineers/survey" in out
        assert "gone   (draft missing)" in out
        assert "2 dossier(s) under" in out


class TestPruneCli:
    def test_the_dry_run_says_so_and_exits_zero(self, draft, capsys):
        prune_fixture(draft)
        assert dossier_cli.main(["prune", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "cut_2023" in out and "would remove" in out
        assert "--apply" in out, "a dry run has to say how to make it real"

    def test_apply_reports_removed(self, draft, capsys):
        prune_fixture(draft)
        assert dossier_cli.main(["prune", str(draft), "--apply"]) == 0
        assert "removed" in capsys.readouterr().out

    def test_nothing_to_prune_is_a_clean_exit(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["prune", str(draft)]) == 0
        assert "nothing" in capsys.readouterr().out.lower()

    def test_a_refused_citekey_exits_one(self, draft, capsys):
        prune_fixture(draft)
        assert dossier_cli.main(["prune", str(draft), "--citekey", "kept_2024"]) == 1
        assert "still cited" in capsys.readouterr().out

    def test_a_missing_draft_is_refused(self, draft, capsys):
        assert dossier_cli.main(["prune", "content/drafts/nope.md"]) == 1
        assert "No such draft" in capsys.readouterr().out


class TestInitFigureConventions:
    def test_the_flag_writes_the_switch(self, drafts_survey, capsys):
        argv = ["init", str(drafts_survey), "--genre", "survey", "--figure-conventions"]
        assert dossier_cli.main(argv) == 0
        assert "figure-conventions.md" in capsys.readouterr().out
        assert (dossier.dossier_dir(drafts_survey) / "figure-conventions.md").is_file()

    def test_a_tutorial_is_refused(self, drafts_survey, capsys):
        argv = ["init", str(drafts_survey), "--genre", "tutorial", "--figure-conventions"]
        assert dossier_cli.main(argv) == 1
        assert "survey, thesis-chapter and textbook-chapter" in capsys.readouterr().err


@pytest.mark.parametrize(("performed", "said"), [(True, "joined"), (False, "would be joined")])
def test_restore_says_which_journals_it_joins(performed, said):
    payload = {
        "archive": "b.tar.gz",
        "content_dir": "content",
        "performed": performed,
        "new": [],
        "overwrite": [],
        "joined": ["content/dossiers/a/authorship/journal/ana.jsonl"],
        "tokens_add": 0,
        "tokens_present": 0,
    }

    line = f"  1 authorship journal(s) {said}, keeping every line here\n"
    assert line in render_restore(payload)


def _refused(capsys, args, message, code):
    assert dossier_cli.main(["declare-author", *args]) == code
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("[error] ") and message in err

    assert dossier_cli.main(["declare-author", *args, "--json"]) == code
    printed = capsys.readouterr()
    document = json.loads(printed.out)
    assert document["verb"] == "draft dossier declare-author"
    assert document["refusal"]["exit_code"] == code
    assert message in document["refusal"]["message"]
    assert printed.err == err


class TestDeclareAuthor:
    @pytest.fixture
    def old(self, draft):
        dossier.init(draft, "survey")
        for text, label in (("one two three four\n", "a"), ("five six seven\n", "b")):
            draft.write_text(text, encoding="utf-8")
            dossier._versions.take(draft, trigger="manual", label=label, with_dossier=True)
        return draft

    def test_text_names_the_units_and_the_snapshot(self, old, capsys):
        draft = old
        capsys.readouterr()
        argv = ["declare-author", str(draft), "--author", "agents", "--at", "001"]
        assert dossier_cli.main(argv) == 0
        assert capsys.readouterr().out == (
            f"Declared agents the author of 1 step of {dossier.draft_relpath(draft)}, "
            "up to snapshot 001-a. No word of the present text changes author.\n"
        )

    def test_text_without_at_names_the_units(self, draft, capsys):
        dossier.init(draft, "survey")
        draft.write_text("one two three four\n", encoding="utf-8")
        person_step(draft)
        capsys.readouterr()
        assert dossier_cli.main(["declare-author", str(draft), "--author", "agents"]) == 0
        assert capsys.readouterr().out == (
            f"Declared agents the author of 4 units of {dossier.draft_relpath(draft)}.\n"
        )

    @pytest.mark.parametrize(
        "text, flags, units, snapshot",
        [
            ("five six seven\n", ["--at", "1"], 0, "001-a"),
            ("eight nine ten eleven twelve\n", ["--unrecorded"], 5, None),
        ],
    )
    def test_the_command_reproduces_every_flag(self, old, capsys, text, flags, units, snapshot):
        old.write_text(text, encoding="utf-8")
        capsys.readouterr()
        argv = ["declare-author", str(old), "--author", "ben", *flags, "--json"]
        assert dossier_cli.main(argv) == 0
        document = json.loads(capsys.readouterr().out)
        assert document["command"] == (
            f"python -m chitragupta.draft dossier declare-author {shlex.quote(str(old))} "
            f"--author ben {' '.join(flags)} --json"
        )
        assert document["author"] == "ben"
        assert (document["units"], document["snapshot"]) == (units, snapshot)

    def test_author_is_required(self, old, capsys):
        with pytest.raises(SystemExit):
            dossier_cli.main(["declare-author", str(old)])
        assert "--author" in capsys.readouterr().err

    @pytest.mark.parametrize(
        "args, message, code",
        [
            (["--author", "agents", "--at", "9"], "has no version", 1),
            (["--author", "Ben!"], "must be `agents`", 2),
            (["--author", "ben", "--at", "1", "--unrecorded"], "cannot be used together", 2),
        ],
    )
    def test_a_refusal_is_a_sentence_not_a_traceback(self, old, capsys, args, message, code):
        capsys.readouterr()
        _refused(capsys, [str(old), *args], message, code)

    def test_a_missing_draft_is_refused(self, isolated_config, capsys):
        _refused(capsys, ["nowhere.md", "--author", "agents"], "No such draft", 1)

    def test_a_draft_outside_the_project_is_refused(self, isolated_config, capsys, tmp_path):
        outside = tmp_path / "elsewhere.md"
        outside.write_text("one two\n", encoding="utf-8")
        _refused(capsys, [str(outside), "--author", "agents"], "is not under", 1)

    def test_a_journal_that_cannot_be_read_is_refused(self, old, capsys):
        path = _files.journal_path(old)
        first, *rest = path.read_text(encoding="utf-8").splitlines()
        newer = json.dumps(json.loads(first) | {"v": 99})
        path.write_text("\n".join([newer, *rest]) + "\n", encoding="utf-8")
        capsys.readouterr()
        _refused(capsys, [str(old), "--author", "agents"], "newer version", 1)

    def test_one_unit_is_singular(self):
        payload = {"draft": "d.md", "author": "ben", "snapshot": None, "units": 1, "steps": 1}
        assert render_declare_author(payload) == "Declared ben the author of 1 unit of d.md.\n"
