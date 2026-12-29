import pytest

from chitragupta.core import config

CARD = (
    "# Mine\n\n## Reader\nA reader.\n\n## Use freely\n- calculus\n\n"
    "## Explain at first use\n- broker\n- message queue\n"
)


@pytest.fixture
def cards(isolated_config):
    config.READER_CARDS_DIR.mkdir(parents=True)
    return config.READER_CARDS_DIR
