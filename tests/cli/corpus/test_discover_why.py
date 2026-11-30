import json

from chitragupta.cli.corpus import discover

from tests.core.corpus.test_discover import (
    place_nowhere,
    prepare,
    write_artefacts,
)
from tests.core.corpus.test_discover_why import WHY_GRAPH, WHY_TOPIC_SET


class TestWhyCli:
    def prepare_why(self, cfg):
        write_artefacts(cfg, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)

    def test_the_verdict_reaches_the_terminal(self, isolated_config, capsys):
        self.prepare_why(isolated_config)
        assert discover.main(["--why", "digital twin", "machine learning"]) == 0
        out = capsys.readouterr().out
        assert "chance predicts" in out
        assert "0.01" in out  # the threshold the app cannot name

    def test_json_mirrors_the_app_verdict_shape(self, isolated_config, capsys):
        self.prepare_why(isolated_config)
        assert discover.main(["--json", "--why", "digital twin", "machine learning"]) == 0
        data = json.loads(capsys.readouterr().out)
        for key in ("shared", "p", "sizes", "docs", "drawn", "threshold", "verdict"):
            assert key in data
        assert data["resolved_via"] == {"a": "exact", "b": "exact"}

    def test_the_ladder_resolves_a_typo(self, isolated_config, capsys):
        self.prepare_why(isolated_config)
        assert discover.main(["--why", "digital twni", "machine learning"]) == 0
        assert "digital twin" in capsys.readouterr().out

    def test_a_degradation_note_reaches_the_terminal(self, isolated_config, capsys, monkeypatch):
        from chitragupta.core.corpus.discover import _resolve

        def refuse() -> None:
            raise ImportError("no sentence_transformers")

        monkeypatch.setattr(_resolve, "_load_model", refuse)
        monkeypatch.setattr(_resolve, "_load_reranker", refuse)
        write_artefacts(
            isolated_config,
            graph=WHY_GRAPH,
            topic_set=WHY_TOPIC_SET,
            topics={
                "topic_info": [
                    {"Topic": 0, "Representation": ["twin", "simulation"]},
                    {"Topic": 1, "Representation": ["learning", "models"]},
                    {"Topic": 2, "Representation": ["formal", "verification"]},
                ]
            },
        )
        assert discover.main(["--why", "simulation twin", "machine learning"]) == 0
        out = capsys.readouterr().out
        assert "note:" in out
        assert discover.main(["--json", "--why", "simulation twin", "machine learning"]) == 0
        assert "note:" not in capsys.readouterr().out

    def test_an_unresolvable_topic_refuses(self, isolated_config, capsys, monkeypatch):
        self.prepare_why(isolated_config)
        place_nowhere(monkeypatch, "quantum blockchain")
        assert discover.main(["--why", "quantum blockchain", "machine learning"]) == 1
        assert "quantum blockchain" in capsys.readouterr().err

    def test_the_same_topic_twice_refuses(self, isolated_config, capsys):
        self.prepare_why(isolated_config)
        assert discover.main(["--why", "digital twin", "Digital Twin"]) == 1
        assert "same topic" in capsys.readouterr().err

    def test_why_composes_with_no_other_view(self, isolated_config, capsys):
        self.prepare_why(isolated_config)
        assert discover.main(["--why", "a", "b", "stray phrase"]) == 2
        assert "--why" in capsys.readouterr().err

    def test_a_drawn_pair_on_the_standard_fixture(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--why", "digital twin", "machine learning"]) == 0
        assert "carries an overlap edge" in capsys.readouterr().out
