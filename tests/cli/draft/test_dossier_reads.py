import json
import shlex

import pytest

from chitragupta.cli.draft import _dossier_reads
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
from chitragupta.core import acronyms
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _upkeep, _versions
from chitragupta.core.draft.dossier._scope_fill import fill_scope
from chitragupta.core.refusals import NotFound
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.cli.draft.test_retrieve import merged
from tests.conftest import (
    REWORDED_BLOCK,
    TWO_BLOCKS,
    fill_dossier,
    seed_ledger_citekeys,
    write_glossary,
)


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


def _filled(draft):
    target = fill_dossier(
        draft,
        evidence=TWO_BLOCKS + "\n" + REWORDED_BLOCK,
        sections_rows="| 1. First | `ferko_architecting_2022`, `gone_paper_2020` |\n| 2. Second | |\n",
    )
    (target / "outline.md").write_text(
        "## 1. First\n\nbrief: b\n\nclaim: c\n\nqueries:\n- digital twin\n", encoding="utf-8"
    )
    return target


ARGVS = {
    "status": [
        ["status", "{d}"],
        ["status", "--all"],
        ["status", "{d}", "--json"],
        ["status", "{d}", "--steps"],
        ["status", "{d}", "--steps", "--json"],
    ],
    "versions": [["versions", "{d}"], ["versions", "{d}", "--json"]],
    "backups": [["backups", "{d}"], ["backups"], ["backups", "--json"]],
    "sections": [["sections", "{d}"], ["sections", "{d}", "--citekeys"]],
    "outline": [["outline", "{d}"], ["outline", "{d}", "--check"]],
    "brief": [["brief", "{d}", "--section", "First"], ["brief", "{d}", "x_2024", "--check"]],
    "acronyms-suggest": [["acronyms-suggest", "{d}"]],
    "check-evidence": [["check-evidence", "{d}"], ["check-evidence", "{d}", "--score"]],
    "upkeep": [["upkeep", "{d}"], ["upkeep", "{d}", "--job", "acronyms"]],
}


def _payload(argv):
    args = dossier_cli.build_parser().parse_args(argv)
    return args.command, _dossier_reads.ARGS[args.command](args)


@pytest.fixture
def filled(draft, monkeypatch):
    monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
    _filled(draft)
    write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
    _versions.take(draft, trigger="manual", label="sent")
    return draft


def _argvs():
    return [argv for argvs in ARGVS.values() for argv in argvs]


class TestRendersFromItsPayload:
    @pytest.mark.parametrize("argv", _argvs(), ids=" ".join)
    def test_render_text_reads_the_payload_alone(self, filled, argv, tmp_path, monkeypatch):
        command, payload = _payload([a.format(d=filled) for a in argv])
        assert_renders_from_its_payload(
            _dossier_reads.RENDERS[command], payload, tmp_path, monkeypatch
        )

    def test_a_snapshot_renders_from_its_payload(self, draft, tmp_path, monkeypatch):
        command, payload = _payload(["snapshot", str(draft), "--label", "sent"])
        assert_renders_from_its_payload(
            _dossier_reads.RENDERS[command], payload, tmp_path, monkeypatch
        )

    @pytest.mark.parametrize(
        "argv", [["status", "{d}"], ["status", "--all"], ["status", "{d}", "--steps"]], ids=" ".join
    )
    def test_no_dossier_renders_from_its_payload(self, draft, argv, tmp_path, monkeypatch):
        command, payload = _payload([a.format(d=draft) for a in argv])
        assert_renders_from_its_payload(
            _dossier_reads.RENDERS[command], payload, tmp_path, monkeypatch
        )

    def test_a_drifted_status_renders_from_its_payload(self, filled, tmp_path, monkeypatch):
        seed_ledger_citekeys(["ferko_architecting_2022"])
        dossier.init(filled, "survey")
        scope = dossier.dossier_dir(filled) / "scope.md"
        scope.write_text(
            scope.read_text(encoding="utf-8") + "- corpus: 3 citekeys, digest `abc`\n",
            encoding="utf-8",
        )
        for argv in (["status", str(filled)], ["status", "--all"]):
            command, payload = _payload(argv)
            (tmp_path / argv[-1][-4:]).mkdir()
            assert_renders_from_its_payload(
                _dossier_reads.RENDERS[command], payload, tmp_path / argv[-1][-4:], monkeypatch
            )


