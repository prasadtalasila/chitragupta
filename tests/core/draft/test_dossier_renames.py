import json
import shutil

import pytest

from chitragupta.core import _journal_steps
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _drift, _renames
from chitragupta.core.refusals import Conflict
from tests.conftest import seed_renames as _seed


@pytest.fixture
def draft(renames_draft):
    return renames_draft


class TestFinal:
    RENAMES = {"a": ("b", "pdf_hash", True), "b": ("c", "cg-renames", False)}

    def test_chain_resolves_to_the_final_key(self):
        assert _renames.final(self.RENAMES, "a") == ("c", False)
        assert _renames.final(self.RENAMES, "b") == ("c", False)

    def test_a_key_with_no_rename(self):
        assert _renames.final(self.RENAMES, "c") is None

    def test_cycle_is_reported_not_looped(self):
        assert _renames.final({"a": ("b", "x", True), "b": ("a", "x", True)}, "a") is None


class TestStatus:
    def test_renamed_is_listed_and_not_missing(self, draft):
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        report = _drift.drift(dossier.dossier_dir(draft))
        assert report.renamed == {
            "old_2023": {"new": "new_2023", "same_pdf": True, "sections": ["1. First"]}
        }
        assert "old_2023" not in report.missing
        assert report.clean is False
        assert report.as_dict()["renamed"] == report.renamed

    def test_a_key_cited_only_in_the_draft_is_listed(self, draft):
        (dossier.dossier_dir(draft) / "evidence.md").write_text("# Kept evidence\n")
        (dossier.dossier_dir(draft) / "sections.md").write_text("# Sections\n")
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        report = _drift.drift(dossier.dossier_dir(draft))
        assert report.renamed == {"old_2023": {"new": "new_2023", "same_pdf": True, "sections": []}}

    def test_a_rename_to_a_key_the_ledger_lacks_stays_missing(self, draft):
        _seed([], [("old_2023", "new_2023", True)])
        report = _drift.drift(dossier.dossier_dir(draft))
        assert report.renamed == {}
        assert "old_2023" in report.missing

    def test_a_cycle_stays_missing(self, draft):
        _seed([], [("old_2023", "x_2023", True), ("x_2023", "old_2023", True)])
        report = _drift.drift(dossier.dossier_dir(draft))
        assert report.renamed == {} and "old_2023" in report.missing


class TestStaleBeforeThePrune:
    def test_a_stale_key_the_dossier_declares_is_missing(self, draft):
        _seed(["old_2023"], [], stale=["old_2023"])
        report = _drift.drift(dossier.dossier_dir(draft))
        assert report.missing == {"old_2023": ["1. First"]}

    def test_a_stale_key_cited_only_in_the_draft_is_missing(self, draft):
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text("# Kept evidence\n")
        (target / "sections.md").write_text("# Sections\n")
        _seed(["old_2023"], [], stale=["old_2023"])
        assert _drift.drift(target).missing == {"old_2023": []}

    def test_a_stale_target_is_not_a_rename(self, draft):
        _seed(["new_2023"], [("old_2023", "new_2023", True)], stale=["new_2023"])
        report = _drift.drift(dossier.dossier_dir(draft))
        assert report.renamed == {} and "old_2023" in report.missing
        with pytest.raises(DossierError, match="new_2023 is not citable"):
            _renames.apply_renames(draft)

    def test_corpus_stale_reads_as_none_without_a_ledger(self, isolated_config):
        assert _drift.Corpus([]).stale == set()


