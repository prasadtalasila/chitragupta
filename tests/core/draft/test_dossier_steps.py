import json
import os
import shutil
import time

import pytest

from chitragupta.core import config, events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.dossier.known_words import mark_known
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _steps, _steps_facts
from chitragupta.core.draft.dossier._draft_fingerprint import stamp
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier.scope_fill import fill_scope
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.review import report_path
from chitragupta.core.review.agenda._payload import AgendaItem
from chitragupta.core.draft.dossier._status_entries import AgendaItemEntry
from tests.conftest import REPO_ROOT, make_reference, parsed_text
from tests.kits.draft import REWORDED_BLOCK

PARSED_KEY = "talasila_realising_2024"
MISSING_KEY = "ferko_architecting_2022"


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


@pytest.fixture
def citable(ledger_con, tmp_path):
    pdf = tmp_path / "p.pdf"
    pdf.write_bytes(b"%PDF")
    ledger.upsert_reference(ledger_con, make_reference(citekey=PARSED_KEY, pdf_path=str(pdf)))
    ledger.mark_parsed(ledger_con, PARSED_KEY, parsed_text(PARSED_KEY, "text"))
    ledger_con.commit()
    return ledger_con


def states(entry, stage=None):
    stages = [s for s in entry["stages"] if stage in (None, s["id"])]
    return {task["id"]: task["state"] for s in stages for task in s["tasks"]}


def stage_states(entry):
    return {stage["id"]: stage["state"] for stage in entry["stages"]}


def entry_of(draft):
    return _steps.steps_entry(draft)


def stage(entry, stage_id):
    return next(s for s in entry["stages"] if s["id"] == stage_id)


def covered(entry):
    return next(t for t in stage(entry, "outline")["tasks"] if t["id"] == "covered")


def write_outline(draft, text):
    (dossier.dossier_dir(draft) / "outline.md").write_text(text, encoding="utf-8")


def touch(path, seconds):
    os.utime(path, (seconds, seconds))