class TestStdoutIsWhatThePayloadRenders:
    @pytest.mark.parametrize("argv", [a for a in _argvs() if "--json" not in a], ids=" ".join)
    def test_main_writes_the_rendered_payload(self, filled, argv, capsys):
        argv = [a.format(d=filled) for a in argv]
        command, payload = _payload(argv)
        capsys.readouterr()
        dossier_cli.main(argv)
        assert capsys.readouterr().out == _dossier_reads.RENDERS[command](payload)

    def test_json_prints_the_payload_less_what_is_not_yet_printed(self, filled, capsys):
        command, payload = _payload(["status", str(filled), "--json"])
        capsys.readouterr()
        assert dossier_cli.main(["status", str(filled), "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert list(document) == ["verb", "command", "version", "dossiers", "notes"]
        assert document == {key: payload[key] for key in document}

    def test_json_entry_is_the_drift_then_the_status_fields(self, filled, capsys):
        assert dossier_cli.main(["status", str(filled), "--json"]) == 0
        (entry,) = json.loads(capsys.readouterr().out)["dossiers"]
        drift = dossier.drift(dossier.dossier_dir(filled)).as_dict()
        assert list(entry)[: len(drift)] == list(drift)
        assert list(entry)[len(drift) :] == [
            "sections",
            "files",
            "versions",
            "retrieval_calls",
            "retrieval_chars",
            "revisions",
            "outline",
            "fingerprint",
            "picks",
            "unfinished_carries",
            "stage",
            "heading_mismatches",
        ]

    def test_versions_json_holds_the_snapshots_under_dossier_versions(self, filled, capsys):
        assert dossier_cli.main(["versions", str(filled), "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "dossier_versions",
            "notes",
        ]
        (entry,) = document["dossier_versions"]
        assert entry["label"] == "sent"


def _command(*words):
    return shlex.join(["python", "-m", "chitragupta.draft", "dossier", *words, "--json"])


class TestJson:
    def test_sections_text_is_rendered_from_its_document(self, filled, capsys):
        bare = assert_same_dict("draft dossier sections", [str(filled)], capsys)
        cited = assert_same_dict("draft dossier sections", [str(filled), "--citekeys"], capsys)
        assert list(bare) == [
            "verb",
            "command",
            "version",
            "draft",
            "citekeys",
            "sections",
            "table",
            "written",
            "unattributed",
            "recorded",
            "notes",
        ]
        assert bare["command"] == _command("sections", str(filled))
        assert cited["command"] == _command("sections", str(filled), "--citekeys")
        assert cited["table"] is not None

    def test_outline_text_is_rendered_from_its_document(self, filled, capsys):
        shown = assert_same_dict("draft dossier outline", [str(filled)], capsys)
        checked = assert_same_dict("draft dossier outline", [str(filled), "--check"], capsys)
        assert list(shown) == [
            "verb",
            "command",
            "version",
            "outline",
            "check",
            "sections",
            "problems",
            "notes",
        ]
        assert checked["command"] == _command("outline", str(filled), "--check")

    def test_brief_text_is_rendered_from_its_document(self, filled, capsys):
        argv = [str(filled), "--section", "First"]
        section = assert_same_dict("draft dossier brief", argv, capsys)
        argv = [str(filled), "ferko_architecting_2022", "--check"]
        checked = assert_same_dict("draft dossier brief", argv, capsys)
        assert list(section) == [
            "verb",
            "command",
            "version",
            "dossier",
            "section",
            "evidence",
            "check",
            "blocks",
            "missing",
            "notes",
        ]
        assert section["command"] == _command("brief", str(filled), "--section", "First")
        assert checked["command"] == _command("brief", *argv)

    def test_a_brief_that_resolved_nothing_prints_its_document_and_exits_1(self, filled, capsys):
        assert dossier_cli.main(["brief", str(filled), "x_2024", "--json"]) == 1
        document = json.loads(capsys.readouterr().out)
        assert (document["blocks"], document["missing"]) == ([], ["x_2024"])

    def test_acronyms_suggest_text_is_rendered_from_its_document(self, filled, capsys):
        document = assert_same_dict("draft dossier acronyms-suggest", [str(filled)], capsys)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "apply",
            "path",
            "acronyms",
            "refused",
            "said",
            "notes",
        ]
        assert document["command"] == _command("acronyms-suggest", str(filled))
        assert document["acronyms"] == {"DTaaS": "Digital Twin as a Service."}

    def test_upkeep_text_is_rendered_from_its_document(self, filled, capsys):
        document = assert_same_dict("draft dossier upkeep", [str(filled)], capsys)
        assert [job["job"] for job in document["jobs"]] == list(_upkeep.JOBS)

    def test_upkeep_lists_what_one_job_found_and_why_it_cannot_be_written(
        self, filled, capsys, monkeypatch
    ):
        monkeypatch.setattr(config, "ACRONYMS_PATH", config.ACRONYMS_DEFAULT_PATH)
        argv = [str(filled), "--job", "acronyms"]
        assert_same_dict("draft dossier upkeep", argv, capsys)
        dossier_cli.main(["upkeep", *argv])
        assert capsys.readouterr().out == (
            "  acronyms  1 acronym is not in your vocabulary yet.\n"
            "      DTaaS: Digital Twin as a Service.\n"
            "      [style].acronyms is not set in config.toml, so you have no acronyms file to "
            "add to.\n"
        )

    def test_check_evidence_text_is_rendered_from_its_document(self, filled, capsys):
        argv = [str(filled), "--score"]
        document = assert_same_dict("draft dossier check-evidence", argv, capsys)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "score",
            "duplicates",
            "repeated",
            "findings",
            "notes",
        ]
        assert document["command"] == _command("check-evidence", *argv)
        assert document["findings"]

    def test_list_text_is_rendered_from_its_document(self, filled, capsys):
        document = assert_same_dict("draft dossier list", [], capsys)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "dossiers_dir",
            "relpath",
            "dossiers",
            "notes",
        ]
        assert document["command"] == _command("list")
        assert [entry["draft_missing"] for entry in document["dossiers"]] == [False]
        assert [entry["draft"] for entry in document["dossiers"]] == [dossier.draft_relpath(filled)]

    @pytest.mark.parametrize(
        "argv, reason",
        [
            (["sections", "nowhere.md"], "not_found"),
            (["sections", "{d}", "--write"], "usage"),
            (["sections", "{d}", "--citekeys", "--write"], "not_found"),
            (["outline", "{d}"], "not_found"),
            (["brief", "{d}"], "usage"),
            (["brief", "{d}", "--section", "First"], "not_found"),
            (["check-evidence", "{d}"], "not_found"),
        ],
    )
    def test_a_refusal_is_one_document_and_its_sentence_on_stderr(
        self, draft, argv, reason, capsys
    ):
        argv = [a.format(d=draft) for a in argv]
        text_code = dossier_cli.main(argv)
        text = capsys.readouterr()
        assert dossier_cli.main([*argv, "--json"]) == text_code == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, f"draft dossier {argv[0]}", reason, 1)
        assert document["command"] == _command(*argv)
        assert captured.err == text.out + text.err


