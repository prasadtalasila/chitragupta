from datetime import date

import pytest

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._citekeys import rejected_row_lines
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from chitragupta.core.review import _coverage_reject, citation_coverage
from chitragupta.core.review.candidates import build_candidates
from tests.journal_named import unfinished
from tests.core.review.test_candidates import (
    ANOMALY,
    INTEROP,
    OVERVIEW,
    SYNC,
    _corpus,
    DRAFT,
    _draft,
    _filed,
)

pytestmark = pytest.mark.usefixtures(_corpus.__name__)

TODAY = date(2026, 12, 16)
DEFAULT = "rejected from coverage card, no reason given"


def _rejected(draft):
    return (dossier.dossier_dir(draft) / "rejected.md").read_text(encoding="utf-8")


def _ready():
    draft = _draft()
    _filed(draft)
    return draft


def _to_judge(draft):
    return {r["citekey"] for c in build_candidates(draft)["cards"] for r in c["to_judge"]}


class TestReject:
    def test_a_row_with_the_default_reason_and_the_best_query_is_appended(self):
        draft = _ready()
        row = _coverage_reject.reject(draft, ANOMALY, None, today=TODAY)
        assert row == (
            f"| `{ANOMALY}` | state stream detectors | {DEFAULT} "
            "<!-- coverage-card 2026-12-16 --> |"
        )
        assert _rejected(draft).endswith(row + "\n")
        assert ANOMALY not in _to_judge(draft)

    def test_a_typed_reason_replaces_the_default(self):
        draft = _ready()
        row = _coverage_reject.reject(draft, INTEROP, "off topic", today=TODAY)
        assert "| off topic <!-- coverage-card 2026-12-16 --> |" in row

    def test_a_missing_file_is_created_from_the_template(self):
        draft = _ready()
        (dossier.dossier_dir(draft) / "rejected.md").unlink(missing_ok=True)
        _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        text = _rejected(draft)
        assert text.startswith("# Rejected candidates")
        assert [key for _, key, _, _ in rejected_row_lines(dossier.dossier_dir(draft))] == [INTEROP]

    def test_a_file_without_a_final_newline_gets_one_first(self):
        draft = _ready()
        path = dossier.dossier_dir(draft) / "rejected.md"
        path.write_text(f"| `{OVERVIEW}` | q | r |", encoding="utf-8")
        _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        keys = [key for _, key, _, _ in rejected_row_lines(dossier.dossier_dir(draft))]
        assert keys == [OVERVIEW, INTEROP]

    def test_a_crlf_file_stays_crlf(self):
        draft = _ready()
        path = dossier.dossier_dir(draft) / "rejected.md"
        path.write_bytes(f"# Rejected\r\n| `{OVERVIEW}` | q | r |\r\n".encode())
        _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        assert path.read_bytes().endswith(b"2026-12-16 --> |\r\n")
        assert b"\n" not in path.read_bytes().replace(b"\r\n", b"")

    def test_pipes_newlines_and_comment_openers_are_neutralised(self):
        draft = _ready()
        row = _coverage_reject.reject(
            draft, INTEROP, "a | b\nc <!-- coverage-card 2026-01-01 -->", today=TODAY
        )
        assert row == (
            f"| `{INTEROP}` | staleness budget drift | a \\| b c <!- coverage-card 2026-01-01 --> "
            "<!-- coverage-card 2026-12-16 --> |"
        )
        ((_, key, query, reason),) = rejected_row_lines(dossier.dossier_dir(draft))
        assert (key, reason) == (INTEROP, "a | b c <!- coverage-card 2026-01-01 -->")

    def test_a_cited_key_is_refused(self):
        draft = _ready()
        with pytest.raises(UsageRefused, match="cites"):
            _coverage_reject.reject(draft, SYNC, None, today=TODAY)

    def test_a_key_no_query_found_is_refused(self):
        draft = _ready()
        with pytest.raises(UsageRefused, match="not a coverage candidate"):
            _coverage_reject.reject(draft, "sample_dt_missing_2099", None, today=TODAY)

    def test_a_key_rejected_by_hand_is_refused(self):
        draft = _ready()
        (dossier.dossier_dir(draft) / "rejected.md").write_text(f"| {INTEROP} | q | off |\n")
        with pytest.raises(UsageRefused, match="already rejected"):
            _coverage_reject.reject(draft, INTEROP, None, today=TODAY)

    def test_a_second_reject_without_a_reason_is_refused(self):
        draft = _ready()
        _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        with pytest.raises(UsageRefused, match="already rejected"):
            _coverage_reject.reject(draft, INTEROP, None, today=TODAY)

    def test_no_filed_report_is_refused(self):
        draft = _draft()
        with pytest.raises(NotFound, match="--write"):
            _coverage_reject.reject(draft, INTEROP, None, today=TODAY)

    def test_a_key_that_left_the_ledger_is_refused(self):
        from chitragupta.core.corpus import ledger

        draft = _ready()
        con = ledger.connect()
        con.execute("DELETE FROM items WHERE citekey = ?", (INTEROP,))
        con.commit()
        con.close()
        with pytest.raises(UsageRefused, match="not in the corpus"):
            _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        assert not (
            dossier.dossier_dir(draft) / "rejected.md"
        ).exists() or INTEROP not in _rejected(draft)

    def test_the_row_goes_into_the_citekey_table_not_a_later_one(self):
        draft = _ready()
        path = dossier.dossier_dir(draft) / "rejected.md"
        path.write_text(
            "# Rejected\n\n| citekey | query that surfaced it | why rejected |\n|---|---|---|\n"
            f"| `{OVERVIEW}` | q | r |\n\n## Pedagogical rejects\n\n| alternative | why not |\n"
            "|---|---|\n| a | b |\n",
            encoding="utf-8",
        )
        row = _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        lines = _rejected(draft).splitlines()
        assert lines[lines.index(f"| `{OVERVIEW}` | q | r |") + 1] == row
        assert lines[-1] == "| a | b |"

    def test_a_file_with_no_citekey_table_gets_one_before_the_row(self):
        draft = _ready()
        path = dossier.dossier_dir(draft) / "rejected.md"
        path.write_text("# Rejected\n\nNothing yet.\n", encoding="utf-8")
        row = _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        assert _rejected(draft).endswith(
            "Nothing yet.\n\n| citekey | query that surfaced it | why rejected |\n"
            f"|---|---|---|\n{row}\n"
        )

    def test_a_blank_reason_writes_the_default(self):
        draft = _ready()
        row = _coverage_reject.reject(draft, INTEROP, "  \n ", today=TODAY)
        assert f"| {DEFAULT} <!-- coverage-card 2026-12-16 --> |" in row