class TestApply:
    def test_swaps_bounded_matches_in_four_files(self, draft):
        (dossier.dossier_dir(draft) / "rejected.md").write_text("| `old_2023` | q | off |\n")
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        applied = _renames.apply_renames(draft).renamed
        assert [(a.old, a.new, a.same_pdf) for a in applied] == [("old_2023", "new_2023", True)]
        target = dossier.dossier_dir(draft)
        assert "[@new_2023] shows, not [@old_2023b]" in draft.read_text()
        assert (target / "rejected.md").read_text() == ""
        for name in ("evidence.md", "sections.md"):
            text = (target / name).read_text()
            assert "new_2023" in text and "old_2023" not in text
        assert sorted(applied[0].files) == sorted(
            [str(draft), *(str(target / n) for n in ("evidence.md", "rejected.md", "sections.md"))]
        )

    @pytest.mark.parametrize("named", ["", "evidence.md", "revisions.md"])
    def test_apply_renames_is_refused_while_a_carry_names_the_draft(self, draft, named):
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        target = dossier.dossier_dir(draft)
        path = target / named if named else draft
        folder = _journal_steps.journal_dir()
        folder.mkdir(exist_ok=True)
        step = {"op": "write", "path": _journal_steps._relative(path)}
        (folder / "tx.committed.json").write_text(json.dumps({"steps": [step]}), encoding="utf-8")
        before = {p: p.read_bytes() for p in [draft, *target.iterdir()] if p.is_file()}
        with pytest.raises(Conflict, match="still has files to place here"):
            _renames.apply_renames(draft)
        assert {p: p.read_bytes() for p in [draft, *target.iterdir()] if p.is_file()} == before

    def test_logs_a_revision(self, draft):
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        _renames.apply_renames(draft)
        log = (dossier.dossier_dir(draft) / "revisions.md").read_text()
        assert "apply-renames: old_2023 -> new_2023" in log
        assert "Sections: 1. First" in log

    def test_refuses_a_target_absent_from_the_ledger_and_writes_nothing(self, draft):
        _seed([], [("old_2023", "new_2023", True)])
        before = draft.read_text()
        with pytest.raises(DossierError, match="new_2023 is not citable"):
            _renames.apply_renames(draft)
        assert draft.read_text() == before

    def test_refuses_a_cycle(self, draft):
        _seed([], [("old_2023", "x_2023", True), ("x_2023", "old_2023", True)])
        with pytest.raises(DossierError, match="cycle"):
            _renames.apply_renames(draft)

    def test_nothing_to_apply(self, draft):
        _seed(["other_2023"], [])
        assert _renames.apply_renames(draft) == ([], [])
        assert "apply-renames" not in (dossier.dossier_dir(draft) / "revisions.md").read_text()

    def test_a_draft_only_citation_logs_no_sections_line(self, draft):
        target = dossier.dossier_dir(draft)
        (target / "evidence.md").write_text("# Kept evidence\n")
        (target / "sections.md").write_text("# Sections\n")
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        _renames.apply_renames(draft)
        log = (target / "revisions.md").read_text()
        assert "Sections:" not in log.split("apply-renames: old_2023 -> new_2023")[1]

    def test_corpus_renames_read_as_none_without_a_ledger(self, isolated_config):
        assert _drift.Corpus([]).renames == {}

    def test_a_draft_that_does_not_exist_is_refused(self, draft):
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        with pytest.raises(DossierError, match="no draft at"):
            _renames.apply_renames(draft.with_name("typo.md"))

    def test_without_a_ledger(self, draft):
        with pytest.raises(DossierError, match="sync"):
            _renames.apply_renames(draft)


class TestNoDossier:
    def test_is_refused_before_anything_is_written(self, draft):
        shutil.rmtree(dossier.dossier_dir(draft))
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        before = draft.read_bytes()
        with pytest.raises(DossierError, match="no dossier for .*run `dossier init` first"):
            _renames.apply_renames(draft)
        assert draft.read_bytes() == before
        assert not dossier.dossier_dir(draft).exists()
        assert not list(draft.parent.glob("*.tmp-*"))

    def test_is_reported_before_a_missing_ledger(self, draft):
        shutil.rmtree(dossier.dossier_dir(draft))
        with pytest.raises(DossierError, match="no dossier for"):
            _renames.apply_renames(draft)

    def test_the_builder_refuses_too(self, draft):
        shutil.rmtree(dossier.dossier_dir(draft))
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        before = draft.read_bytes()
        with pytest.raises(DossierError, match="no dossier for"):
            _renames.build_dossier_apply_renames(str(draft))
        assert draft.read_bytes() == before