class TestTaskRules:
    def test_no_dossier_leaves_every_recordable_task_pending(self, draft):
        entry = entry_of(draft)
        assert entry["known"] is False
        assert entry["genre"] is None
        assert entry["stages"] == []
        assert entry["current"] is None
        assert entry["reason"] == "No dossier for this draft."
        assert entry["dossier_missing"] is True
        assert entry["title"] == "A survey"
        assert entry["next"] is None

    def test_a_scope_with_no_genre_says_so(self, draft):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / "scope.md"
        scope.write_text(scope.read_text("utf-8").replace("- genre: survey", ""), "utf-8")
        entry = entry_of(draft)
        assert entry["reason"] == "scope.md records no genre, so this draft's steps are not known."
        assert entry["dossier_missing"] is False
        assert entry["next"] is None

    def test_a_new_dossier_needs_its_scope_first(self, draft):
        dossier.init(draft, "survey")
        assert entry_of(draft)["next"] == {
            "rule": "scope",
            "said": "describe what this draft is about.",
            "evidence": "scope.md lacks the reader or what it covers.",
        }

    def test_a_draft_no_ledger_can_check_is_told_to_sync(self, draft):
        dossier.init(draft, "survey")
        fill_scope(draft, {"reader": "An engineer.", "covers": "Twins."})
        assert entry_of(draft)["next"]["rule"] == "unchecked"

    def test_the_research_paper_has_no_table(self, draft):
        dossier.init(draft, "research-paper")
        entry = entry_of(draft)
        assert (entry["known"], entry["genre"]) == (False, "research-paper")
        assert "research-paper" in entry["reason"]

    def test_an_opened_survey_has_its_scope_and_nothing_else(self, draft):
        dossier.init(draft, "survey")
        entry = entry_of(draft)
        assert entry["known"] is True
        assert entry["reason"] is None
        assert entry["draft"] == dossier.draft_relpath(draft)
        assert entry["dossier"] == dossier.draft_relpath(dossier.dossier_dir(draft))
        assert states(entry, "scope") == {
            "open": "done",
            "reader": "pending",
            "language": "pending",
        }
        assert states(entry, "evidence") == {"retrieve": "pending", "score": "pending"}
        assert states(entry, "outline") == {
            "queries": "not_used",
            "covered": "not_used",
            "cluster": "unrecorded",
        }

    def test_a_language_alone_does_not_finish_scope(self, draft):
        dossier.init(draft, "survey")
        set_language(draft, "en-GB")
        scope = stage(entry_of(draft), "scope")
        assert scope["state"] != "done"
        assert scope["filled"] is True

    def test_reader_and_covers_and_language_finish_scope(self, draft):
        dossier.init(draft, "survey")
        fill_scope(draft, {"reader": "An engineer new to twins.", "covers": "Synchronisation."})
        reader = next(t for t in stage(entry_of(draft), "scope")["tasks"] if t["id"] == "reader")
        assert (reader["state"], reader["evidence"]) == (
            "done",
            "scope.md names the reader and what it covers.",
        )
        set_language(draft, "en-GB")
        entry = entry_of(draft)
        assert states(entry, "scope")["reader"] == "done"
        assert stage(entry, "scope")["state"] == "done"

    def test_a_reader_without_covers_is_pending(self, draft):
        dossier.init(draft, "survey")
        fill_scope(draft, {"reader": "An engineer new to twins."})
        reader = next(t for t in stage(entry_of(draft), "scope")["tasks"] if t["id"] == "reader")
        assert (reader["state"], reader["evidence"]) == (
            "pending",
            "scope.md lacks the reader or what it covers.",
        )

    def test_a_brief_only_section_is_not_done_until_its_heading_is_written(self, draft):
        dossier.init(draft, "survey", outline=True)
        write_outline(draft, "## Background\n\nbrief: text\n")
        entry = entry_of(draft)
        assert states(entry, "outline") == {
            "queries": "done",
            "covered": "pending",
            "cluster": "unrecorded",
        }
        assert stage(entry, "outline")["filled"] is True
        assert covered(entry)["evidence"] == "No draft heading for Background."
        draft.write_text(draft.read_text("utf-8") + "\n## Background\n\ntext\n", "utf-8")
        task = covered(entry_of(draft))
        assert (task["state"], task["evidence"]) == (
            "done",
            "The draft has a heading for every outline section.",
        )

    def test_a_heading_differing_in_case_is_not_written(self, draft):
        dossier.init(draft, "survey", outline=True)
        write_outline(draft, "## Background\n\nbrief: text\n")
        draft.write_text(draft.read_text("utf-8") + "\n## background\n\ntext\n", "utf-8")
        task = covered(entry_of(draft))
        assert task["state"] == "pending"
        assert "Background" in task["evidence"]

    def test_no_outline_leaves_outline_unused(self, draft):
        dossier.init(draft, "survey")
        entry = entry_of(draft)
        assert covered(entry)["state"] == "not_used"
        assert stage(entry, "outline")["filled"] is False

    def test_a_pick_fills_evidence(self, draft):
        dossier.init(draft, "survey", outline=True)
        assert stage(entry_of(draft), "evidence")["filled"] is False
        write_outline(draft, f"## Background\n\npicks:\n- `{PARSED_KEY}`, p. 3: a span\n")
        assert stage(entry_of(draft), "evidence")["filled"] is True

    def test_an_outline_of_no_section_is_unused(self, draft):
        dossier.init(draft, "survey", outline=True)
        write_outline(draft, "# Outline\n")
        entry = entry_of(draft)
        assert stage(entry, "outline")["filled"] is False
        assert states(entry, "outline") == {
            "queries": "not_used",
            "covered": "not_used",
            "cluster": "unrecorded",
        }
        assert covered(entry)["evidence"] == "outline.md declares no section."
        assert stage(entry, "outline")["state"] == "not_used"

    def test_a_heading_that_declares_nothing_does_not_fill_the_outline(self, draft):
        dossier.init(draft, "survey", outline=True)
        write_outline(draft, "## Background\n")
        assert stage(entry_of(draft), "outline")["filled"] is False

    def test_placeholder_scope_is_not_filled(self, draft):
        dossier.init(draft, "survey")
        assert stage(entry_of(draft), "scope")["filled"] is False

    def test_only_prep_stages_can_be_filled(self, draft):
        dossier.init(draft, "survey", outline=True)
        write_outline(draft, f"## Background\n\npicks:\n- `{PARSED_KEY}`, p. 3: a span\n")
        fill_scope(draft, {"reader": "An engineer new to twins."})
        entry = entry_of(draft)
        assert {s["id"]: s["filled"] for s in entry["stages"]} == {
            "scope": True,
            "evidence": True,
            "outline": True,
            "draft": False,
            "check": False,
            "output": False,
        }

    def test_a_recorded_language_is_done(self, draft):
        dossier.init(draft, "survey")
        set_language(draft, "en-GB")
        task = next(t for t in entry_of(draft)["stages"][0]["tasks"] if t["id"] == "language")
        assert (task["state"], task["evidence"]) == ("done", "The language is en-GB.")

    def test_retrieval_and_scoring_follow_the_dossier(self, draft):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "DT fidelity", 5, 1, 10)
        assert states(entry_of(draft), "evidence") == {"retrieve": "done", "score": "pending"}
        (dossier.dossier_dir(draft) / "evidence.md").write_text(REWORDED_BLOCK, encoding="utf-8")
        assert states(entry_of(draft), "evidence") == {"retrieve": "done", "score": "done"}

    def test_an_outline_with_a_query_not_run_is_pending_until_it_runs(self, draft):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## Failure modes\n\nbrief: text\n\nqueries:\n- drift\n", encoding="utf-8"
        )
        task = entry_of(draft)["stages"][2]["tasks"][0]
        assert (task["state"], task["evidence"]) == ("pending", "1 declared query has not run.")
        dossier.log_retrieval(draft, "search", "drift", 5, 0, 0, origin="declared")
        assert states(entry_of(draft), "outline")["queries"] == "done"

    def test_a_drafted_draft_with_sections_mapped(self, draft):
        dossier.init(draft, "survey")
        assert states(entry_of(draft), "draft") == {"write": "done", "map": "pending"}
        build_dossier_sections(str(draft), citekeys=True, write=True)
        assert states(entry_of(draft), "draft") == {"write": "done", "map": "done"}

    def test_a_draft_with_no_heading_is_not_written(self, draft):
        dossier.init(draft, "survey")
        draft.write_text("text only\n", encoding="utf-8")
        assert states(entry_of(draft), "draft")["write"] == "pending"

    def test_a_stale_section_row_unmaps_the_sections(self, draft):
        dossier.init(draft, "survey")
        build_dossier_sections(str(draft), citekeys=True, write=True)
        stamp(draft)
        draft.write_text("# A survey\n\n## 1. Renamed\n\ntext\n", encoding="utf-8")
        task = next(t for t in entry_of(draft)["stages"][3]["tasks"] if t["id"] == "map")
        assert task["state"] == "pending"
        assert "2. Second" in task["evidence"]

    def test_a_heading_with_no_row_leaves_the_sections_unmapped_without_a_stamp(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "sections.md").write_text(
            "| section | citekeys |\n|---|---|\n| A survey |  |\n", encoding="utf-8"
        )
        task = next(t for t in entry_of(draft)["stages"][3]["tasks"] if t["id"] == "map")
        assert (task["state"], task["evidence"]) == (
            "pending",
            "sections.md has no row for 1. First, 2. Second.",
        )

    def test_a_row_with_no_heading_unmaps_the_sections_without_a_stamp(self, draft):
        dossier.init(draft, "survey")
        build_dossier_sections(str(draft), citekeys=True, write=True)
        draft.write_text("# A survey\n\n## 1. First\n\ntext\n", encoding="utf-8")
        task = next(t for t in entry_of(draft)["stages"][3]["tasks"] if t["id"] == "map")
        assert (task["state"], task["evidence"]) == (
            "pending",
            "sections.md has a row for no heading: 2. Second.",
        )

    def test_a_references_heading_added_after_mapping_needs_no_row(self, draft):
        dossier.init(draft, "survey")
        build_dossier_sections(str(draft), citekeys=True, write=True)
        draft.write_text(draft.read_text("utf-8") + "\n## Bibliography\n\nx\n", encoding="utf-8")
        assert states(entry_of(draft), "draft")["map"] == "done"

    def test_a_missing_draft_leaves_its_tasks_pending(self, draft):
        dossier.init(draft, "survey")
        draft.unlink()
        entry = entry_of(draft)
        assert entry["draft"] is None
        assert entry["title"] is None
        assert states(entry, "draft")["write"] == "pending"
        assert states(entry, "check")["gate"] == "pending"
        assert states(entry, "output") == {
            "references": "pending",
            "render": "pending",
            "steering": "unrecorded",
            "stamp": "pending",
        }

    def test_the_gate_passes_on_a_cited_parsed_key(self, draft, citable):
        dossier.init(draft, "survey")
        draft.write_text(f"# S\n\n## A\n\nAs [@{PARSED_KEY}] shows.\n", encoding="utf-8")
        entry = entry_of(draft)
        assert entry["gate"]["ok"] is True
        assert entry["gate_problem"] is None
        assert states(entry, "check")["gate"] == "done"

    def test_the_gate_fails_on_a_key_with_no_parsed_pdf(self, draft, citable):
        dossier.init(draft, "survey")
        draft.write_text(f"# S\n\n## A\n\nAs [@{MISSING_KEY}] shows.\n", encoding="utf-8")
        entry = entry_of(draft)
        task = next(t for t in entry["stages"][4]["tasks"] if t["id"] == "gate")
        assert entry["gate"]["unknown"] == [{"line": 5, "citekey": MISSING_KEY, "status": None}]
        assert (task["state"], task["evidence"]) == (
            "pending",
            f"The one citation is not a parsed paper in your corpus: {MISSING_KEY}",
        )

    def test_no_ledger_makes_the_gate_unknown(self, draft):
        dossier.init(draft, "survey")
        entry = entry_of(draft)
        task = next(t for t in entry["stages"][4]["tasks"] if t["id"] == "gate")
        assert entry["gate"] is None
        assert task["state"] == "unknown"
        assert task["evidence"] == entry["gate_problem"]
        assert str(config.LEDGER_PATH) in entry["gate_problem"]

    def test_references_follow_the_heading(self, draft):
        dossier.init(draft, "survey")
        assert states(entry_of(draft), "output")["references"] == "pending"
        draft.write_text(draft.read_text("utf-8") + "\n## References\n\nx\n", encoding="utf-8")
        assert states(entry_of(draft), "output")["references"] == "done"

    @pytest.mark.parametrize(
        "heading",
        ["## Bibliography", "## 7. References", "## Works cited", "\\section*{References}"],
    )
    def test_references_follow_any_bibliography_heading(self, draft, heading):
        dossier.init(draft, "survey")
        draft.write_text(draft.read_text("utf-8") + f"\n{heading}\n\nx\n", encoding="utf-8")
        task = next(t for t in entry_of(draft)["stages"][5]["tasks"] if t["id"] == "references")
        assert task["state"] == "done"

    def test_a_reference_heading_of_other_words_is_not_one(self, draft):
        dossier.init(draft, "survey")
        draft.write_text(draft.read_text("utf-8") + "\n## Further reading\n\nx\n", encoding="utf-8")
        assert states(entry_of(draft), "output")["references"] == "pending"

    def test_a_render_newer_than_the_draft_is_done_and_an_older_one_pending(
        self, draft, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path.resolve())
        dossier.init(draft, "survey")
        pdf = config.RENDERED_DIR / "dt-for-engineers" / "survey.pdf"
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(b"%PDF")
        touch(draft, 1_000_000)
        touch(pdf, 2_000_000)
        task = next(t for t in entry_of(draft)["stages"][5]["tasks"] if t["id"] == "render")
        assert task["state"] == "done"
        assert task["evidence"].startswith("content/rendered/dt-for-engineers/survey.pdf (")
        touch(pdf, 500_000)
        task = next(t for t in entry_of(draft)["stages"][5]["tasks"] if t["id"] == "render")
        assert task["state"] == "pending"
        assert "older than the draft" in task["evidence"]

    def test_a_stamp_is_done_until_the_draft_changes(self, draft):
        dossier.init(draft, "survey")
        assert states(entry_of(draft), "output")["stamp"] == "pending"
        stamp(draft)
        assert states(entry_of(draft), "output")["stamp"] == "done"
        draft.write_text("# A survey\n\n## 1. First\n\nchanged\n", encoding="utf-8")
        task = next(t for t in entry_of(draft)["stages"][5]["tasks"] if t["id"] == "stamp")
        assert (task["state"], task["evidence"]) == (
            "pending",
            "The draft changed after its stamp.",
        )


