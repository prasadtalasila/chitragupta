import shutil

import pytest

from chitragupta.core import config
from tests._ledger_items import add_item
from tests.conftest import REPO_ROOT
from tests.kits.book import (
    accepted_book,
    book,
    book_dir,
    example_ledger,
    fresh_book,
    matter_book,
    signed_book,
)
from tests.kits.corpus import (
    acronym_corpus,
    collection_corpus,
    malformed_acronyms,
    vocabulary_corpus,
)
from tests.kits.draft import (
    dossier_draft,
    doubled_evidence,
    drafted,
    drafts_survey,
    figured_paper,
    grounded,
    outline_draft,
    paper_draft,
    plain_draft,
    redlined,
    renames_draft,
    said,
    survey_draft,
    twin_patterns,
)
from tests.kits.figure import tex_launches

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


@pytest.fixture
def project(isolated_config, monkeypatch):
    shutil.copytree(SAMPLE / "content", config.CONTENT_DIR, dirs_exist_ok=True)
    for key, title in KEYS.items():
        add_item(key, title=title)
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    return config.DOSSIERS_DIR
