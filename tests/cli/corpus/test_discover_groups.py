import json

from chitragupta.cli.corpus import discover

from tests.core.corpus.test_discover import GRAPH, TOPIC_SET, write_artefacts
from tests.core.corpus.test_discover_groups import grouped_graph


class TestGroupsCli:
    def prepare_grouped(self, cfg):
        write_artefacts(cfg, graph=grouped_graph(), topic_set=TOPIC_SET)

    def test_the_cut_reaches_the_terminal(self, isolated_config, capsys):
        self.prepare_grouped(isolated_config)
        assert discover.main(["--groups", "1"]) == 0
        out = capsys.readouterr().out
        assert "machine learning +1" in out
        assert "cut at merge distance 0.31" in out

    def test_json_carries_the_same_cut(self, isolated_config, capsys):
        self.prepare_grouped(isolated_config)
        assert discover.main(["--json", "--groups", "1"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["reached"] == 1
        assert data["groups"][0]["members"] == ["digital twin", "machine learning"]

    def test_a_treeless_artefact_refuses_and_names_the_stage(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=GRAPH, topic_set=TOPIC_SET)
        assert discover.main(["--groups", "8"]) == 1
        err = capsys.readouterr().err
        assert "hierarchy" in err
        assert "enrich" in err

    def test_a_target_below_one_is_a_usage_error(self, isolated_config, capsys):
        self.prepare_grouped(isolated_config)
        assert discover.main(["--groups", "0"]) == 2
        assert "--groups" in capsys.readouterr().err

    def test_groups_composes_with_no_other_view(self, isolated_config, capsys):
        self.prepare_grouped(isolated_config)
        assert discover.main(["--groups", "2", "stray phrase"]) == 2
        assert "--groups" in capsys.readouterr().err
        assert discover.main(["--groups", "2", "--why", "a", "b"]) == 2
