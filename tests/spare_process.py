import sys

import pytest


# A server starts a spare process and, on closing, waits for its imports: 0.7 s of each test that
# opens the webapp. A slow call still starts its own. Opt out with @pytest.mark.real_spare.
@pytest.fixture(autouse=True)
def _no_spare_process_before_a_slow_call(request, monkeypatch):
    spare = sys.modules.get("chitragupta.webapp._spare")
    if spare is not None and not request.node.get_closest_marker("real_spare"):
        monkeypatch.setattr(spare.Spares, "prime", lambda self: None)
