import json
import shlex

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.seed_topics import build_topics
from chitragupta.core.refusals import Refusal
from chitragupta.cli.corpus import topics
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.core.corpus.test_seed_topics import SAMPLE, write_report


def report(cfg, data, phrase=None):
    if data:
        write_report(cfg, data)
    return topics.render_text(build_topics(topic=phrase))


class TestReport:
    def test_no_artefact_says_what_to_run(self, isolated_config):
        assert "seed-topics" in report(isolated_config, {})

    def test_a_paper_appears_under_every_phrase_it_matched(self, isolated_config):
        text = report(isolated_config, SAMPLE)
        assert text.count("alpha_2020") == 2

    def test_counts_and_coverage_are_reported(self, isolated_config):
        text = report(isolated_config, SAMPLE)
        assert "digital twin  (2 papers)" in text
        assert "3 documents, 2 seed topics, 1 documents matched no topic." in text
        assert "Matched no topic: gamma_2022" in text

    def test_full_coverage_omits_the_unmatched_line(self, isolated_config):
        data = dict(SAMPLE, unmatched=[])
        text = report(isolated_config, data)
        assert "Matched no topic:" not in text
        assert "0 documents matched no topic." in text

    def test_single_topic_view_filters(self, isolated_config):
        text = report(isolated_config, SAMPLE, "digital twin")
        assert "beta_2021" in text
        assert "structural health monitoring" not in text
        assert "seed topics," not in text

    def test_single_topic_view_matches_case_and_spacing_insensitively(self, isolated_config):
        assert "alpha_2020" in report(isolated_config, SAMPLE, "  Digital   Twin ")

    def test_unknown_topic_lists_the_known_ones(self, isolated_config):
        text = report(isolated_config, SAMPLE, "quantum gravity")
        assert "No seed topic named" in text
        assert "digital twin" in text

    def test_unknown_topic_with_no_topics_recorded_says_none(self, isolated_config):
        text = report(isolated_config, {"topics": []}, "anything")
        assert "none" in text


