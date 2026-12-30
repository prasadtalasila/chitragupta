import json
import shlex

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import config, envelope, events, verdicts
from chitragupta.core import acronyms
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import (
    _acronyms,
    _brief,
    _drift,
    _evidence_check,
    _outline,
    _sections,
    _status,
    _steps,
    _versions,
    _versions_commands,
    _versions_summary,
)
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.kits.draft import fill_dossier, REWORDED_BLOCK, versioned_draft, write_glossary


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


class TestBuildDossierStatus:
    @pytest.mark.parametrize(
        "draft_arg, every, message",
        [
            ("x.md", True, "Give a draft path or --all, not both."),
            (None, True, "--steps reads one draft, not --all."),
            (None, False, "Give a draft path, or --all for every dossier."),
            ("", False, "Give a draft path, or --all for every dossier."),
        ],
    )
    def test_neither_or_both_is_refused_with_exit_2(
        self, isolated_config, draft_arg, every, message
    ):
        steps = message.startswith("--steps")
        with pytest.raises(UsageRefused, match=message) as caught:
            _status.build_dossier_status(draft_arg, all_dossiers=every, steps=steps)
        assert caught.value.exit_code == 2

    @pytest.mark.parametrize("as_json", [True, False])
    def test_steps_is_the_steps_view_of_one_draft(self, draft, as_json):
        dossier.init(draft, "survey")
        payload = _status.build_dossier_status(str(draft), steps=True, as_json=as_json)
        assert payload["view"] == "steps"
        assert payload["dossiers"] == [_steps.steps_entry(draft)]
        assert payload["command"].endswith(" --steps --json")
        assert _status.dossier_status_verdict(payload) == 0

    def test_steps_with_no_dossier_is_the_no_dossier_view(self, draft):
        payload = _status.build_dossier_status(str(draft), steps=True)
        assert payload["view"] == "no_dossier"
        assert payload["dossiers"][0]["known"] is False
        assert _status.dossier_status_verdict(payload) == 1

    def test_all_is_the_drift_view_of_every_dossier(self, draft):
        dossier.init(draft, "survey")
        payload = _status.build_dossier_status(all_dossiers=True)
        assert payload["view"] == "drift"
        assert payload["dossiers"] == [dossier.drift(dossier.dossier_dir(draft)).as_dict()]
        assert payload["ledger"] == str(config.LEDGER_PATH)
        assert payload["dossiers_dir"] == dossier.draft_relpath(config.DOSSIERS_DIR)

    @pytest.mark.parametrize("initialised", [True, False])
    def test_json_on_one_draft_is_its_drift_then_its_status_fields(self, draft, initialised):
        if initialised:
            dossier.init(draft, "survey")
        payload = _status.build_dossier_status(str(draft), as_json=True)
        assert payload["view"] == ("drift" if initialised else "no_dossier")
        (entry,) = payload["dossiers"]
        drift = dossier.drift(dossier.dossier_dir(draft)).as_dict()
        status = _status.build_dossier_status(str(draft))["dossiers"][0]
        assert list(entry) == [*drift, *_status.STATUS_FIELDS]
        assert entry == {**drift, **{key: status[key] for key in _status.STATUS_FIELDS}}
        assert _status.dossier_status_verdict(payload) == (0 if initialised else 1)

    def test_the_status_fields_never_overwrite_a_drift_key(self, draft):
        dossier.init(draft, "survey")
        (entry,) = _status.build_dossier_status(str(draft), as_json=True)["dossiers"]
        assert entry["unconsidered"] == dossier.drift(dossier.dossier_dir(draft)).unconsidered
        drift = dossier.drift(dossier.dossier_dir(draft)).as_dict()
        assert not set(_status.STATUS_FIELDS) & set(drift)

    def test_the_json_mode_emits_the_drift_events_then_the_text_modes(
        self, malformed_acronyms, draft, monkeypatch
    ):
        dossier.init(draft, "survey")
        dossier.log_retrieval(draft, "search", "DT fidelity", 5, 1, 10)

        def emitted_by(build):
            found = []
            with events.sink(found.append):
                build()
            return found

        drift_events = emitted_by(lambda: dossier.drift(dossier.dossier_dir(draft)))
        text_events = emitted_by(lambda: _status.build_dossier_status(str(draft)))
        json_events = emitted_by(lambda: _status.build_dossier_status(str(draft), as_json=True))
        assert drift_events
        assert json_events == drift_events + text_events

    def test_json_prints_only_the_dossiers(self, draft):
        payload = _status.build_dossier_status(str(draft), as_json=True)
        printed = {k: v for k, v in payload.items() if k not in _status.NOT_YET_PRINTED}
        assert list(printed) == ["verb", "command", "version", "dossiers", "notes"]

    def test_text_on_one_draft_is_what_status_reads(self, draft):
        dossier.init(draft, "survey")
        payload = _status.build_dossier_status(str(draft))
        (entry,) = payload["dossiers"]
        assert payload["view"] == "status"
        assert (payload["requested"], entry["draft"], entry["sections"]) == (
            str(draft),
            dossier.draft_relpath(draft),
            3,
        )
        assert entry["dossier"] == dossier.draft_relpath(dossier.dossier_dir(draft))
        assert entry["versions"] == {
            "count": 0,
            "latest": None,
            "taken_on": None,
            "unreadable": None,
        }
        assert entry["outline"] is None
        assert entry["fingerprint"]["recorded_digest"] is None
        assert _status.dossier_status_verdict(payload) == 0

    def test_no_dossier_is_a_view_with_a_verdict_of_1(self, draft):
        payload = _status.build_dossier_status(str(draft))
        assert payload["view"] == "no_dossier"
        assert _status.dossier_status_verdict(payload) == 1
        assert verdicts.exit_code("draft dossier status", payload) == 1

    def test_an_outline_is_carried_as_queries_per_heading(self, draft):
        dossier.init(draft, "survey", outline=True)
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## Failure modes\n\nbrief: text\n\nqueries:\n- timestep mismatch\n- drift\n",
            encoding="utf-8",
        )
        dossier.log_retrieval(draft, "search", "timestep mismatch", 5, 0, 0, origin="declared")
        (entry,) = _status.build_dossier_status(str(draft))["dossiers"]
        assert entry["outline"] == {
            "run": ["timestep mismatch"],
            "empty": [{"heading": "Failure modes", "query": "timestep mismatch"}],
            "not_run": [{"heading": "Failure modes", "query": "drift"}],
            "extended": [],
            "regrounded": [],
        }

    def test_the_payload_survives_a_json_round_trip(self, draft):
        dossier.init(draft, "survey")
        payload = _status.build_dossier_status(str(draft))
        assert json.loads(json.dumps(payload)) == payload


