import os
import shlex
import tarfile

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import config, envelope, verdicts
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import (
    DossierError,
    _draft_fingerprint,
    _language,
    _prune,
    _renames,
    _retrieval,
    _versions,
)
from chitragupta.core.draft.new_draft.command import build_dossier_init
from chitragupta.core.draft.dossier import archive
from chitragupta.core.draft.dossier.archive import _saved
from chitragupta.core.refusals import NotFound, Refusal
from tests.kits.draft import prune_fixture, seed_ledger_citekeys, seed_renames


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


class TestBuildDossierInit:
    def test_it_names_the_dossier_and_each_file_it_created(self, draft):
        payload = build_dossier_init(str(draft), "survey", outline=True)
        assert payload["dossier"] == dossier.draft_relpath(dossier.dossier_dir(draft))
        assert "scope.md" in payload["created"] and "outline.md" in payload["created"]
        assert payload["fingerprinted"] is False
        assert payload["ledger"] == str(config.LEDGER_PATH)

    def test_a_second_init_creates_nothing(self, draft):
        dossier.init(draft, "survey")
        assert build_dossier_init(str(draft), "survey")["created"] == []

    def test_a_ledger_means_the_corpus_was_fingerprinted(self, draft):
        seed_ledger_citekeys(["talasila_composable_2025"])
        assert build_dossier_init(str(draft), "survey")["fingerprinted"] is True

    def test_a_draft_outside_drafts_is_refused(self, isolated_config, tmp_path):
        stray = tmp_path / "stray.md"
        stray.write_text("# x\n", encoding="utf-8")
        with pytest.raises(DossierError, match="not under"):
            build_dossier_init(str(stray), "survey")


