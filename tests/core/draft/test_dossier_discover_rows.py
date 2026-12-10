import re
import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import _citekeys, _discover_rows
from tests.conftest import REPO_ROOT
from tests._ledger_items import add_item

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
KEYS = {
    "sample_dt_factory_2022": "A Digital Twin on the Factory Floor: an Eighteen-Month Case Study",
    "sample_dt_overview_2024": "Digital Twins: Definitions, Distinctions, and a Short Taxonomy",
    "sample_dt_sync_2023": "State Synchronisation Strategies for Operational Digital Twins",
    "sample_ml_anomaly_2023": "Lightweight Anomaly Detection over Digital-Twin State Streams",
    "sample_std_interop_2021": (
        "Interoperability Standards for Industrial Asset Models: a Field Guide"
    ),
}
SURVEY = "dt-overview/survey"


@pytest.fixture
def project(isolated_config):
    shutil.copytree(SAMPLE / "content", config.CONTENT_DIR, dirs_exist_ok=True)
    for key, title in KEYS.items():
        add_item(key, title=title)
    return config.DOSSIERS_DIR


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
