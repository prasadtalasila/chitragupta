import hashlib
import shutil

import pytest

from chitragupta.core import config
from chitragupta.webapp.agent import _signoff
from tests.conftest import REPO_ROOT

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
BOOK = "content/drafts/twin-basics"


@pytest.fixture
def root(tmp_path, monkeypatch):
    found = tmp_path / "sample"
    shutil.copytree(SAMPLE, found)
    monkeypatch.setattr(config, "DRAFTS_DIR", found / "content" / "drafts")
    monkeypatch.setattr(config, "SPECS_DIR", found / "content" / "specs")
    return found


def _digest(path):
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()[:12]


def test_a_spec_sign_card_carries_the_outlines_digest_and_signer(root):
    spec = root / "content" / "specs" / "twin-basics" / "spec.md"
    card = _signoff.card(f"python -m chitragupta.draft spec sign {BOOK} --by=Ana", root)
    assert f"YOU approved outline `{BOOK}` at digest `{_digest(spec)}`" in card
    assert "signed as `Ana`" in card


def test_a_unit_accept_card_carries_the_units_draft_digest(root):
    draft = root / BOOK / "ch-staleness.md"
    card = _signoff.card(f"python -m chitragupta.draft unit accept {BOOK} ch-staleness", root)
    assert f"YOU accepted unit `ch-staleness` of `{BOOK}` at digest `{_digest(draft)}`" in card


@pytest.mark.parametrize(
    "line",
    [
        "python -m chitragupta.draft spec sign content/drafts/absent",
        "python -m chitragupta.draft spec sign elsewhere/book",
        "python -m chitragupta.draft unit accept content/drafts/twin-basics ../x",
    ],
)
def test_a_digest_that_cannot_be_read_is_named_unreadable(root, line):
    assert f"digest `{_signoff.UNREADABLE}`" in _signoff.card(line, root)


def test_words_that_cannot_be_read_still_give_a_card(root):
    card = _signoff.card("python -m chitragupta.draft spec sign a b", root)
    assert "could not be read" in card
