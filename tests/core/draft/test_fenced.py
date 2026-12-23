import pytest

from chitragupta.core.draft._fenced import fenced


@pytest.mark.parametrize(
    "text, fence",
    [("plain", "```"), ("a `b`", "```"), ("```\nrun\n```", "````"), ("a ````` b", "``````")],
)
def test_a_fence_is_longer_than_any_run_inside(text, fence):
    assert fenced(text) == f"{fence}\n{text}\n{fence}"