class TestIsClean:
    def test_a_drift_and_its_dict_agree(self, draft):
        dossier.init(draft, "survey")
        report = dossier.drift(dossier.dossier_dir(draft))
        assert report.clean is _drift.is_clean(report.as_dict()) is True
        assert report.as_dict()["clean"] is True

    def test_the_dict_carries_the_verdict_of_a_drifted_dossier(self, draft):
        dossier.init(draft, "survey")
        report = dossier.drift(dossier.dossier_dir(draft))
        report.missing = {"1. First": ["sample_dt_sync_2023"]}
        entry = report.as_dict()
        assert entry["clean"] is report.clean is _drift.is_clean(entry) is False

    @pytest.mark.parametrize(
        "field", ["missing", "candidates", "unresolved_collections", "renamed"]
    )
    def test_any_finding_but_reconsider_is_not_clean(self, field):
        entry = dict.fromkeys(("missing", "candidates", "unresolved_collections", "renamed"), [])
        assert _drift.is_clean({**entry, "reconsider": ["x"]}) is True
        assert _drift.is_clean({**entry, field: ["x"]}) is False


class TestBuildDossierVersions:
    def test_the_entries_are_the_manifests_with_a_content_relative_path(self, isolated_config):
        draft = versioned_draft()
        snap = _versions.take(draft, trigger="manual", label="sent")
        payload = _versions_commands.build_dossier_versions(str(draft), as_json=True)
        assert payload["draft_name"] == "survey.md"
        (entry,) = payload["dossier_versions"]
        assert (entry["number"], entry["label"], entry["trigger"]) == (1, "sent", "manual")
        expected = snap.path.resolve().relative_to(config.CONTENT_DIR.resolve()).as_posix()
        assert entry["path"] == expected

    def test_a_path_outside_content_raises_only_for_json(
        self, isolated_config, monkeypatch, tmp_path
    ):
        draft = versioned_draft()
        snap = _versions.take(draft, trigger="manual", label="sent")
        monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "elsewhere")
        with pytest.raises(ValueError):
            _versions_commands.build_dossier_versions(str(draft), as_json=True)
        (entry,) = _versions_commands.build_dossier_versions(str(draft))["dossier_versions"]
        assert entry["path"] == snap.path.as_posix()

    def test_each_entry_says_whether_it_holds_a_dossier_copy(self, isolated_config):
        draft = versioned_draft()
        _versions.take(draft, trigger="manual", label="plain")
        _versions.take(draft, trigger="manual", label="kept", with_dossier=True)
        entries = _versions_commands.build_dossier_versions(str(draft))["dossier_versions"]
        assert [(entry["label"], entry["has_dossier"]) for entry in entries] == [
            ("plain", False),
            ("kept", True),
        ]

    def test_no_snapshots_is_an_empty_list(self, isolated_config):
        assert (
            _versions_commands.build_dossier_versions(str(versioned_draft()))["dossier_versions"]
            == []
        )