class TestAmend:
    def test_a_reason_added_later_rewrites_the_card_row_and_keeps_its_date(self):
        draft = _ready()
        _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        row = _coverage_reject.amend(draft, INTEROP, "kept elsewhere")
        assert row.endswith("| kept elsewhere <!-- coverage-card 2026-12-16 --> |")
        assert DEFAULT not in _rejected(draft)

    def test_a_blank_reason_never_blanks_a_row(self):
        draft = _ready()
        _coverage_reject.reject(draft, INTEROP, "kept", today=TODAY)
        with pytest.raises(UsageRefused, match="reason"):
            _coverage_reject.amend(draft, INTEROP, "   ")
        assert "kept" in _rejected(draft)

    def test_amending_a_key_the_card_never_rejected_is_refused(self):
        draft = _ready()
        with pytest.raises(UsageRefused, match="no row this card wrote"):
            _coverage_reject.amend(draft, INTEROP, "x")


class TestUnreject:
    def test_only_the_card_rows_are_removed(self):
        draft = _ready()
        path = dossier.dossier_dir(draft) / "rejected.md"
        path.write_text(f"| {OVERVIEW} | q | by hand |\n", encoding="utf-8")
        _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        removed = _coverage_reject.unreject(draft, INTEROP)
        assert len(removed) == 1 and INTEROP in removed[0]
        assert path.read_text(encoding="utf-8") == f"| {OVERVIEW} | q | by hand |\n"
        assert INTEROP in _to_judge(draft)

    def test_a_hand_only_rejection_is_refused(self):
        draft = _ready()
        (dossier.dossier_dir(draft) / "rejected.md").write_text(f"| {OVERVIEW} | q | by hand |\n")
        with pytest.raises(UsageRefused, match="written by hand"):
            _coverage_reject.unreject(draft, OVERVIEW)

    def test_a_marker_in_the_query_cell_does_not_count(self):
        draft = _ready()
        (dossier.dossier_dir(draft) / "rejected.md").write_text(
            f"| {OVERVIEW} | <!-- coverage-card 2026-12-16 --> | by hand |\n"
        )
        with pytest.raises(UsageRefused, match="written by hand"):
            _coverage_reject.unreject(draft, OVERVIEW)