class TestTheExitCode:
    def test_status_exits_1_without_a_dossier_in_both_modes(self, draft, capsys):
        assert dossier_cli.main(["status", str(draft)]) == 1
        capsys.readouterr()
        assert dossier_cli.main(["status", str(draft), "--json"]) == 1
        (entry,) = json.loads(capsys.readouterr().out)["dossiers"]
        assert entry["recorded"] is None

    def test_brief_exits_1_when_nothing_resolved(self, filled):
        assert dossier_cli.main(["brief", str(filled), "x_2024"]) == 1
        assert dossier_cli.main(["brief", str(filled), "ferko_architecting_2022"]) == 0


class TestMergedStreams:
    def test_brief_heads_on_stderr_then_blocks_then_the_warning(self, filled, monkeypatch):
        stream = merged(monkeypatch)
        assert dossier_cli.main(["brief", str(filled), "--section", "First"]) == 0
        text = stream.getvalue()
        assert text.index("# Kept evidence:") < text.index("#   1 of 2 citekey(s)")
        assert text.index("#   1 of 2") < text.index("## `ferko_architecting_2022`")
        assert text.index("## `ferko_architecting_2022`") < text.index("[warn] 1 citekey(s)")
        assert text.rstrip().endswith("are misspelled here.")

    def test_outline_prints_its_sections_before_the_count(self, filled, monkeypatch):
        stream = merged(monkeypatch)
        assert dossier_cli.main(["outline", str(filled)]) == 0
        lines = stream.getvalue().splitlines()
        assert lines[0] == "## 1. First"
        assert lines[-1].startswith("1 section(s), 0 problem(s), ")

    def test_sections_prints_the_table_before_the_unattributed_note(self, draft, monkeypatch):
        stream = merged(monkeypatch)
        draft.write_text("Cited [@a_one_2024] first.\n\n## One\n\ntext\n", encoding="utf-8")
        assert dossier_cli.main(["sections", str(draft), "--citekeys"]) == 0
        text = stream.getvalue()
        assert text.index("| One |") < text.index("Cited before the first heading")


