import json

from tests.core.corpus.test_discover_clusters import graph, topic_set


class TestClustersCli:
    def prepare(self, cfg):
        from tests.core.corpus.test_discover import write_artefacts

        full = dict(graph(), n_docs=9, hierarchy=[])
        write_artefacts(cfg, graph=full, topic_set=dict(topic_set(), n_docs=9))

    def test_the_grid_reaches_the_terminal(self, isolated_config, capsys):
        from chitragupta.cli.corpus import discover

        self.prepare(isolated_config)
        assert discover.main(["--clusters"]) == 0
        out = capsys.readouterr().out
        assert "clusters at inflation 2, read from the artefact" in out
        assert "talk alike, do not share papers" in out

    def test_json_carries_the_partitions(self, isolated_config, capsys):
        from chitragupta.cli.corpus import discover

        self.prepare(isolated_config)
        assert discover.main(["--json", "--clusters", "--inflation", "1.2"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["inflation"] == 1.2
        assert "mcl-0" in data["overlap"]

    def test_an_unstored_inflation_names_the_range(self, isolated_config, capsys):
        from chitragupta.cli.corpus import discover

        self.prepare(isolated_config)
        assert discover.main(["--clusters", "--inflation", "9"]) == 1
        err = capsys.readouterr().err
        assert "1.2 to 4.0" in err

    def test_an_older_artefact_names_the_stage(self, isolated_config, capsys):
        from chitragupta.cli.corpus import discover
        from tests.core.corpus.test_discover import write_artefacts

        old = {k: v for k, v in dict(graph(), n_docs=9, hierarchy=[]).items() if k != "communities"}
        write_artefacts(isolated_config, graph=old, topic_set=dict(topic_set(), n_docs=9))
        assert discover.main(["--clusters"]) == 1
        assert "enrich --stages topic-graph" in capsys.readouterr().err

    def test_clusters_composes_with_no_other_view(self, isolated_config, capsys):
        from chitragupta.cli.corpus import discover

        self.prepare(isolated_config)
        assert discover.main(["stray", "--clusters"]) == 2
        assert "--clusters is its own view" in capsys.readouterr().err