class TestVersionsSummary:
    def test_none_yet(self, isolated_config):
        assert _versions_summary.versions_summary(versioned_draft())["count"] == 0

    def test_the_newest_is_named(self, isolated_config):
        draft = versioned_draft()
        _versions.take(draft, trigger="mark-revision")
        newest = _versions.take(draft, trigger="manual", label="milestone")
        assert _versions_summary.versions_summary(draft) == {
            "count": 2,
            "latest": "002",
            "taken_on": newest.taken_at[:10],
            "unreadable": None,
        }

    def test_an_unreadable_manifest_is_reported_not_raised(self, isolated_config):
        draft = versioned_draft()
        snap = _versions.take(draft, trigger="mark-revision")
        (snap.path / snapshots.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")
        assert "not a snapshot manifest" in _versions_summary.versions_summary(draft)["unreadable"]


class TestBuildDossierSnapshot:
    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft: nowhere.md"):
            _versions_commands.build_dossier_snapshot("nowhere.md", "x")

    def test_the_payload_names_the_version_taken(self, isolated_config):
        draft = versioned_draft()
        payload = _versions_commands.build_dossier_snapshot(str(draft), "sent to supervisor")
        command = shlex.join(
            ["python", "-m", "chitragupta.draft", "dossier", "snapshot", str(draft)]
            + ["--label", "sent to supervisor", "--json"]
        )
        assert payload == {
            **envelope.envelope("draft dossier snapshot", command),
            "draft": dossier.draft_relpath(draft),
            "snapshot": "001-sent-to-supervisor",
            "number": 1,
            "label": "sent to supervisor",
            "taken": True,
            "said": f"Snapshot 001-sent-to-supervisor of {dossier.draft_relpath(draft)}",
            "notes": [],
        }

    def test_the_command_names_the_new_revision(self, isolated_config):
        payload = _versions_commands.build_dossier_snapshot(
            str(versioned_draft()), "a", new_revision=True
        )
        assert payload["command"].endswith("--label a --new-revision --json")


class TestBuildDossierSections:
    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft"):
            _sections.build_dossier_sections("nope.md")

    def test_write_without_citekeys_is_refused_with_exit_1(self, draft):
        with pytest.raises(UsageRefused, match="--write needs --citekeys.") as caught:
            _sections.build_dossier_sections(str(draft), write=True)
        assert caught.value.exit_code == 1

    def test_the_outline_view_carries_each_heading_and_its_range(self, draft):
        payload = _sections.build_dossier_sections(str(draft))
        assert payload["citekeys"] is False
        assert payload["sections"] == [
            {"title": "A survey", "level": 1, "start": 1, "end": 2, "lines": 2},
            {"title": "1. First", "level": 2, "start": 3, "end": 6, "lines": 4},
            {"title": "2. Second", "level": 2, "start": 7, "end": 9, "lines": 3},
        ]
        assert payload["table"] is None and payload["written"] is None

    def test_citekeys_with_no_headings_is_not_found(self, draft):
        draft.write_text("no headings [@a_one_2024]\n", encoding="utf-8")
        with pytest.raises(NotFound, match="No headings in"):
            _sections.build_dossier_sections(str(draft), citekeys=True)

    def test_write_with_no_dossier_is_not_found_and_writes_nothing(self, draft):
        with pytest.raises(NotFound, match="run `init` first"):
            _sections.build_dossier_sections(str(draft), citekeys=True, write=True)
        assert not dossier.dossier_dir(draft).exists()

    def test_write_returns_where_it_wrote(self, draft):
        dossier.init(draft, "survey")
        payload = _sections.build_dossier_sections(str(draft), citekeys=True, write=True)
        target = dossier.dossier_dir(draft) / "sections.md"
        assert payload["written"] == str(target)
        assert target.read_text(encoding="utf-8") == payload["table"]


class TestBuildDossierOutline:
    def test_no_outline_file_is_not_found(self, draft):
        dossier.init(draft, "survey")
        with pytest.raises(NotFound, match="No outline.md in"):
            _outline.build_dossier_outline(str(draft))

    def test_problems_are_a_verdict_of_1(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "outline.md").write_text("## Empty\n", encoding="utf-8")
        payload = _outline.build_dossier_outline(str(draft), check=True)
        assert payload["problems"] == [
            {
                "heading": "Empty",
                "problem": "nothing declared: no brief:, claim:, queries: or picks:",
            }
        ]
        assert payload["check"] is True
        assert _outline.dossier_outline_verdict(payload) == 1

    def test_a_clean_outline_is_a_verdict_of_0(self, draft):
        dossier.init(draft, "survey")
        (dossier.dossier_dir(draft) / "outline.md").write_text(
            "## A\n\nbrief: b\n\nclaim: c\n", encoding="utf-8"
        )
        payload = _outline.build_dossier_outline(str(draft))
        assert payload["sections"] == [
            {"heading": "A", "brief": "b", "claims": ["c"], "queries": [], "picks": []}
        ]
        assert _outline.dossier_outline_verdict(payload) == 0


class TestBuildDossierBrief:
    def test_neither_a_key_nor_a_section_is_refused_with_exit_1(self, draft):
        with pytest.raises(UsageRefused, match="Name at least one citekey") as caught:
            _brief.build_dossier_brief(str(draft))
        assert caught.value.exit_code == 1

    def test_no_dossier_is_not_found(self, draft):
        with pytest.raises(NotFound, match="No dossier at"):
            _brief.build_dossier_brief(str(draft), ["a_one_2024"])

    def test_an_unknown_section_lists_the_known_ones(self, draft):
        fill_dossier(draft, sections_rows="| 1. First | `a_one_2024` |\n| 2. Second | |\n")
        with pytest.raises(NotFound) as caught:
            _brief.build_dossier_brief(str(draft), section="Nowhere")
        assert str(caught.value).splitlines()[1:] == [
            "  Sections it does hold:",
            "    1. First",
            "    2. Second",
        ]

    def test_an_unknown_section_with_no_rows_says_so(self, draft):
        fill_dossier(draft)
        with pytest.raises(NotFound) as caught:
            _brief.build_dossier_brief(str(draft), section="Nowhere")
        assert "holds no rows yet" in str(caught.value).splitlines()[1]

    def test_nothing_resolved_is_a_verdict_of_1(self, draft):
        fill_dossier(draft)
        payload = _brief.build_dossier_brief(str(draft), ["a_one_2024"])
        assert (payload["blocks"], payload["missing"]) == ([], ["a_one_2024"])
        assert _brief.dossier_brief_verdict(payload) == 1


class TestBuildDossierCheckEvidence:
    def test_no_dossier_is_not_found(self, draft):
        with pytest.raises(NotFound, match="No dossier at"):
            _evidence_check.build_dossier_check_evidence(str(draft))

    def test_a_reworded_claim_is_a_finding_with_its_score(self, draft):
        fill_dossier(draft, evidence=REWORDED_BLOCK)
        payload = _evidence_check.build_dossier_check_evidence(str(draft), score=True)
        (finding,) = payload["findings"]
        assert (finding["citekey"], finding["index"], finding["of"]) == (
            "talasila_realising_2024",
            1,
            1,
        )
        assert finding["score"] >= _evidence_check._OVERLAP_THRESHOLD
        assert (payload["duplicates"], payload["repeated"], payload["score"]) == ([], [], True)


class TestBuildDossierAcronymsSuggest:
    def test_suggesting_writes_nothing(self, draft, monkeypatch):
        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {})
        dossier.init(draft, "survey")
        write_glossary(draft, "- **DTaaS** -- Digital Twin as a Service.")
        payload = _acronyms.build_dossier_acronyms_suggest(str(draft))
        assert payload["acronyms"] == {"DTaaS": "Digital Twin as a Service."}
        assert (payload["apply"], payload["refused"]) == (False, None)
        assert payload["path"] == str(config.ACRONYMS_PATH)

    def test_applying_with_no_user_file_is_refused_in_the_payload(self, draft, monkeypatch):
        monkeypatch.setattr(config, "ACRONYMS_PATH", config.ACRONYMS_DEFAULT_PATH)
        payload = _acronyms.build_dossier_acronyms_suggest(str(draft), apply=True)
        assert payload["acronyms"] == {}
        assert "[style].acronyms is not set" in payload["refused"]
