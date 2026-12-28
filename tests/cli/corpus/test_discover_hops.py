import json

from chitragupta.cli.corpus import discover

from tests.core.corpus.test_discover import prepare, write_artefacts
from tests.core.corpus.test_discover_why import WHY_GRAPH, WHY_TOPIC_SET


class TestHopsCli:
    def test_the_rings_reach_the_terminal(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)
        assert discover.main(["machine learning", "--hops", "all"]) == 0
        out = capsys.readouterr().out
        assert "neighbourhood by hop distance" in out
        assert "formal methods  (via shared papers)" in out

    def test_json_carries_the_resolution(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)
        assert discover.main(["--json", "machine learning", "--hops", "1"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["resolved_via"] == "exact"
        assert data["max_hops"] == 1

    def test_a_nonsense_bound_is_a_usage_error(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)
        assert discover.main(["machine learning", "--hops", "zero"]) == 2
        assert discover.main(["machine learning", "--hops", "0"]) == 2
        assert discover.main(["machine learning", "--hops", "²"]) == 2
        assert "--hops" in capsys.readouterr().err

    def test_family_composes_with_hops(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)
        assert discover.main(["machine learning", "--hops", "all", "--family", "overlap"]) == 0
        out = capsys.readouterr().out
        assert "over shared papers" in out
        assert "formal methods  (via shared papers)" in out

        assert discover.main(["machine learning", "--hops", "all", "--family", "semantic"]) == 0
        assert "no topic is reachable from here over semantic nearness" in capsys.readouterr().out

    def test_json_carries_the_families_walked(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)
        assert (
            discover.main(["--json", "machine learning", "--hops", "1", "--family", "overlap"]) == 0
        )
        data = json.loads(capsys.readouterr().out)
        assert data["families"] == ["overlap"]

    def test_without_hops_the_flat_topic_view_stays(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["digital twin"]) == 0
        assert "hop distance" not in capsys.readouterr().out