class TestBuildDossierMarkRevision:
    def test_it_names_the_log_it_wrote_and_the_label(self, draft):
        dossier.init(draft, "survey")
        payload = _retrieval.build_dossier_mark_revision(str(draft), "pass 1")
        log = dossier.dossier_dir(draft) / "retrieval.md"
        command = shlex.join(
            ["python", "-m", "chitragupta.draft", "dossier", "mark-revision", str(draft)]
            + ["--label", "pass 1", "--json"]
        )
        assert payload == {
            **envelope.envelope("draft dossier mark-revision", command),
            "path": dossier.draft_relpath(log),
            "label": "pass 1",
            "notes": [],
        }

    def test_the_unreadable_snapshot_note_leaves_before_the_marker_is_written(
        self, draft, monkeypatch
    ):
        dossier.init(draft, "survey")
        snap = _versions.take(draft, trigger="mark-revision")
        (snap.path / snapshots.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")
        log = dossier.dossier_dir(draft) / "retrieval.md"
        seen = []

        def note(text):
            seen.append((text, log.read_text(encoding="utf-8").count("| revision |")))

        monkeypatch.setattr(_retrieval.events, "note", note)
        _retrieval.build_dossier_mark_revision(str(draft))
        ((text, markers),) = seen
        assert text.startswith("[warning] ") and markers == 0
        assert log.read_text(encoding="utf-8").count("| revision |") == 1


class TestBuildDossierApplyRenames:
    def test_the_applied_swaps_are_plain_data(self, renames_draft):
        seed_renames(["new_2023"], [("old_2023", "new_2023", False)])
        payload = _renames.build_dossier_apply_renames(str(renames_draft))
        (entry,) = payload["applied"]
        assert (entry["old"], entry["new"], entry["same_pdf"]) == ("old_2023", "new_2023", False)
        assert isinstance(entry["files"], list) and str(renames_draft) in entry["files"]
        assert payload["refused"] == {} and payload["draft"] == str(renames_draft)
        assert verdicts.exit_code("draft dossier apply-renames", payload) == 0

    def test_a_refused_rename_is_a_verdict_after_the_rest_applied(self, renames_draft):
        renames_draft.write_text("[@old_2023] and [@other_2020].\n", encoding="utf-8")
        seed_renames(
            ["fine_2020"], [("old_2023", "gone_2023", True), ("other_2020", "fine_2020", True)]
        )
        payload = _renames.build_dossier_apply_renames(str(renames_draft))
        assert [entry["new"] for entry in payload["applied"]] == ["fine_2020"]
        assert "gone_2023" in payload["refused"]["old_2023"]
        assert verdicts.exit_code("draft dossier apply-renames", payload) == 1

    def test_no_ledger_is_a_refusal(self, renames_draft):
        with pytest.raises(DossierError, match="sync"):
            _renames.build_dossier_apply_renames(str(renames_draft))


class TestBuildDossierStamp:
    def test_it_returns_the_digest_it_recorded(self, draft):
        dossier.init(draft, "survey")
        payload = _draft_fingerprint.build_dossier_stamp(str(draft))
        recorded = _draft_fingerprint.recorded_draft_digest(dossier.dossier_dir(draft))
        command = f"python -m chitragupta.draft dossier stamp {shlex.quote(str(draft))} --json"
        assert payload == {
            **envelope.envelope("draft dossier stamp", command),
            "draft": dossier.draft_relpath(draft),
            "digest": recorded,
            "stage": "draft",
            "results_left": [],
            "said": "Stamped. The agent's next revision starts from this text.",
            "notes": [],
        }

    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft: nowhere.md"):
            _draft_fingerprint.build_dossier_stamp("nowhere.md")

    def test_a_missing_dossier_is_not_found_and_names_init(self, draft):
        with pytest.raises(NotFound, match="No dossier at .* dossier init"):
            _draft_fingerprint.build_dossier_stamp(str(draft))


class TestBuildDossierPrune:
    def test_a_dry_run_reports_and_exits_0(self, draft):
        prune_fixture(draft)
        payload = _prune.build_dossier_prune(str(draft))
        command = f"python -m chitragupta.draft dossier prune {shlex.quote(str(draft))} --json"
        assert payload == {
            **envelope.envelope("draft dossier prune", command),
            "draft": dossier.draft_relpath(draft),
            "apply": False,
            "results": {"cut_2023": _prune.WOULD_REMOVE},
            "said": "evidence.md has notes on 1 paper the draft does not cite.",
            "notes": [],
        }
        assert verdicts.exit_code("draft dossier prune", payload) == 0

    def test_a_named_key_that_is_refused_exits_1(self, draft):
        prune_fixture(draft)
        payload = _prune.build_dossier_prune(str(draft), ["kept_2024"], apply=True)
        assert payload["results"] == {"kept_2024": "still cited -- not an orphan"}
        assert verdicts.exit_code("draft dossier prune", payload) == 1

    def test_apply_reports_removed(self, draft):
        prune_fixture(draft)
        payload = _prune.build_dossier_prune(str(draft), apply=True)
        assert payload["results"] == {"cut_2023": _prune.REMOVED}

    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft: nowhere.md"):
            _prune.build_dossier_prune("nowhere.md")


class TestBuildDossierSetLanguage:
    def test_it_returns_the_tag_and_the_file_it_wrote(self, draft):
        dossier.init(draft, "survey")
        payload = _language.build_dossier_set_language(str(draft), "en-GB")
        scope = dossier.dossier_dir(draft) / dossier.SCOPE_MD
        command = shlex.join(
            ["python", "-m", "chitragupta.draft", "dossier", "set-language", str(draft), "en-GB"]
            + ["--json"]
        )
        assert payload == {
            **envelope.envelope("draft dossier set-language", command),
            "language": "en-GB",
            "scope": str(scope),
            "notes": [],
        }

    def test_a_bad_tag_is_a_refusal_with_exit_1(self, draft):
        dossier.init(draft, "survey")
        with pytest.raises(Refusal, match="BCP-47") as caught:
            _language.build_dossier_set_language(str(draft), "nonsense!")
        assert type(caught.value) is Refusal and caught.value.exit_code == 1

    @pytest.mark.parametrize("tag", ["en-GB\n", "en-GB\n- genre: tutorial"])
    def test_a_tag_with_a_line_break_is_refused(self, draft, tag):
        dossier.init(draft, "survey")
        with pytest.raises(Refusal, match="BCP-47"):
            _language.build_dossier_set_language(str(draft), tag)

    def test_no_dossier_is_not_found(self, draft):
        with pytest.raises(NotFound, match="dossier init"):
            _language.build_dossier_set_language(str(draft), "en-GB")


class TestBuildDossierList:
    def test_no_dossiers_is_an_empty_list(self, isolated_config):
        payload = dossier.build_dossier_list()
        assert payload == {
            "verb": "draft dossier list",
            "command": "python -m chitragupta.draft dossier list --json",
            "version": envelope.version(),
            "dossiers_dir": str(config.DOSSIERS_DIR),
            "relpath": dossier.draft_relpath(config.DOSSIERS_DIR),
            "dossiers": [],
            "notes": [],
        }

    def test_each_dossier_says_whether_its_draft_is_missing(self, draft):
        dossier.init(draft, "survey")
        orphan = config.DRAFTS_DIR / "gone.md"
        orphan.write_text("# x\n", encoding="utf-8")
        dossier.init(orphan, "survey")
        orphan.unlink()
        os.utime(draft, (0, 1_767_225_600))
        assert dossier.build_dossier_list()["dossiers"] == [
            {
                "name": "dt-for-engineers/survey",
                "draft_missing": False,
                "draft": dossier.draft_relpath(draft),
                "genre": "survey",
                "modified": "2026-01-01T00:00:00Z",
                "folders": ["dt-for-engineers"],
                "title": "A survey",
                "style": None,
            },
            {
                "name": "gone",
                "draft_missing": True,
                "draft": None,
                "genre": "survey",
                "modified": None,
                "folders": [],
                "title": None,
                "style": None,
            },
        ]

    def test_a_dossier_without_a_genre_line_has_none(self, draft):
        dossier.init(draft, "survey")
        scope = dossier.dossier_dir(draft) / dossier.SCOPE_MD
        scope.write_text("# Scope\n", encoding="utf-8")
        (entry,) = dossier.build_dossier_list()["dossiers"]
        assert entry["genre"] is None

    def test_a_tex_draft_is_named_by_its_own_suffix(self, isolated_config, monkeypatch, tmp_path):
        monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path.resolve())
        chapter = config.DRAFTS_DIR / "thesis" / "background.tex"
        chapter.parent.mkdir(parents=True)
        chapter.write_text("\\section{Background}\n", encoding="utf-8")
        dossier.init(chapter, "thesis-chapter")
        (entry,) = dossier.build_dossier_list()["dossiers"]
        assert entry["draft"] == "content/drafts/thesis/background.tex"
        assert entry["genre"] == "thesis-chapter"
        assert entry["modified"].endswith("Z")
        assert entry["folders"] == ["thesis"]
        assert entry["title"] == "Background"

    def test_a_nested_dossier_has_every_folder_above_it(self, isolated_config):
        nested = config.DRAFTS_DIR / "dt-book" / "part-1" / "ch-01.md"
        nested.parent.mkdir(parents=True)
        nested.write_text("no heading\n", encoding="utf-8")
        dossier.init(nested, "textbook-chapter")
        (entry,) = dossier.build_dossier_list()["dossiers"]
        assert entry["folders"] == ["dt-book", "part-1"]
        assert entry["title"] == "ch-01"