class TestRefusals:
    @pytest.mark.parametrize(
        "argv, code, stream, first",
        [
            (["status"], 2, "err", "[error] Give a draft path, or --all for every dossier."),
            (
                ["snapshot", "nowhere.md", "--label", "x"],
                1,
                "err",
                "[error] No such draft: nowhere.md",
            ),
            (["sections", "nowhere.md"], 1, "err", "No such draft: nowhere.md"),
            (["brief", "{d}"], 1, "err", "Name at least one citekey, or a section with --section."),
            (["check-evidence", "{d}"], 1, "out", "No dossier at "),
            (["outline", "{d}"], 1, "err", "No outline.md in "),
        ],
    )
    def test_each_refusal_keeps_its_stream_and_code(self, draft, capsys, argv, code, stream, first):
        assert dossier_cli.main([a.format(d=draft) for a in argv]) == code
        captured = capsys.readouterr()
        shown = captured.out if stream == "out" else captured.err
        assert shown.startswith(first)
        assert (captured.err if stream == "out" else captured.out) == ""

    def test_a_draft_outside_drafts_prints_as_the_dispatcher_did(
        self, tmp_path, isolated_config, capsys
    ):
        stray = tmp_path / "stray.md"
        stray.write_text("# x\n", encoding="utf-8")
        assert dossier_cli.main(["outline", str(stray)]) == 1
        assert capsys.readouterr().err.startswith("[error] ")

    def test_a_refusal_the_command_does_not_raise_escapes(self, draft, monkeypatch):
        def refused(_args):
            raise NotFound("not status's")

        monkeypatch.setitem(_dossier_reads.ARGS, "status", refused)
        with pytest.raises(NotFound):
            dossier_cli.main(["status", str(draft)])


def test_every_split_read_builds_and_renders():
    assert set(_dossier_reads.BUILDS) == set(_dossier_reads.RENDERS) == set(_dossier_reads.ARGS)
    assert dossier_cli.BUILDS.items() >= _dossier_reads.BUILDS.items()


class TestStepsText:
    def test_the_checklist_is_a_line_per_stage_and_per_task(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["status", str(draft), "--steps"]) == 0
        lines = capsys.readouterr().out.splitlines()
        assert lines[0] == f"Steps: {dossier.draft_relpath(draft)} (survey)"
        assert lines[1] == "Next: describe what this draft is about."
        assert lines[2] == "[>] 1. Scope, current"
        assert lines[3] == "    [x] Open the dossier -- scope.md is present."
        assert lines[4] == "        runs: draft dossier init"
        assert "[-] 3. Outline, not used" in lines
        assert "    [~] Cluster, and note disagreements -- Not recorded by any file." in lines
        assert "[ ] 6. Output, pending" in lines

    def test_a_done_stage_and_an_unknown_gate_have_their_marks(self, draft, capsys):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "DT fidelity", 5, 1, 10)
        (dossier.dossier_dir(draft) / "evidence.md").write_text(REWORDED_BLOCK, encoding="utf-8")
        dossier_cli.main(["status", str(draft), "--steps"])
        out = capsys.readouterr().out
        assert "[x] 2. Evidence, done\n" in out
        assert "    [?] Gate -- " in out

    def test_a_filled_unrun_stage_is_marked_filled_in(self, draft, capsys):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## Background\n\nbrief: text\n", encoding="utf-8"
        )
        dossier_cli.main(["status", str(draft), "--steps"])
        out = capsys.readouterr().out
        assert "[/] 3. Outline, pending, filled in, not run yet\n" in out
        assert "[>] 1. Scope, current\n" in out

    def test_a_filled_current_stage_is_marked_filled_in(self, draft, capsys):
        dossier.init(draft, "survey")
        fill_scope(draft, {"reader": "An engineer new to twins."})
        dossier_cli.main(["status", str(draft), "--steps"])
        out = capsys.readouterr().out
        assert "[/] 1. Scope, current, filled in, not run yet\n" in out

    def test_a_filled_done_stage_keeps_its_tick(self, draft, capsys):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## 1. First\n\nbrief: text\n", encoding="utf-8"
        )
        dossier_cli.main(["status", str(draft), "--steps"])
        assert "[x] 3. Outline, done\n" in capsys.readouterr().out

    def test_an_unknown_genre_prints_the_reason(self, draft, capsys):
        dossier.init(draft, "research-paper")
        dossier_cli.main(["status", str(draft), "--steps"])
        out = capsys.readouterr().out.splitlines()
        assert out == [
            f"Steps: {dossier.draft_relpath(draft)} (research-paper)",
            "The research-paper genre has no writer skill, so it has no steps to show.",
        ]

    def test_steps_with_all_is_refused(self, draft, capsys):
        assert dossier_cli.main(["status", "--all", "--steps"]) == 2
        assert "--steps reads one draft" in capsys.readouterr().err
