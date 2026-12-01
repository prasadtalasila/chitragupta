import json

from chitragupta.cli.corpus import discover

from tests.cli._refusal import refusal_in
from tests.core.corpus.test_discover import prepare


class TestCli:
    def test_html_writes_the_page_and_exits_zero(self, isolated_config, tmp_path, capsys):
        prepare(isolated_config)
        target = tmp_path / "topics.html"
        assert discover.main(["--html", str(target)]) == 0
        text = target.read_text(encoding="utf-8")
        assert "digital twin" in text
        assert str(target) in capsys.readouterr().out

    def test_html_under_json_emits_a_payload_rather_than_a_sentence(
        self, isolated_config, tmp_path, capsys
    ):
        prepare(isolated_config)
        target = tmp_path / "topics.html"
        assert discover.main(["--html", str(target), "--json"]) == 0
        printed = json.loads(capsys.readouterr().out)
        assert list(printed) == ["verb", "command", "version", "view", "written", "notes"]
        assert (printed["view"], printed["written"]) == ("written", str(target))

    def test_missing_artefacts_refuse_with_the_stage_to_run(
        self, isolated_config, tmp_path, capsys
    ):
        assert discover.main(["--html", str(tmp_path / "t.html")]) == 1
        assert "topic-graph" in capsys.readouterr().err

    def test_an_unwritable_target_exits_one(self, isolated_config, tmp_path, capsys):
        prepare(isolated_config)
        target = tmp_path / "no-dir" / "t.html"
        assert discover.main(["--html", str(target)]) == 1
        streams = capsys.readouterr()
        assert str(target) in streams.err
        assert str(target) not in streams.out

    def test_an_unwritable_target_under_json_prints_its_refusal_document_alone(
        self, isolated_config, tmp_path, capsys
    ):
        prepare(isolated_config)
        target = tmp_path / "no-dir" / "t.html"
        assert discover.main(["--html", str(target), "--json"]) == 1
        streams = capsys.readouterr()
        refusal_in(streams.out, "corpus discover", "refused", 1)
        assert str(target) in streams.err
