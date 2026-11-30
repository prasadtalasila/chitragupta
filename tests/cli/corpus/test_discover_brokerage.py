import json

from chitragupta.cli.corpus import discover

from tests.core.corpus.test_discover import prepare
from tests.core.corpus.test_discover_brokerage import BLOCK, analysed_graph


class TestTopicView:
    def test_the_stored_numbers_reach_the_terminal_with_the_reading(self, isolated_config, capsys):
        prepare(isolated_config)
        write = isolated_config.TOPIC_GRAPH_PATH.write_text
        write(json.dumps(analysed_graph()), encoding="utf-8")
        assert discover.main(["digital twin"]) == 0
        out = capsys.readouterr().out
        assert "brokerage (from the artefact):" in out
        assert "over shared papers: 3 neighbours, density 0.00" in out
        assert "reads as a bridge" in out
        assert "over semantic nearness: no neighbours in this family" in out

    def test_json_carries_the_same_block(self, isolated_config, capsys):
        prepare(isolated_config)
        isolated_config.TOPIC_GRAPH_PATH.write_text(json.dumps(analysed_graph()), encoding="utf-8")
        assert discover.main(["--json", "digital twin"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["brokerage"] == BLOCK

    def test_an_older_artefact_shows_no_section_and_recomputes_nothing(
        self, isolated_config, capsys
    ):
        prepare(isolated_config)
        assert discover.main(["--json", "digital twin"]) == 0
        assert "brokerage" not in json.loads(capsys.readouterr().out)
