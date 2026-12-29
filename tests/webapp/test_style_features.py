import json

from chitragupta.core.draft.style.profile import FEATURES
from tests.conftest import REPO_ROOT

NAMES = REPO_ROOT / "frontend" / "src" / "style" / "features.json"


def test_the_style_page_names_every_measured_feature():
    assert tuple(json.loads(NAMES.read_text("utf-8"))) == FEATURES
