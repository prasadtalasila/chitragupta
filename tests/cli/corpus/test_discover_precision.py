import json

from chitragupta.cli.corpus import discover
from chitragupta.core.corpus.discover import _resolve

from tests.core.corpus.test_discover import FakeModel, prepare
from tests.core.corpus.test_discover_precision import FakeReranker


class TestNeighbourhoodInTheView:
    def test_a_plural_resolution_carries_a_ppr_neighbourhood(
        self, isolated_config, capsys, monkeypatch
    ):
        prepare(isolated_config)
        FakeModel.VECTORS = {"twin learning systems": [0.4, -0.1]}
        monkeypatch.setattr(_resolve, "_load_model", lambda: FakeModel())
        FakeReranker.SCORES = {}
        monkeypatch.setattr(_resolve, "_load_reranker", lambda: FakeReranker())
        assert discover.main(["twin learning systems", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["resolved_via"] == "hybrid"
        labels = [n["label"] for n in data["neighbourhood"]]
        assert set(labels) == {"digital twin", "machine learning"}

    def test_an_exact_resolution_has_no_neighbourhood_block(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["digital twin", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert "neighbourhood" not in data