ITEM = {
    "id": "a",
    "class": "missing-citekey",
    "section": "1. First",
    "citekey": PARSED_KEY,
    "line": 3,
    "unattended": True,
    "summary": "a summary",
    "detail": {"note": "left out"},
}
SHOWN = {key: ITEM[key] for key in ("id", "class", "section", "citekey", "unattended", "summary")}
SHOWN["reading"] = None
READING = {
    "cards": ["ece", "me"],
    "term": None,
    "sense": None,
    "quote": "q",
    "why": "w",
    "fix": "f",
}


def test_the_carried_item_keys_are_the_review_layers():
    carried = {
        key: hint for key, hint in AgendaItemEntry.__annotations__.items() if key != "reading"
    }
    assert set(carried) <= set(AgendaItem.__annotations__)
    for key, hint in carried.items():
        assert hint == AgendaItem.__annotations__[key] or key == "class"


class TestAgenda:
    def agenda(self, draft, document):
        path = report_path(draft, "agenda", "json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    @pytest.mark.parametrize(
        "relative", ["survey.md", "topic/survey.md", "book/ch-one.md"], ids=str
    )
    def test_the_agenda_path_is_the_review_layers(self, isolated_config, relative):
        draft = config.DRAFTS_DIR / relative
        assert _steps_facts.agenda_path(draft) == report_path(draft, "agenda", "json")

    def test_no_agenda_is_not_used(self, draft):
        dossier.init(draft, "survey")
        entry = entry_of(draft)
        assert entry["agenda"] is None
        assert states(entry, "check")["agenda"] == "not_used"
        assert entry["stages"][4]["findings"] is None

    def test_a_filed_agenda_is_copied_and_counted(self, draft):
        dossier.init(draft, "survey")
        path = self.agenda(draft, {"aid": "agenda", "items": [ITEM, {**ITEM, "id": "b"}]})
        touch(draft, 1_000_000)
        touch(path, 2_000_000)
        entry = entry_of(draft)
        assert entry["agenda"] == {
            "path": dossier.draft_relpath(path),
            "filed_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(2_000_000)),
            "older_than_draft": False,
            "items": [SHOWN, {**SHOWN, "id": "b"}],
        }
        assert states(entry, "check")["agenda"] == "done"
        assert entry["stages"][4]["findings"] == 2

    @pytest.mark.parametrize(
        "detail, reading",
        [
            ({**READING, "also_flagged": []}, READING),
            ({**READING, "term": "broker"}, {**READING, "term": "broker"}),
            ({**READING, "cards": "ece"}, None),
            ({**READING, "cards": ["ece", 1]}, None),
            ({**READING, "fix": 1}, None),
            ({**READING, "term": 1}, None),
            ({key: READING[key] for key in ("cards", "term", "why", "fix")}, None),
            ("none", None),
        ],
        ids=str,
    )
    def test_a_readers_finding_is_carried_whole_or_not_at_all(self, draft, detail, reading):
        dossier.init(draft, "survey")
        self.agenda(draft, {"aid": "agenda", "items": [{**ITEM, "detail": detail}]})
        assert entry_of(draft)["agenda"]["items"] == [{**SHOWN, "reading": reading}]

    def test_an_agenda_filed_for_the_other_draft_of_the_stem_is_not_used(self, draft):
        dossier.init(draft, "survey")
        self.agenda(draft, {"aid": "agenda", "items": [ITEM], "draft": "x/survey.tex"})
        assert entry_of(draft)["agenda"] is None

    def test_an_agenda_older_than_the_draft_says_so(self, draft):
        dossier.init(draft, "survey")
        path = self.agenda(draft, {"aid": "agenda", "items": []})
        touch(path, 1_000_000)
        touch(draft, 2_000_000)
        entry = entry_of(draft)
        assert entry["agenda"]["older_than_draft"] is True
        task = next(t for t in stage(entry, "check")["tasks"] if t["id"] == "agenda")
        assert task["state"] == "pending"
        assert task["evidence"].endswith("; the draft has changed since.")

    @pytest.mark.parametrize(
        "document",
        [
            "not json",
            json.dumps({"aid": "support", "items": []}),
            "[]",
            json.dumps({"aid": "agenda", "items": {}}),
            json.dumps({"aid": "agenda", "items": [{"id": "a"}]}),
        ],
    )
    def test_a_file_that_is_no_agenda_is_left_out_with_a_note(self, draft, document):
        dossier.init(draft, "survey")
        path = report_path(draft, "agenda", "json")
        path.parent.mkdir(parents=True)
        path.write_text(document, encoding="utf-8")
        found = []
        with events.sink(found.append):
            entry = entry_of(draft)
        assert entry["agenda"] is None
        assert [e["text"] for e in found if e.get("channel") == "note"] == [
            f"{dossier.draft_relpath(path)} is not an agenda payload; the agenda is left out."
        ]


