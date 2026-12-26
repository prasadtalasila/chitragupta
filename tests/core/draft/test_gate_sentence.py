import pytest

from chitragupta.core.draft.gate_sentence import said

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"


@pytest.mark.parametrize(
    ("citations", "unknown", "sentence"),
    [
        (0, [], "The draft cites nothing yet."),
        (1, [], "The one citation is in your corpus."),
        (4, [], "All 4 citations are in your corpus."),
        (1, [SYNC], f"The one citation is not a parsed paper in your corpus: {SYNC}"),
        (4, [SYNC], f"1 of 4 citations is not a parsed paper in your corpus: {SYNC}"),
        (4, [SYNC, SYNC], f"2 of 4 citations are not parsed papers in your corpus: {SYNC}"),
        (
            5,
            [SYNC, FACTORY, SYNC],
            f"3 of 5 citations are not parsed papers in your corpus: {SYNC} and 1 more",
        ),
    ],
)
def test_the_result_is_one_plain_sentence(citations, unknown, sentence):
    assert said(citations, unknown) == sentence
