import re
import shutil

from chitragupta.core import config
from chitragupta.core.draft.dossier import _citekeys, _discover_rows

SURVEY = "dt-overview/survey"


def test_rejected_rows_keeps_every_row(project):
    assert _citekeys.rejected_rows(project / SURVEY) == [
        (
            "sample_std_interop_2021",
            "digital twin synchronisation staleness",
            "surfaced for this query but says nothing about staleness; "
            "kept for the integration theme instead",
        )
    ]


def test_collect_kept_and_rejected_for_one_key(project):
    got = _discover_rows.collect().judgements
    verdicts = sorted(
        j.verdict for j in got if j.draft == SURVEY and j.citekey == "sample_std_interop_2021"
    )
    assert verdicts == ["kept", "rejected"]
    assert all(j.in_ledger is True for j in got)


def test_collect_tex_draft_attributes_both_keys(project):
    draft = config.DRAFTS_DIR / "dt-overview" / "trust-chapter.tex"
    cited = set(re.findall(r"\\cite[pt]?\{([^}]*)\}", draft.read_text()))
    wanted = {key.strip() for group in cited for key in group.split(",")}
    got = [c for c in _discover_rows.collect().citations if c.draft == "dt-overview/trust-chapter"]
    assert wanted <= {c.citekey for c in got}
    assert len(wanted) >= 2
    assert all(c.section for c in got)
    assert all(len(c.text) <= 240 for c in got)


def test_block_without_claim_is_a_gap(project):
    path = project / SURVEY / "evidence.md"
    lines = path.read_text().splitlines(keepends=True)
    heading = next(i for i, x in enumerate(lines) if "sample_dt_sync_2023" in x)
    claim = next(i for i in range(heading, len(lines)) if lines[i].startswith("claim:"))
    del lines[claim]
    path.write_text("".join(lines))
    got = _discover_rows.collect([project / SURVEY])
    judgement = next(j for j in got.judgements if j.citekey == "sample_dt_sync_2023")
    assert judgement.claim == ""
    assert [(g.file, g.line) for g in got.gaps] == [("evidence.md", heading + 1)]


def test_heading_naming_no_citekey_is_a_gap_not_a_row(project):
    path = project / SURVEY / "evidence.md"
    text = path.read_text(encoding="utf-8")
    heading = next(
        x for x in text.splitlines() if x.startswith("## ") and "sample_dt_sync_2023" in x
    )
    path.write_text(text.replace(heading, "## Synchronisation framing"), encoding="utf-8")
    got = _discover_rows.collect([project / SURVEY])
    assert all(j.citekey != "Synchronisation framing" for j in got.judgements)
    assert all(j.citekey != "sample_dt_sync_2023" or j.verdict != "kept" for j in got.judgements)
    reasons = [g.why for g in got.gaps]
    assert reasons.count("heading names no citekey; block not read") == 1
    assert not any("has no claim" in why for why in reasons)


def test_unbackticked_key_heading_is_still_a_row(project):
    path = project / SURVEY / "evidence.md"
    text = path.read_text(encoding="utf-8")
    heading = next(
        x for x in text.splitlines() if x.startswith("## ") and "sample_dt_sync_2023" in x
    )
    path.write_text(text.replace(heading, "## sample_dt_sync_2023"), encoding="utf-8")
    got = _discover_rows.collect([project / SURVEY])
    assert [j.verdict for j in got.judgements if j.citekey == "sample_dt_sync_2023"] == ["kept"]
    assert not got.gaps


def test_key_outside_ledger_is_marked(project):
    from chitragupta.core.corpus import ledger

    con = ledger.connect()
    con.execute("DELETE FROM items WHERE citekey = 'sample_dt_sync_2023'")
    con.commit()
    con.close()
    got = _discover_rows.collect().judgements
    flags = {j.citekey: j.in_ledger for j in got}
    assert flags["sample_dt_sync_2023"] is False
    assert flags["sample_dt_overview_2024"] is True


def test_snapshot_copy_not_counted(project):
    before = len(_discover_rows.collect().judgements)
    copy = project / SURVEY / "versions" / "1" / "dossier"
    shutil.copytree(project / SURVEY, copy, ignore=shutil.ignore_patterns("versions"))
    assert len(_discover_rows.collect().judgements) == before


def test_rejected_row_lines_give_file_lines(project):
    rows = _citekeys.rejected_row_lines(project / SURVEY)
    assert [(line, key, query) for line, key, query, _ in rows] == [
        (5, "sample_std_interop_2021", "digital twin synchronisation staleness")
    ]
    assert _citekeys.rejected_rows(project / SURVEY) == [row[1:] for row in rows]


def test_judgement_lines_point_at_block_and_row(project):
    got = [
        j
        for j in _discover_rows.collect().judgements
        if j.draft == SURVEY and j.citekey == "sample_std_interop_2021"
    ]
    assert {j.verdict: j.line for j in got} == {"kept": 27, "rejected": 5}


def test_citation_line_starts_the_citing_paragraph(project):
    for name, suffix in (("dt-overview/survey", "md"), ("dt-overview/trust-chapter", "tex")):
        lines = (config.DRAFTS_DIR / f"{name}.{suffix}").read_text().splitlines()
        got = [
            c
            for c in _discover_rows.collect().citations
            if c.draft == name and c.citekey == "sample_dt_sync_2023"
        ]
        assert got
        for citation in got:
            assert citation.line == 1 or not lines[citation.line - 2].strip()
            paragraph = []
            for text in lines[citation.line - 1 :]:
                if not text.strip():
                    break
                paragraph.append(text)
            assert "sample_dt_sync_2023" in " ".join(paragraph)


def test_titles_read_the_ledger(project):
    assert _discover_rows.titles()["sample_dt_sync_2023"]
    for path in config.CONTENT_DIR.glob("ledger.sqlite*"):
        path.unlink()
    assert _discover_rows.titles() == {}


def test_collect_reads_a_bare_rejected_key(project):
    rejected = project / SURVEY / "rejected.md"
    rejected.write_text(
        rejected.read_text()
        + "| sample_ml_anomaly_2023 (dup) | anomaly detection state stream | general |\n"
    )
    got = _discover_rows.collect().judgements
    assert [
        (j.verdict, j.reason)
        for j in got
        if j.draft == SURVEY and j.citekey == "sample_ml_anomaly_2023" and j.verdict == "rejected"
    ] == [("rejected", "general")]