class TestStages:
    def test_a_fresh_survey_is_current_at_scope(self, draft):
        dossier.init(draft, "survey")
        entry = entry_of(draft)
        assert stage_states(entry) == {
            "scope": "current",
            "evidence": "pending",
            "outline": "not_used",
            "draft": "pending",
            "check": "pending",
            "output": "pending",
        }
        assert entry["current"] == "scope"

    def test_unrecorded_tasks_never_block_a_stage(self, draft):
        dossier.init(draft, "survey")
        fill_scope(draft, {"reader": "An engineer new to twins.", "covers": "Synchronisation."})
        set_language(draft, "en-GB")
        dossier.log_retrieval(draft, "search", "DT fidelity", 5, 1, 10)
        (dossier.dossier_dir(draft) / "evidence.md").write_text(REWORDED_BLOCK, encoding="utf-8")
        build_dossier_sections(str(draft), citekeys=True, write=True)
        entry = entry_of(draft)
        assert stage_states(entry)["scope"] == "done"
        assert stage_states(entry)["evidence"] == "done"
        assert stage_states(entry)["draft"] == "done"
        assert entry["current"] == "check"

    def test_every_stage_done_or_unused_has_no_current(self, draft, citable, monkeypatch):
        dossier.init(draft, "survey")
        monkeypatch.setattr(_steps, "_task_state", lambda rule, facts: ("done", "x"))
        entry = entry_of(draft)
        assert set(stage_states(entry).values()) == {"done"}
        assert entry["current"] is None

    def test_a_stage_lists_its_tasks_commands_once_in_order(self, draft):
        dossier.init(draft, "survey")
        check = entry_of(draft)["stages"][4]
        assert check["commands"] == [
            "draft gate",
            "draft style",
            "review verbatim scan",
            "review agenda",
        ]
        assert check["label"] == "Check"
        assert check["tasks"][1] == {
            "id": "gate",
            "label": "Gate",
            "state": "unknown",
            "commands": ["draft gate"],
            "skill_steps": ["11"],
            "evidence": check["tasks"][1]["evidence"],
        }

    def test_drifted_is_the_status_reports(self, draft):
        dossier.init(draft, "survey")
        assert entry_of(draft)["drifted"] is False

    @pytest.mark.parametrize(
        "genre", ["thesis-chapter", "textbook-chapter", "tutorial", "deep-research", "digest"]
    )
    def test_every_genre_with_a_table_draws_six_stages(self, draft, genre):
        dossier.init(draft, genre)
        entry = entry_of(draft)
        assert [stage["id"] for stage in entry["stages"]] == [
            "scope",
            "evidence",
            "outline",
            "draft",
            "check",
            "output",
        ]
        assert entry["genre"] == genre


