from chitragupta.core.draft.query._copy import copied
from tests.core.draft.query_kit import FACTORY, OVERVIEW


def passage(key, text, page):
    return {
        "citekey": key,
        "kind": "passage",
        "index": 0,
        "digest": "0" * 64,
        "number": 1,
        "text": text,
        "page": page,
        "pickable": True,
    }


PAPERS = [
    {
        "citekey": OVERVIEW,
        "title": "Definitions",
        "year": "2024",
        "passages": [passage(OVERVIEW, "Data\nflows.", 1), passage(OVERVIEW, "It drifts.", None)],
    },
    {
        "citekey": FACTORY,
        "title": None,
        "year": None,
        "passages": [passage(FACTORY, "A shadow.", 2)],
    },
]
RESULTS = f"""\
Definitions (2024)
"Data flows." [@{OVERVIEW}, p. 1]
"It drifts." [@{OVERVIEW}]

{FACTORY}
"A shadow." [@{FACTORY}, p. 2]
"""


def test_the_query_and_its_passages():
    assert copied("stale twin", "keyword", "2026-12-23", PAPERS, None) == (
        "Query: stale twin\nKeyword search, 23 Dec 2026. 2 papers, 3 passages.\n\n" + RESULTS
    )


def test_a_summary_says_who_wrote_it():
    summary = {"text": "Twins drift.\n"}
    assert copied("stale twin", "semantic", "2026-01-03", PAPERS, summary) == (
        "Query: stale twin\nSemantic search, 3 Jan 2026. 2 papers, 3 passages.\n\n"
        "Summary written by the agent\nTwins drift.\n\n" + RESULTS
    )


def test_one_of_each_is_singular():
    said = copied("x", "keyword", "2026-12-23", PAPERS[1:], None)
    assert "1 paper, 1 passage." in said
