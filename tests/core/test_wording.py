from datetime import UTC, datetime

import pytest

from chitragupta.core.clock import utc_now
from chitragupta.core.wording import counted, one_line


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("a\nb  c\n\n  d\te", "a b c d e", id="newlines and runs of space"),
        pytest.param("already flat", "already flat", id="already on one line"),
        pytest.param("  padded  ", "padded", id="leading and trailing space"),
        pytest.param("p. 12 next", "p. 12 next", id="no-break space and line separator"),
        pytest.param("", "", id="empty"),
        pytest.param(" \n ", "", id="only white space"),
    ],
)
def test_one_line(text, expected):
    assert one_line(text) == expected


@pytest.mark.parametrize("count, expected", [(0, "0 pages"), (1, "1 page"), (2, "2 pages")])
def test_counted(count, expected):
    assert counted(count, "page") == expected


def test_the_recorded_time_is_aware_and_in_whole_seconds():
    said = utc_now()
    when = datetime.fromisoformat(said)
    assert said.endswith("+00:00")
    assert when.microsecond == 0
    assert abs((datetime.now(UTC) - when).total_seconds()) < 60
