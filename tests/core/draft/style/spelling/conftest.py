import pytest

from tests.conftest import content_draft


@pytest.fixture
def draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("x\n", encoding="utf-8")
    return path