class TestAllOrNothingWrites:
    def test_a_failed_write_changes_nothing(self, draft, monkeypatch):
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        target = dossier.dossier_dir(draft)
        files = [draft, target / "evidence.md", target / "sections.md", target / "revisions.md"]
        before = {path: path.read_bytes() for path in files}
        real = type(draft).write_text

        def fail_on_sections(self, *args, **kwargs):
            if "sections.md" in self.name:
                raise OSError(28, "No space left on device")
            return real(self, *args, **kwargs)

        monkeypatch.setattr(type(draft), "write_text", fail_on_sections)
        with pytest.raises(DossierError, match="nothing was changed"):
            _renames.apply_renames(draft)
        assert {path: path.read_bytes() for path in files} == before
        assert not list(target.glob("*.tmp-*")) and not list(draft.parent.glob("*.tmp-*"))

    def test_a_file_that_is_not_utf8_is_refused(self, draft):
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        (dossier.dossier_dir(draft) / "evidence.md").write_bytes(b"## `old_2023`\n\xff\xfe\n")
        with pytest.raises(DossierError, match="not UTF-8"):
            _renames.apply_renames(draft)
        assert "[@old_2023]" in draft.read_text()


class TestCitekeyBoundary:
    @pytest.mark.parametrize(
        "text",
        [
            "[@smith2020.v2]",
            "@smith+smith2020",
            "[@smith2020-b]",
            "[@xsmith2020]",
            "naïvesmith2020",
        ],
    )
    def test_never_matches_inside_a_longer_key(self, text):
        from chitragupta.core.citekey_safety import citekey_pattern

        assert citekey_pattern("smith2020").search(text) is None

    @pytest.mark.parametrize(
        "text",
        [
            "[@smith2020]",
            "see @smith2020.",
            "@smith2020, and",
            "\\citep{a, smith2020}",
            "## `smith2020`",
            "(@smith2020; @b)",
            "smith2020...",
        ],
    )
    def test_matches_a_whole_key(self, text):
        from chitragupta.core.citekey_safety import citekey_pattern

        assert citekey_pattern("smith2020").search(text) is not None

    def test_apply_leaves_a_longer_key_alone(self, draft):
        draft.write_text("As [@old_2023.v2] and [@old_2023].\n", encoding="utf-8")
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        _renames.apply_renames(draft)
        assert draft.read_text() == "As [@old_2023.v2] and [@new_2023].\n"


class TestPartialApply:
    def test_good_swaps_apply_and_the_refused_one_is_reported(self, draft):
        draft.write_text("[@old_2023] and [@other_2020].\n", encoding="utf-8")
        _seed(["fine_2020"], [("old_2023", "gone_2023", True), ("other_2020", "fine_2020", True)])
        with pytest.raises(_renames.RenamesRefused) as exc:
            _renames.apply_renames(draft)
        assert [(a.old, a.new) for a in exc.value.applied.renamed] == [("other_2020", "fine_2020")]
        assert "old_2023" in exc.value.refused and "gone_2023" in exc.value.refused["old_2023"]
        assert draft.read_text() == "[@old_2023] and [@fine_2020].\n"

    def test_a_target_that_is_not_parsed_is_refused(self, draft):
        _seed([], [("old_2023", "new_2023", True)])
        con = ledger.connect()
        try:
            con.execute(
                "INSERT INTO items (citekey, status, last_synced) "
                "VALUES ('new_2023', 'no_pdf', 'x')"
            )
            con.commit()
        finally:
            con.close()
        with pytest.raises(DossierError, match="new_2023 is not citable"):
            _renames.apply_renames(draft)


DUPLICATE_ROW = (
    "| `new_2023-1` | Introduction | duplicate ledger entry of `new_2023`; "
    "cite the canonical key, never the suffixed copy |\n"
)
KEPT_ROW = "| `dropped_2020` | digital twin | off topic |\n"


def _rejected(draft):
    return (dossier.dossier_dir(draft) / "rejected.md").read_text()


def _write(draft, *, text, evidence, rejected):
    target = dossier.dossier_dir(draft)
    draft.write_text(text, encoding="utf-8")
    (target / "evidence.md").write_text(evidence, encoding="utf-8")
    (target / "sections.md").write_text("# Sections\n", encoding="utf-8")
    (target / "rejected.md").write_text(rejected, encoding="utf-8")


