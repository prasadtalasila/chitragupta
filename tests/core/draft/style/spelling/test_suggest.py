import shutil
import sys

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style.spelling import check, suggest, words
from tests.conftest import content_draft

pytestmark = pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")


@pytest.fixture
def draft(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "STYLE_LANGUAGE", "")
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("x\n", encoding="utf-8")
    return path


def in_dialect(draft, tag):
    folder = dossier.dossier_dir(draft)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / dossier.SCOPE_MD).write_text(f"# Scope\n\n- language: {tag}\n", encoding="utf-8")


def test_the_nearest_commonest_word_comes_first(draft):
    assert suggest.suggest("contoller", draft)[0] == "controller"


def test_at_most_the_limit(draft):
    assert len(suggest.suggest("recieve", draft)) == 5
    assert suggest.suggest("recieve", draft, limit=1) == ["receive"]


def test_a_listed_word_is_offered(draft):
    words.add_word("cosimulation")
    assert suggest.suggest("cosimulaton", draft) == ["cosimulation"]


def test_a_listed_name_keeps_its_capitals(isolated_config):
    words.add_word("Kritzinger")
    assert suggest.suggest("kritzingr") == ["Kritzinger"]


def test_a_listed_word_that_is_also_common_is_offered_once(draft):
    words.add_word("Controller")
    assert suggest.suggest("contoller", draft).count("controller") == 1


def test_a_leading_capital_and_a_possessive_are_kept(draft):
    assert suggest.suggest("Contoller’s", draft)[0] == "Controller’s"


def test_the_drafts_dialect_is_followed(draft):
    assert "color" in suggest.suggest("colr", draft)
    in_dialect(draft, "en-GB")
    assert "color" not in suggest.suggest("colr", draft)


def test_nothing_offered_would_be_flagged(draft):
    found = suggest.suggest("recieve", draft)
    assert check.findings(" and ".join(found), draft) == []


def test_a_word_with_no_candidate_gives_nothing(draft):
    assert suggest.suggest("xqzvbnmw", draft) == []


def test_a_latex_draft(isolated_config):
    draft = content_draft(isolated_config, "drafts/topic/main.tex")
    assert suggest.suggest("contoller", draft)[0] == "controller"


def test_a_speller_that_cannot_load_says_so(draft, monkeypatch):
    suggest._speller.cache_clear()
    monkeypatch.setitem(sys.modules, "symspellpy", None)
    with pytest.raises(check.SpellingUnavailable, match="symspellpy"):
        suggest.suggest("contoller", draft)