class TestMain:
    def test_reports_every_topic_and_exits_zero(self, isolated_config, capsys):
        isolated_config.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_SEEDS_PATH.write_text(json.dumps(SAMPLE), encoding="utf-8")
        assert topics.main([]) == 0
        assert "digital twin" in capsys.readouterr().out

    def test_missing_artefact_exits_one(self, isolated_config, capsys):
        assert topics.main([]) == 1
        assert "No seed-topic matches recorded yet" in capsys.readouterr().out

    def test_known_topic_exits_zero(self, isolated_config, capsys):
        isolated_config.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_SEEDS_PATH.write_text(json.dumps(SAMPLE), encoding="utf-8")
        assert topics.main(["--topic", "digital twin"]) == 0
        assert "beta_2021" in capsys.readouterr().out

    def test_unknown_topic_exits_one(self, isolated_config, capsys):
        isolated_config.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_SEEDS_PATH.write_text(json.dumps(SAMPLE), encoding="utf-8")
        assert topics.main(["--topic", "quantum gravity"]) == 1

    @pytest.mark.parametrize(
        "text",
        ['{"topics": [', "", "not json at all\n"],
        ids=["truncated", "empty", "not-json"],
    )
    def test_a_malformed_report_is_one_line_on_stderr(self, isolated_config, capsys, text):
        path = isolated_config.TOPIC_SEEDS_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        assert topics.main([]) == 1
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith(f"{path} is not valid JSON: ")
        assert err.count("\n") == 1
        assert "Traceback" not in err

    @pytest.mark.parametrize(
        "data", [b"[1, 2]", b'"text"', b"\xff\xfe not utf-8"], ids=["list", "string", "not-utf8"]
    )
    def test_a_report_that_is_no_json_object_is_one_line(self, isolated_config, capsys, data):
        path = isolated_config.TOPIC_SEEDS_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        assert topics.main([]) == 1
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith(f"{path} is not valid JSON: ")
        assert err.count("\n") == 1

    def test_a_malformed_report_refuses_a_topic_view_too(self, isolated_config, capsys):
        path = isolated_config.TOPIC_SEEDS_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{", encoding="utf-8")
        assert topics.main(["--topic", "digital twin"]) == 1
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith(f"{path} is not valid JSON: ")

    def test_any_other_refusal_still_escapes(self, isolated_config, monkeypatch):
        def refuse(**_):
            raise Refusal("elsewhere")

        monkeypatch.setattr(topics, "build_topics", refuse)
        with pytest.raises(Refusal, match="elsewhere"):
            topics.main([])

    def test_help_names_the_console_script_form(self, isolated_config, monkeypatch):
        monkeypatch.setattr("sys.argv", ["chitragupta"])
        assert topics.build_parser().prog == "chitragupta corpus topics"


class TestDispatch:
    def test_corpus_layer_routes_topics_here(self):
        from chitragupta.cli import corpus

        assert corpus.VERBS["topics"][0] == "chitragupta.cli.corpus.topics"

    def test_config_defaults_are_the_documented_ones(self):
        assert config.SEED_TOPICS_PATH.name == "seed_topics.toml"
        assert config.TOPIC_SEEDS_PATH.name == "topic_seeds.json"


class TestTruncationIsVisible:
    def test_a_truncated_topic_says_how_many_were_considered(self, isolated_config):
        data = {
            "n_docs": 300,
            "topics": [
                {
                    "phrase": "digital twin",
                    "considered": 238,
                    "matches": [{"citekey": "a_2020", "score": 0.61}],
                }
            ],
            "unmatched": [],
        }
        assert "digital twin  (1 of 238 papers)" in report(isolated_config, data)

    def test_an_untruncated_topic_says_only_the_count(self, isolated_config):
        data = {
            "n_docs": 3,
            "topics": [
                {
                    "phrase": "digital twin",
                    "considered": 1,
                    "matches": [{"citekey": "a_2020", "score": 0.61}],
                }
            ],
            "unmatched": [],
        }
        text = report(isolated_config, data)
        assert "digital twin  (1 papers)" in text
        assert " of " not in text

    def test_a_report_without_considered_still_renders(self, isolated_config):
        data = {
            "n_docs": 3,
            "topics": [
                {"phrase": "digital twin", "matches": [{"citekey": "a_2020", "score": 0.61}]}
            ],
            "unmatched": [],
        }
        assert "digital twin  (1 papers)" in report(isolated_config, data)


class TestRenderText:
    def test_the_full_report_is_byte_for_byte_the_old_one(self, isolated_config):
        assert report(isolated_config, SAMPLE) == (
            "digital twin  (2 papers)\n"
            "    0.810  alpha_2020\n"
            "    0.620  beta_2021\n"
            "\n"
            "structural health monitoring  (1 papers)\n"
            "    0.550  alpha_2020\n"
            "\n"
            "3 documents, 2 seed topics, 1 documents matched no topic.\n"
            "Matched no topic: gamma_2022\n"
        )

    def test_one_topic_ends_at_its_last_match(self, isolated_config):
        assert report(isolated_config, SAMPLE, "digital twin") == (
            "digital twin  (2 papers)\n    0.810  alpha_2020\n    0.620  beta_2021\n"
        )

    def test_the_hint_names_the_seed_file_and_the_enrich_command(
        self, isolated_config, monkeypatch
    ):
        monkeypatch.setattr("sys.argv", ["chitragupta"])
        assert report(isolated_config, {}) == (
            f"No seed-topic matches recorded yet. Write {config.SEED_TOPICS_PATH} "
            "and run `chitragupta enrich --stages seed-topics`.\n"
        )

    @pytest.mark.parametrize(
        "data, phrase",
        [
            ({}, None),
            (SAMPLE, None),
            (SAMPLE, "digital twin"),
            (SAMPLE, "quantum gravity"),
            ({"topics": []}, "anything"),
        ],
        ids=["no-report", "every-topic", "one-topic", "unknown-topic", "no-topics"],
    )
    def test_each_shape_renders_from_its_payload_alone(
        self, isolated_config, data, phrase, tmp_path, monkeypatch
    ):
        if data:
            write_report(isolated_config, data)
        payload = build_topics(topic=phrase)
        assert_renders_from_its_payload(topics.render_text, payload, tmp_path, monkeypatch)


class TestJson:
    @pytest.mark.parametrize(
        "argv, code",
        [
            ([], 0),
            (["--topic", "digital twin"], 0),
            (["--topic", "  Digital   TWIN "], 0),
            (["--topic", "quantum gravity"], 1),
        ],
        ids=["every-topic", "one-topic", "respelled", "unknown-topic"],
    )
    def test_each_view_prints_the_document_its_text_renders_from(
        self, isolated_config, capsys, argv, code
    ):
        write_report(isolated_config, SAMPLE)
        document = assert_same_dict("corpus topics", argv, capsys)
        assert document["verb"] == "corpus topics"
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.corpus", "topics", *argv, "--json"]
        )
        assert topics.main([*argv, "--json"]) == code

    def test_no_report_is_a_document_with_exit_1(self, isolated_config, capsys):
        document = assert_same_dict("corpus topics", [], capsys)
        assert document["recorded"] is False
        assert topics.main(["--json"]) == 1

    def test_a_malformed_report_is_a_refusal_document(self, isolated_config, capsys):
        path = isolated_config.TOPIC_SEEDS_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{", encoding="utf-8")
        assert topics.main(["--topic", "digital twin", "--json"]) == 1
        out, err = capsys.readouterr()
        document = refusal_in(out, "corpus topics", "refused", 1)
        assert err == f"{document['refusal']['message']}\n"
        assert document["refusal"]["message"].startswith(f"{path} is not valid JSON: ")
