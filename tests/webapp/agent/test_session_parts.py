import pytest

from chitragupta.webapp.agent.session import Session
from chitragupta.webapp.agent._turns import Turns


@pytest.mark.parametrize("holder", [Session, Turns])
def test_the_session_and_its_turns_hold_their_parts_and_inherit_none(holder):
    own = [cls for cls in holder.__mro__ if cls.__module__.startswith("chitragupta")]
    assert own == [holder]