def test_the_sample_projects_survey(isolated_config):
    sample = REPO_ROOT / "docs" / "examples" / "sample-project" / "content"
    for name in ("drafts", "dossiers", "review", "rendered"):
        shutil.copytree(sample / name, config.CONTENT_DIR / name)
    entry = _steps.steps_entry(config.DRAFTS_DIR / "dt-overview" / "survey.md")
    assert entry["genre"] == "survey"
    assert states(entry, "scope") == {"open": "done", "reader": "done", "language": "done"}
    assert states(entry, "evidence") == {"retrieve": "done", "score": "done"}
    assert states(entry, "draft") == {"write": "done", "map": "done"}
    assert states(entry, "output")["stamp"] == "done"


class TestWhatThePageStartsFrom:
    def test_the_language_is_the_recorded_tag_or_none(self, draft):
        dossier.init(draft, "survey")
        assert entry_of(draft)["language"] is None
        set_language(draft, "en-GB")
        assert entry_of(draft)["language"] == "en-GB"

    def test_the_reader_is_the_first_line_scope_says_of_them_or_none(self, draft):
        assert entry_of(draft)["reader"] is None
        dossier.init(draft, "survey")
        assert entry_of(draft)["reader"] is None
        mark_known(draft, "ece-me", "broker", "It reads from a broker.", False)
        assert entry_of(draft)["reader"] is None
        scope = dossier.dossier_dir(draft) / "scope.md"
        said = scope.read_text(encoding="utf-8")
        said = said.replace("### ece-me", "A plant engineer.\nNew to twins.\n\n### ece-me")
        scope.write_text(said, encoding="utf-8")
        assert entry_of(draft)["reader"] == "A plant engineer."

    @pytest.mark.parametrize(
        ("described", "line"),
        [
            ("### Background\n\nShe welds.", "She welds."),
            ("```\ncode\n```\n\nShe welds.", "She welds."),
            ("- She welds.\n- And solders.", "She welds."),
            ("### Background", "Background"),
            ("### draft-reader\n\nShe welds.", "She welds."),
        ],
    )
    def test_the_reader_is_shown_without_markdown(self, draft, described, line):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / "scope.md"
        scope.write_text(f"## Reader\n\n{described}\n\n## Covers\n", encoding="utf-8")
        assert entry_of(draft)["reader"] == line

    def test_the_card_and_its_known_words_are_told_and_another_cards_words_are_not(self, draft):
        dossier.init(draft, "survey")
        mark_known(draft, "ece-me", "sampling rate", "The sampling rate is 1 Hz.")
        mark_known(draft, "ece-me", "broker", "A broker stands between.")
        mark_known(draft, "cs", "gearbox", "The gearbox wears.")
        entry = entry_of(draft)
        assert (entry["card"], entry["known_words"]) == (None, 0)
        dossier.set_card(draft, "ece-me")
        entry = entry_of(draft)
        assert (entry["card"], entry["known_words"]) == ("ece-me", 2)

    def test_a_draft_with_no_dossier_has_no_card(self, draft):
        entry = entry_of(draft)
        assert (entry["card"], entry["known_words"], entry["reader"]) == (None, 0, None)

    def test_the_references_heading_is_the_drafts_own_or_none(self, draft):
        draft.write_text("# D\n\nText.\n", encoding="utf-8")
        assert entry_of(draft)["references_heading"] is None
        draft.write_text("# D\n\nText.\n\n## 6. References\n", encoding="utf-8")
        assert entry_of(draft)["references_heading"] == "6. References"

    def test_a_dossier_whose_draft_is_gone_has_no_references_heading(self, draft):
        draft.unlink()
        assert entry_of(draft)["references_heading"] is None
