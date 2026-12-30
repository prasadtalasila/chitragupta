import pytest

from chitragupta.core.policy import rows
from chitragupta.core.policy.rows import Row
from tests.policy_rows import label, numbers


def test_every_row_has_a_name_of_its_own():
    assert numbers(*(label(row) for row in rows.ROWS)) == {row.number for row in rows.ROWS}


def test_a_command_no_row_holds_is_refused():
    with pytest.raises(AssertionError, match=r"\{'draft no-such': \[\]\}"):
        numbers("draft gate", "draft no-such")


def test_a_command_two_rows_hold_is_refused():
    table = (*rows.ROWS, Row(900, "draft gate", 4))
    with pytest.raises(AssertionError, match=r"\{'draft gate': \[10, 900\]\}"):
        numbers("draft gate", table=table)