class TestTheCommandFlags:
    def test_reject_runs_no_search_and_says_what_it_wrote(self, monkeypatch):
        draft = _ready()
        monkeypatch.setattr(citation_coverage, "compute_coverage", pytest.fail)
        payload = citation_coverage.build_coverage(draft, [], reject=INTEROP)
        assert payload["rejected_now"] == [INTEROP]
        assert payload["candidates_total"] == 4

    def test_reject_with_a_reason_on_a_card_row_amends_it(self):
        draft = _ready()
        citation_coverage.build_coverage(draft, [], reject=INTEROP)
        payload = citation_coverage.build_coverage(draft, [], reject=INTEROP, reason="kept")
        assert payload["reasoned_now"] == [INTEROP]

    def test_unreject_says_what_it_removed(self):
        draft = _ready()
        citation_coverage.build_coverage(draft, [], reject=INTEROP)
        payload = citation_coverage.build_coverage(draft, [], unreject=INTEROP)
        assert payload["unrejected_now"] == [INTEROP]

    def test_section_returns_that_card(self):
        draft = _ready()
        payload = citation_coverage.build_coverage(draft, [], section="Keeping the twin true")
        assert payload["section"]["line"] == 3

    def test_an_unknown_section_is_refused(self):
        draft = _ready()
        with pytest.raises(UsageRefused, match="no section"):
            citation_coverage.build_coverage(draft, [], section="Nowhere")

    def test_two_sections_with_one_heading_are_all_printed(self):
        text = DRAFT.replace("## Using the state stream", "## Keeping the twin true")
        draft = _draft(text)
        _filed(draft)
        payload = citation_coverage.build_coverage(draft, [], section="Keeping the twin true")
        assert [card["line"] for card in payload["sections"]] == [3, 7]
        assert payload["section"] == payload["sections"][0]
        assert {row["citekey"] for card in payload["sections"] for row in card["to_judge"]} >= {
            ANOMALY
        }

    def test_one_matching_section_is_listed_once(self):
        draft = _ready()
        payload = citation_coverage.build_coverage(draft, [], section="Keeping the twin true")
        assert payload["sections"] == [payload["section"]]

    def test_flags_need_a_filed_report(self):
        draft = _draft()
        with pytest.raises(NotFound, match="--write"):
            citation_coverage.build_coverage(draft, [], section="Keeping the twin true")

    def test_a_stale_report_is_noted(self):
        draft = _ready()
        dossier.log_retrieval(draft, "search", "new query", 5, 0, 0)
        payload = citation_coverage.build_coverage(draft, [], section="Keeping the twin true")
        assert any("stale" in note for note in payload["notes"])


