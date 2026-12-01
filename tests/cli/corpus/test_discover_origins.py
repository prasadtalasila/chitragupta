import json

from chitragupta.cli.corpus import discover
from chitragupta.core.corpus.discover import _origin

from tests.cli._refusal import refusal_in
from tests.core.corpus.test_discover import place_nowhere, prepare
from tests.core.corpus.test_discover_app import payload_of


class TestCli:
    def test_the_list_view_shows_only_the_selected_classes(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--origins", "emergent", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert [t["label"] for t in data["topics"]] == ["machine learning"]

    def test_no_flag_leaves_the_list_view_as_it_was(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert [t["label"] for t in data["topics"]] == ["digital twin", "machine learning"]

    def test_a_topic_the_filter_dropped_is_no_longer_resolvable(
        self, isolated_config, capsys, monkeypatch
    ):
        prepare(isolated_config)
        place_nowhere(monkeypatch, "digital twin")
        assert discover.main(["--origins", "emergent", "digital twin", "--json"]) == 1
        assert "digital twin" in capsys.readouterr().err

    def test_an_unknown_class_is_a_refusal_not_a_traceback(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--origins", "bogus"]) == 1
        assert "bogus" in capsys.readouterr().err

    def test_the_refusal_is_a_document_under_json_and_its_sentence_stays_on_stderr(
        self, isolated_config, capsys
    ):
        prepare(isolated_config)
        assert discover.main(["--origins", "bogus", "--json"]) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "corpus discover", "usage", 1)
        assert document["refusal"]["message"] + "\n" == captured.err
        assert "bogus" in captured.err

    def test_the_page_carries_only_the_selected_classes(self, isolated_config, tmp_path):
        prepare(isolated_config)
        page = tmp_path / "graph.html"
        assert discover.main(["--html", str(page), "--origins", "emergent"]) == 0
        text = page.read_text(encoding="utf-8")
        assert "machine learning" in text
        assert '"digital twin"' not in text

    def test_the_app_carries_only_the_selected_classes(self, isolated_config, tmp_path):
        prepare(isolated_config)
        app_dir = tmp_path / "app"
        assert discover.main(["--app", str(app_dir), "--origins", "emergent"]) == 0
        payload = payload_of(app_dir)
        assert [t["label"] for t in payload["topics"]] == ["machine learning"]

    def test_the_app_payload_records_what_shipped(self, isolated_config, tmp_path):
        prepare(isolated_config)
        app_dir = tmp_path / "app"
        assert discover.main(["--app", str(app_dir), "--origins", "keyword"]) == 0
        assert payload_of(app_dir)["origins"] == ["keyword", "corroborated"]

    def test_an_unfiltered_app_records_every_class(self, isolated_config, tmp_path):
        prepare(isolated_config)
        app_dir = tmp_path / "app"
        assert discover.main(["--app", str(app_dir)]) == 0
        assert payload_of(app_dir)["origins"] == list(_origin.CLASSES)

    def test_a_paper_view_reads_the_filtered_artefacts(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--paper", "p1", "--origins", "emergent", "--json"]) == 1
        err = capsys.readouterr().err
        assert "p1" in err
        assert "emergent" in err
        assert "enrich" not in err

    def test_an_unfiltered_paper_refusal_still_names_the_pipeline(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--paper", "nobody2020"]) == 1
        assert "enrich" in capsys.readouterr().err

    def test_path_refuses_to_compose_with_a_narrowed_graph(self, isolated_config, capsys):
        prepare(isolated_config)
        assert (
            discover.main(
                [
                    "--path",
                    "digital twin",
                    "machine learning",
                    "--family",
                    "overlap",
                    "--origins",
                    "emergent",
                ]
            )
            == 2
        )
        assert "--origins" in capsys.readouterr().err

    def test_the_help_says_seed_includes_corroborated(self):
        text = discover.build_parser().format_help()
        assert "corroborated" in text
