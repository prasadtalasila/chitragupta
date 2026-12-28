import pytest

from chitragupta.cli.corpus import citations
from tests.core.corpus.test_citations_years import A, B, D, plant


@pytest.mark.parametrize(
    "edges, said",
    [
        ([(A, B), (D, A)], "about 2017 (cites a paper from 2011, first cited in 2022; "),
        ([(A, B)], "about 2011 (cites a paper from 2011; "),
        ([(D, A)], "about 2022 (first cited in 2022; "),
    ],
)
def test_the_text_says_where_an_estimate_comes_from(citations_corpus, capsys, edges, said):
    plant({B: 2011, D: 2022}, *edges)
    assert citations.main(["--paper", A]) == 0
    assert f"\nYear: {said}your bibliography gives none)\n" in capsys.readouterr().out


def test_a_paper_outside_the_corpus_is_not_said_to_lack_a_bibliography_entry(
    citations_corpus, capsys
):
    plant({B: 2011}, ("W1000000001", B))
    assert citations.main(["--paper", "W1000000001"]) == 0
    said = "\nYear: about 2011 (cites a paper from 2011; the network gives none)\n"
    assert said in capsys.readouterr().out