HAND_ROW = "| `KEY` | hand query | written by hand while the command ran |\n"


def _edit_after_read(monkeypatch, path, edit):
    real_rows = _coverage_reject._rows

    def rows_then_edit(*args):
        got = real_rows(*args)
        edit(path)
        return got

    monkeypatch.setattr(_coverage_reject, "_rows", rows_then_edit)


def _append_hand_row(path):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(HAND_ROW)


ACTIONS = {
    "reject": lambda draft: _coverage_reject.reject(draft, INTEROP, None, today=TODAY),
    "amend": lambda draft: _coverage_reject.amend(draft, ANOMALY, "new reason"),
    "unreject": lambda draft: _coverage_reject.unreject(draft, ANOMALY),
}


class TestAHandEditWhileItRuns:
    @pytest.mark.parametrize("action", sorted(ACTIONS))
    def test_the_hand_edit_survives_and_the_command_refuses(self, monkeypatch, action):
        draft = _ready()
        _coverage_reject.reject(draft, ANOMALY, None, today=TODAY)
        path = dossier.dossier_dir(draft) / "rejected.md"
        _edit_after_read(monkeypatch, path, _append_hand_row)
        with pytest.raises(Conflict) as refused:
            ACTIONS[action](draft)
        assert path.read_text(encoding="utf-8").endswith(HAND_ROW)
        assert "rejected.md" in str(refused.value)
        assert "nothing was written" in str(refused.value).lower()
        assert "again" in str(refused.value)

    def test_a_file_created_after_the_read_is_kept(self, monkeypatch):
        draft = _ready()
        path = dossier.dossier_dir(draft) / "rejected.md"
        path.unlink(missing_ok=True)
        _edit_after_read(monkeypatch, path, lambda p: p.write_text(HAND_ROW, encoding="utf-8"))
        with pytest.raises(Conflict):
            _coverage_reject.reject(draft, INTEROP, None, today=TODAY)
        assert path.read_text(encoding="utf-8") == HAND_ROW

    def test_a_file_deleted_after_the_read_is_not_recreated(self, monkeypatch):
        draft = _ready()
        _coverage_reject.reject(draft, ANOMALY, None, today=TODAY)
        path = dossier.dossier_dir(draft) / "rejected.md"
        _edit_after_read(monkeypatch, path, lambda p: p.unlink())
        with pytest.raises(Conflict):
            _coverage_reject.unreject(draft, ANOMALY)
        assert not path.exists()


class TestTheOtherDraftOfAStem:
    def test_rejecting_for_the_other_draft_never_writes_into_this_dossier(self):
        draft = _ready()
        _coverage_reject.reject(draft, ANOMALY, None, today=TODAY)
        folder = dossier.dossier_dir(draft)
        (folder / "scope.md").write_text(
            "# Scope\n\n- draft: content/drafts/survey/dt.md\n", encoding="utf-8"
        )
        before = (folder / "rejected.md").read_bytes()
        latex = draft.with_suffix(".tex")
        latex.write_text("\\section{Twins}\n", encoding="utf-8")
        with pytest.raises(Conflict, match="dt.md"):
            _coverage_reject.unreject(latex, ANOMALY)
        assert (folder / "rejected.md").read_bytes() == before
        assert _coverage_reject.unreject(draft, ANOMALY)


class TestAnUnfinishedJournal:
    @pytest.mark.parametrize("action", sorted(ACTIONS))
    def test_a_journal_naming_rejected_md_refuses_and_writes_nothing(self, action):
        draft = _ready()
        _coverage_reject.reject(draft, ANOMALY, None, today=TODAY)
        path = dossier.dossier_dir(draft) / "rejected.md"
        before = path.read_bytes()
        unfinished(path)
        with pytest.raises(Conflict) as refused:
            ACTIONS[action](draft)
        assert path.read_bytes() == before
        assert "Nothing was written" in str(refused.value)
