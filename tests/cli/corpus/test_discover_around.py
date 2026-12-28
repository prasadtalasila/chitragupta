import pytest

from chitragupta.cli.corpus import discover
from tests.core.corpus.test_discover_around import plant_topics


@pytest.fixture
def topics(isolated_config):
    plant_topics(isolated_config)


def test_the_text_lists_each_topic_and_ends_with_how_many(topics, capsys):
    assert discover.main(["--around", "alpha", "nothing", "--limit", "3"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "0  alpha",
        "1  beta   2 shared",
        "1  delta  1 shared",
        "",
        "3 of 5 topics around alpha; 7 in the corpus.",
        "Not in the graph: nothing.",
    ]


def test_the_text_of_nothing_known(topics, capsys):
    assert discover.main(["--around", "nothing"]) == 0
    assert capsys.readouterr().out == "Not in the graph: nothing.\n"
