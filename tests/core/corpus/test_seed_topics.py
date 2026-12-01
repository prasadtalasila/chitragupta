import json

import pytest

from chitragupta.core.corpus import seed_topics
from chitragupta.core.envelope import envelope


def write_seed_file(cfg, body: str):
    cfg.SEED_TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    cfg.SEED_TOPICS_PATH.write_text(body, encoding="utf-8")
    return cfg.SEED_TOPICS_PATH


class TestLoad:
    def test_missing_file_is_not_an_error(self, isolated_config):
        assert not isolated_config.SEED_TOPICS_PATH.exists()
        assert seed_topics.load() == ()

    def test_phrases_survive_whole(self, isolated_config):
        write_seed_file(isolated_config, 'topics = ["structural health monitoring"]')
        assert seed_topics.load() == ("structural health monitoring",)

    def test_order_is_the_authors_order(self, isolated_config):
        write_seed_file(isolated_config, 'topics = ["zebra", "apple", "mango"]')
        assert seed_topics.load() == ("zebra", "apple", "mango")

    def test_internal_whitespace_normalised_without_splitting(self, isolated_config):
        write_seed_file(isolated_config, 'topics = ["  digital   twin  "]')
        assert seed_topics.load() == ("digital twin",)

    def test_case_insensitive_duplicates_collapse_to_first_spelling(self, isolated_config):
        write_seed_file(isolated_config, 'topics = ["Digital Twin", "digital twin"]')
        assert seed_topics.load() == ("Digital Twin",)

    def test_explicit_path_overrides_config(self, isolated_config, tmp_path):
        elsewhere = tmp_path / "other.toml"
        elsewhere.write_text('topics = ["from elsewhere"]', encoding="utf-8")
        assert seed_topics.load(elsewhere) == ("from elsewhere",)

    def test_absent_topics_key_is_empty_not_an_error(self, isolated_config):
        write_seed_file(isolated_config, "# nothing here yet\n")
        assert seed_topics.load() == ()

    def test_malformed_toml_raises(self, isolated_config):
        write_seed_file(isolated_config, "topics = [unclosed")
        with pytest.raises(seed_topics.SeedTopicsError, match="could not be parsed as TOML"):
            seed_topics.load()

    def test_unreadable_file_raises(self, isolated_config, monkeypatch):
        write_seed_file(isolated_config, 'topics = ["ok"]')

        def boom(*args, **kwargs):
            raise OSError("permission denied")

        monkeypatch.setattr("builtins.open", boom)
        with pytest.raises(seed_topics.SeedTopicsError, match="could not be parsed"):
            seed_topics.load()

    def test_topics_must_be_an_array(self, isolated_config):
        write_seed_file(isolated_config, 'topics = "digital twin"')
        with pytest.raises(seed_topics.SeedTopicsError, match="must be an array"):
            seed_topics.load()

    def test_entries_must_be_strings(self, isolated_config):
        write_seed_file(isolated_config, "topics = [42]")
        with pytest.raises(seed_topics.SeedTopicsError, match=r"topics\[0\]. must be a string"):
            seed_topics.load()

    def test_empty_entry_raises_rather_than_matching_everything(self, isolated_config):
        write_seed_file(isolated_config, 'topics = ["digital twin", "   "]')
        with pytest.raises(seed_topics.SeedTopicsError, match="is empty"):
            seed_topics.load()


class TestLoadReport:
    def test_missing_artefact_is_an_empty_dict(self, isolated_config):
        assert seed_topics.load_report() == {}

    def test_reads_what_the_stage_wrote(self, isolated_config):
        isolated_config.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_SEEDS_PATH.write_text(json.dumps({"n_docs": 3}), encoding="utf-8")
        assert seed_topics.load_report()["n_docs"] == 3

    def test_explicit_path_overrides_config(self, isolated_config, tmp_path):
        elsewhere = tmp_path / "elsewhere.json"
        elsewhere.write_text(json.dumps({"n_docs": 9}), encoding="utf-8")
        assert seed_topics.load_report(elsewhere)["n_docs"] == 9

    def test_truncated_json_raises_the_module_s_typed_error(self, isolated_config):
        isolated_config.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_SEEDS_PATH.write_text('{"n_docs": 3, "assig', encoding="utf-8")

        with pytest.raises(seed_topics.SeedTopicsError, match="not valid JSON"):
            seed_topics.load_report()