class TestBuildDossierExport:
    def test_it_returns_the_archive_its_count_and_size(self, draft, tmp_path):
        dossier.init(draft, "survey")
        out = tmp_path / "b.tar.gz"
        payload = archive.build_dossier_export([], out=str(out))
        assert payload == {
            "verb": "draft dossier export",
            "command": shlex.join(
                ["python", "-m", "chitragupta.draft", "dossier", "export", "--out", str(out)]
                + ["--json"]
            ),
            "version": envelope.version(),
            "archive": str(out),
            "count": 9,
            "size": out.stat().st_size,
            "tokens_lines": 0,
            "notes": [],
        }

    def test_the_default_name_carries_the_names_and_the_date(self, draft, tmp_path, monkeypatch):
        dossier.init(draft, "survey")
        monkeypatch.chdir(tmp_path)
        payload = archive.build_dossier_export(["dt-for-engineers/survey"])
        assert payload["archive"].startswith("drafts-dt-for-engineers-survey-")
        assert (tmp_path / payload["archive"]).is_file()

    def test_nothing_to_export_is_a_refusal(self, isolated_config, tmp_path):
        with pytest.raises(DossierError, match="Nothing to export"):
            archive.build_dossier_export([], out=str(tmp_path / "b.tar.gz"))


class TestBuildDossierRestore:
    def test_a_dry_run_lists_new_and_overwritten_files(self, draft, tmp_path):
        out = tmp_path / "b.tar.gz"
        archive.export([], out)
        draft.write_text("mine", encoding="utf-8")
        payload = archive.build_dossier_restore(str(out))
        command = f"python -m chitragupta.draft dossier restore {shlex.quote(str(out))} --json"
        assert payload == {
            **envelope.envelope("draft dossier restore", command),
            "archive": str(out),
            "content_dir": dossier.draft_relpath(config.CONTENT_DIR),
            "performed": False,
            "saved": None,
            "new": [],
            "overwrite": [dossier.draft_relpath(draft)],
            "joined": [],
            "tokens_add": 0,
            "tokens_present": 0,
            "notes": [_saved.will_save(["drafts/dt-for-engineers/survey.md"])],
        }

    def test_force_restores(self, draft, tmp_path):
        out = tmp_path / "b.tar.gz"
        archive.export([], out)
        draft.unlink()
        payload = archive.build_dossier_restore(str(out), force=True)
        assert payload["performed"] is True and payload["new"] == [dossier.draft_relpath(draft)]
        assert draft.is_file()

    def test_a_missing_archive_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such archive: nope.tar.gz"):
            archive.build_dossier_restore("nope.tar.gz")

    def test_a_file_that_is_not_a_tarball_is_a_dossier_refusal(self, isolated_config, tmp_path):
        junk = tmp_path / "junk.tar.gz"
        junk.write_bytes(b"this is not a gzip stream")
        with pytest.raises(DossierError) as caught:
            archive.build_dossier_restore(str(junk))
        assert isinstance(caught.value.__cause__, tarfile.TarError)
        assert str(caught.value).endswith(str(caught.value.__cause__))