class TestRejectedDuplicate:
    def test_a_row_rejecting_the_duplicate_of_a_cited_key_is_dropped(self, draft):
        _write(
            draft,
            text="As [@new_2023] shows.\n",
            evidence="## `new_2023`\n\nWhy.\n",
            rejected=DUPLICATE_ROW + KEPT_ROW,
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        applied = _renames.apply_renames(draft)
        assert [(a.old, a.new) for a in applied.renamed] == [("new_2023-1", "new_2023")]
        assert applied.renamed[0].files == (str(dossier.dossier_dir(draft) / "rejected.md"),)
        assert applied.dropped == ["new_2023-1"]
        assert _rejected(draft) == KEPT_ROW
        log = (dossier.dossier_dir(draft) / "revisions.md").read_text()
        assert (
            "Removed from rejected.md, as the draft cites or keeps their new key: new_2023-1" in log
        )

    def test_an_evidence_block_alone_counts_as_kept(self, draft):
        _write(
            draft, text="No citation.\n", evidence="## `new_2023`\n\nWhy.\n", rejected=DUPLICATE_ROW
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == ""

    def test_a_citation_in_the_draft_alone_counts_as_kept(self, draft):
        _write(draft, text="As [@new_2023] shows.\n", evidence="# Kept\n", rejected=DUPLICATE_ROW)
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == ""

    def test_a_cited_old_key_carries_its_rejection_away_too(self, draft):
        _write(
            draft,
            text="As [@old_2023].\n",
            evidence="# Kept\n",
            rejected="| `old_2023` | q | r |\n",
        )
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == "" and draft.read_text() == "As [@new_2023].\n"

    def test_a_key_sharing_a_row_keeps_its_rejection(self, draft):
        _write(
            draft,
            text="As [@new_2023].\n",
            evidence="# Kept\n",
            rejected="| `new_2023-1`, `dropped_2020` | q | r |\n",
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == "| `dropped_2020` | q | r |\n"

    def test_a_bare_key_sharing_a_row_keeps_the_other_rejection(self, draft):
        _write(
            draft,
            text="As [@new_2023].\n",
            evidence="# Kept\n",
            rejected="| new_2023-1 (dup), dropped_2020 | q | r |\n",
        )
        _seed(["new_2023", "dropped_2020"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == "| dropped_2020 | q | r |\n"

    def test_a_bare_only_row_for_a_kept_duplicate_is_dropped(self, draft):
        _write(
            draft,
            text="As [@new_2023].\n",
            evidence="# Kept\n",
            rejected="| new_2023-1 / new_2023-2 | q | r |\n" + KEPT_ROW,
        )
        _seed(
            ["new_2023", "dropped_2020"],
            [("new_2023-1", "new_2023", False), ("new_2023-2", "new_2023", False)],
        )
        _renames.apply_renames(draft)
        assert _rejected(draft) == KEPT_ROW

    def test_a_card_rejection_keeps_its_marker_through_a_rename(self, draft):
        row = "| `old_2023` | q | off topic <!-- coverage-card 2026-12-16 --> |\n"
        _write(draft, text="No citation.\n", evidence="# Kept\n", rejected=row)
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == row.replace("old_2023", "new_2023")

    def test_a_canonical_key_that_is_only_rejected_is_renamed(self, draft):
        _write(
            draft,
            text="No citation.\n",
            evidence="# Kept\n",
            rejected="| `new_2023` | q | r |\n" + DUPLICATE_ROW,
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft).count("| `new_2023` |") == 2
        assert (
            "Removed from rejected.md"
            not in (dossier.dossier_dir(draft) / "revisions.md").read_text()
        )

    def test_a_key_new_to_the_dossier_is_renamed(self, draft):
        _write(
            draft, text="No citation.\n", evidence="# Kept\n", rejected="| `old_2023` | q | r |\n"
        )
        _seed(["new_2023"], [("old_2023", "new_2023", True)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == "| `new_2023` | q | r |\n"

    def test_prose_in_rejected_md_is_still_renamed(self, draft):
        _write(
            draft,
            text="As [@new_2023].\n",
            evidence="# Kept\n",
            rejected="# Rejected\n\nSee `new_2023-1` below.\n\n" + DUPLICATE_ROW,
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == "# Rejected\n\nSee `new_2023` below.\n\n"


class TestKeptAndRejected:
    def test_a_per_query_rejection_of_a_kept_key_stays(self, draft):
        row = "| `kept_2021` | staleness | kept for the integration theme instead |\n"
        _write(draft, text="As [@kept_2021].\n", evidence="## `kept_2021`\n", rejected=row)
        _seed(["kept_2021"], [])
        assert _renames.apply_renames(draft) == ([], [])
        assert _rejected(draft) == row

    def test_a_bare_mention_in_the_draft_is_not_a_citation(self, draft):
        _write(
            draft,
            text="We leave out new_2023 here.\n",
            evidence="# Kept\n",
            rejected=DUPLICATE_ROW,
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        assert _renames.apply_renames(draft).dropped == []
        assert "| `new_2023` | Introduction |" in _rejected(draft)

    def test_a_heading_note_is_not_a_kept_key(self, draft):
        _write(
            draft,
            text="No citation.\n",
            evidence="## `other_2020` (replaces new_2023)\n",
            rejected=DUPLICATE_ROW,
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        assert _renames.apply_renames(draft).dropped == []

    def test_a_separator_free_key_is_dropped(self, draft):
        _write(
            draft,
            text="As [@smith2020].\n",
            evidence="# Kept\n",
            rejected="| `smith2020b` | q | duplicate |\n",
        )
        _seed(["smith2020"], [("smith2020b", "smith2020", False)])
        assert _renames.apply_renames(draft).dropped == ["smith2020b"]
        assert _rejected(draft) == ""

    @pytest.mark.parametrize(
        ("cell", "left"),
        [
            ("`new_2023-1`, `dropped_2020`", "`dropped_2020`"),
            ("`dropped_2020`, `new_2023-1`", "`dropped_2020`"),
            ("`new_2023-1`, @dropped_2020 (one search)", "@dropped_2020 (one search)"),
        ],
    )
    def test_a_shared_row_keeps_the_rest_of_its_cell(self, draft, cell, left):
        _write(
            draft, text="As [@new_2023].\n", evidence="# Kept\n", rejected=f"  | {cell} | q | r |\n"
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        assert _rejected(draft) == f"  | {left} | q | r |\n"

    def test_a_latex_draft_citation_counts(self, draft):
        tex = draft.with_suffix(".tex")
        draft.rename(tex)
        dossier.dossier_dir(draft).rename(dossier.dossier_dir(tex))
        _write(tex, text="As \\citep{new_2023}.\n", evidence="# Kept\n", rejected=DUPLICATE_ROW)
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        assert _renames.apply_renames(tex).dropped == ["new_2023-1"]

    def test_a_second_run_changes_and_logs_nothing(self, draft):
        _write(draft, text="As [@new_2023].\n", evidence="# Kept\n", rejected=DUPLICATE_ROW)
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        _renames.apply_renames(draft)
        log = (dossier.dossier_dir(draft) / "revisions.md").read_text()
        assert _renames.apply_renames(draft) == ([], [])
        assert (dossier.dossier_dir(draft) / "revisions.md").read_text() == log

    def test_a_refused_rename_still_reports_what_was_dropped(self, draft):
        _write(
            draft,
            text="As [@new_2023] and [@old_2023].\n",
            evidence="# Kept\n",
            rejected=DUPLICATE_ROW,
        )
        _seed(["new_2023"], [("new_2023-1", "new_2023", False), ("old_2023", "gone_2023", True)])
        with pytest.raises(_renames.RenamesRefused) as exc:
            _renames.apply_renames(draft)
        assert exc.value.applied.dropped == ["new_2023-1"]
        assert _rejected(draft) == ""

    def test_the_payload_names_the_removed_key(self, draft):
        _write(draft, text="As [@new_2023].\n", evidence="# Kept\n", rejected=DUPLICATE_ROW)
        _seed(["new_2023"], [("new_2023-1", "new_2023", False)])
        assert _renames.build_dossier_apply_renames(str(draft))["dropped"] == ["new_2023-1"]
