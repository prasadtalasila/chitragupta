import importlib

import pytest

from chitragupta.core import review
from chitragupta.core.review import _aids


class TestAidBuilders:
    def test_every_aid_has_a_builder_named_for_it(self):
        assert list(_aids.BUILDERS) == list(review.AIDS)
        for aid in review.AIDS:
            assert _aids.builder(aid).__name__.startswith("build_")

    def test_a_drifted_table_is_refused_at_import(self, monkeypatch):
        monkeypatch.setitem(review.AIDS, "invented", "Not a real aid")
        try:
            with pytest.raises(RuntimeError, match="drifted apart"):
                importlib.reload(_aids)
        finally:
            monkeypatch.undo()
            importlib.reload(_aids)
