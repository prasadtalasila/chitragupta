import json

from chitragupta.core.draft.style._rules import DIALECT_RULES
from tests.conftest import REPO_ROOT

LANGUAGES = REPO_ROOT / "frontend" / "src" / "lib" / "languages.json"


def test_the_language_lists_offer_each_language_draft_style_has_dialect_rules_for():
    listed = json.loads(LANGUAGES.read_text("utf-8"))
    assert [language["tag"] for language in listed] == list(DIALECT_RULES)