SAMPLE = {
    "model": "sentence-transformers/all-MiniLM-L6-v2",
    "min_similarity": 0.5,
    "n_docs": 3,
    "topics": [
        {
            "phrase": "digital twin",
            "matches": [
                {"citekey": "alpha_2020", "score": 0.81},
                {"citekey": "beta_2021", "score": 0.62},
            ],
        },
        {
            "phrase": "structural health monitoring",
            "matches": [{"citekey": "alpha_2020", "score": 0.55}],
        },
    ],
    "unmatched": ["gamma_2022"],
}


def write_report(cfg, data):
    cfg.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    cfg.TOPIC_SEEDS_PATH.write_text(json.dumps(data), encoding="utf-8")


class TestBuildTopics:
    def test_no_artefact_is_not_recorded(self, isolated_config):
        assert seed_topics.build_topics() == {
            **envelope("corpus topics", "python -m chitragupta.corpus topics --json"),
            "seed_topics": str(isolated_config.SEED_TOPICS_PATH),
            "topic": None,
            "recorded": False,
            "known": [],
            "topics": [],
            "n_docs": 0,
            "unmatched": [],
            "notes": [],
        }

    def test_every_recorded_topic_is_shown_with_what_it_considered(self, isolated_config):
        write_report(isolated_config, SAMPLE)
        payload = seed_topics.build_topics()
        assert payload["recorded"] is True
        assert payload["known"] == ["digital twin", "structural health monitoring"]
        assert payload["topics"][0] == {
            "phrase": "digital twin",
            "considered": 2,
            "matches": [
                {"citekey": "alpha_2020", "score": 0.81},
                {"citekey": "beta_2021", "score": 0.62},
            ],
        }
        assert payload["n_docs"] == 3
        assert payload["unmatched"] == ["gamma_2022"]

    def test_a_topic_filter_matches_case_and_spacing_insensitively(self, isolated_config):
        write_report(isolated_config, SAMPLE)
        payload = seed_topics.build_topics(topic="  Digital   Twin ")
        assert payload["topic"] == "  Digital   Twin "
        assert [t["phrase"] for t in payload["topics"]] == ["digital twin"]
        assert payload["known"] == ["digital twin", "structural health monitoring"]

    def test_a_recorded_considered_count_is_kept(self, isolated_config):
        write_report(
            isolated_config,
            {
                "n_docs": 300,
                "topics": [
                    {
                        "phrase": "digital twin",
                        "considered": 238,
                        "matches": [{"citekey": "a_2020", "score": 0.61}],
                    }
                ],
            },
        )
        assert seed_topics.build_topics()["topics"][0]["considered"] == 238

    def test_a_malformed_report_raises_the_module_s_typed_error(self, isolated_config):
        isolated_config.TOPIC_SEEDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_SEEDS_PATH.write_text('{"n_docs": 3, "assig', encoding="utf-8")
        with pytest.raises(seed_topics.SeedTopicsError, match="not valid JSON"):
            seed_topics.build_topics()


class TestVerdict:
    @pytest.mark.parametrize(
        "topic, recorded, shown, code",
        [
            (None, False, [], 1),
            ("digital twin", False, [], 1),
            (None, True, [], 0),
            ("quantum gravity", True, [], 1),
            ("digital twin", True, [{"phrase": "digital twin"}], 0),
        ],
        ids=["no-report", "no-report-topic", "every-topic", "unknown-topic", "known-topic"],
    )
    def test_a_missing_report_or_topic_exits_1(self, topic, recorded, shown, code):
        payload = {"topic": topic, "recorded": recorded, "topics": shown}
        assert seed_topics.topics_verdict(payload) == code
