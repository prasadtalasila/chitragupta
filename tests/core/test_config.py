import importlib
import os
from pathlib import Path

import pytest

from chitragupta.core import config, config_author, config_enrich, config_load
from chitragupta.core import project_root
from tests.conftest import run_python
from tests.substitutes import toml_settings


class TestGetHelpers:
    def test_env_var_wins_over_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"section": {"key": "from-toml"}})
        monkeypatch.setenv("MY_VAR", "from-env")
        assert config._get("MY_VAR", "section", "key", default="fallback") == "from-env"

    def test_falls_back_to_toml_path(self, monkeypatch):
        toml_settings(monkeypatch, {"section": {"key": "from-toml"}})
        monkeypatch.delenv("MY_VAR", raising=False)
        assert config._get("MY_VAR", "section", "key", default="fallback") == "from-toml"

    def test_default_when_toml_path_missing(self, monkeypatch):
        toml_settings(monkeypatch, {"section": {}})
        monkeypatch.delenv("MY_VAR", raising=False)
        assert config._get("MY_VAR", "section", "key", default="fallback") == "fallback"

    def test_default_when_toml_path_not_a_dict(self, monkeypatch):
        toml_settings(monkeypatch, {"section": "not-a-dict"})
        monkeypatch.delenv("MY_VAR", raising=False)
        assert config._get("MY_VAR", "section", "key", default="fallback") == "fallback"

    def test_raises_when_leaf_is_not_a_string(self, monkeypatch):
        toml_settings(monkeypatch, {"section": {"key": 123}})
        monkeypatch.delenv("MY_VAR", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a string"):
            config._get("MY_VAR", "section", "key", default="fallback")

    def test_float_env_var_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"timeout": 3.0}})
        monkeypatch.setenv("MY_TIMEOUT", "9.5")
        assert config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.0) == 9.5

    def test_float_falls_back_to_toml_number(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"timeout": 3}})
        monkeypatch.delenv("MY_TIMEOUT", raising=False)
        assert config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.0) == 3.0

    def test_float_default_when_missing(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {}})
        monkeypatch.delenv("MY_TIMEOUT", raising=False)
        assert config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.5) == 1.5

    def test_float_default_when_not_a_dict(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": "nope"})
        monkeypatch.delenv("MY_TIMEOUT", raising=False)
        assert config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.5) == 1.5

    def test_float_raises_when_bool_in_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"timeout": True}})
        monkeypatch.delenv("MY_TIMEOUT", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a number"):
            config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.5)

    def test_float_raises_when_string_in_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"timeout": "3.0"}})
        monkeypatch.delenv("MY_TIMEOUT", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a number"):
            config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.5)

    @pytest.mark.parametrize("raw", ["nan", "NaN", " -nan "])
    def test_a_nan_float_from_the_environment_is_refused_naming_it(self, monkeypatch, raw):
        toml_settings(monkeypatch, {})
        monkeypatch.setenv("PROVENANCE_WEAK_SCORE", raw)
        with pytest.raises(config_load.ConfigValueError) as excinfo:
            config._get_float("PROVENANCE_WEAK_SCORE", "provenance", "weak_score", default=0.2)
        message = str(excinfo.value)
        assert "PROVENANCE_WEAK_SCORE" in message and "environment" in message
        assert "[provenance].weak_score" in message and "\n" not in message

    def test_a_nan_float_in_config_toml_is_refused_naming_it(self, monkeypatch):
        toml_settings(monkeypatch, {"provenance": {"weak_score": float("nan")}})
        monkeypatch.delenv("PROVENANCE_WEAK_SCORE", raising=False)
        with pytest.raises(config_load.ConfigValueError) as excinfo:
            config._get_float("PROVENANCE_WEAK_SCORE", "provenance", "weak_score", default=0.2)
        message = str(excinfo.value)
        assert "[provenance].weak_score" in message and "config.toml" in message
        assert "PROVENANCE_WEAK_SCORE" not in message and "\n" not in message

    @pytest.mark.parametrize("raw", ["inf", "-inf", "-0.5", "1e9"])
    def test_an_infinite_or_negative_float_still_loads(self, monkeypatch, raw):
        toml_settings(monkeypatch, {})
        monkeypatch.setenv("PROVENANCE_WEAK_SCORE", raw)
        value = config._get_float("PROVENANCE_WEAK_SCORE", "provenance", "weak_score", default=0.2)
        assert value == float(raw)

    def test_an_infinite_float_in_config_toml_still_loads(self, monkeypatch):
        toml_settings(monkeypatch, {"provenance": {"weak_score": float("inf")}})
        monkeypatch.delenv("PROVENANCE_WEAK_SCORE", raising=False)
        assert config._get_float(
            "PROVENANCE_WEAK_SCORE", "provenance", "weak_score", default=0.2
        ) == float("inf")

    def test_float_raises_named_error_on_unparseable_env_var(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"timeout": 3.0}})
        monkeypatch.setenv("MY_TIMEOUT", "not-a-number")
        with pytest.raises(config_load.ConfigValueError, match="MY_TIMEOUT.*must be a number"):
            config._get_float("MY_TIMEOUT", "enrich", "timeout", default=1.5)

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("1", True),
            ("true", True),
            ("TRUE", True),
            ("yes", True),
            ("on", True),
            (" true ", True),
            ("0", False),
            ("false", False),
            ("FALSE", False),
            ("no", False),
            ("off", False),
            ("", False),
        ],
    )
    def test_bool_env_var_parses_words_not_truthiness(self, monkeypatch, raw, expected):
        toml_settings(monkeypatch, {"enrich": {"flag": not expected}})
        monkeypatch.setenv("MY_FLAG", raw)
        assert config._get_bool("MY_FLAG", "enrich", "flag", default=not expected) is expected

    @pytest.mark.parametrize("raw", ["ture", "flase", "2", "enabled", "y", "nope"])
    def test_bool_env_var_rejects_a_word_it_does_not_know(self, monkeypatch, raw):
        monkeypatch.setenv("MY_FLAG", raw)
        with pytest.raises(config_load.ConfigValueError, match="MY_FLAG.*must be true or false"):
            config._get_bool("MY_FLAG", "enrich", "flag", default=True)

    @pytest.mark.parametrize("value", [True, False])
    def test_bool_env_and_toml_agree_on_every_value_toml_can_spell(self, monkeypatch, value):
        toml_settings(monkeypatch, {"enrich": {"flag": value}})
        monkeypatch.delenv("MY_FLAG", raising=False)
        from_toml = config._get_bool("MY_FLAG", "enrich", "flag", default=not value)
        monkeypatch.setenv("MY_FLAG", str(value).lower())
        from_env = config._get_bool("MY_FLAG", "enrich", "flag", default=not value)
        assert from_toml is from_env is value

    @pytest.mark.parametrize(
        "getter,kwargs",
        [
            (config_load._get_bool, {"default": False}),
            (config_load._get_float, {"default": 1.0}),
            (config_load._get_int, {"default": 1}),
            (config_load._get_positive_int, {"default": 1}),
            (config_load._get_optional_positive_int, {}),
            (config_load._get_optional_float, {"default": 1.0}),
            (config_load._get_workers, {"default": 1}),
            (config_load._get_choice, {"default": "a", "choices": ("a", "b")}),
        ],
    )
    @pytest.mark.parametrize("raw", ["ture", "1.5x", "nope"])
    def test_every_typed_getter_rejects_an_unreadable_env_string(
        self, monkeypatch, getter, kwargs, raw
    ):
        monkeypatch.setenv("MY_SETTING", raw)
        with pytest.raises(config_load.ConfigValueError, match="MY_SETTING"):
            getter("MY_SETTING", "enrich", "setting", **kwargs)

    def test_bool_falls_back_to_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"flag": False}})
        monkeypatch.delenv("MY_FLAG", raising=False)
        assert config._get_bool("MY_FLAG", "enrich", "flag", default=True) is False

    def test_bool_default_when_missing(self, monkeypatch):
        monkeypatch.delenv("MY_FLAG", raising=False)
        toml_settings(monkeypatch, {"enrich": {}})
        assert config._get_bool("MY_FLAG", "enrich", "flag", default=True) is True
        toml_settings(monkeypatch, {"enrich": "nope"})
        assert config._get_bool("MY_FLAG", "enrich", "flag", default=True) is True

    def test_bool_raises_when_toml_leaf_is_not_a_bool(self, monkeypatch):
        monkeypatch.delenv("MY_FLAG", raising=False)
        toml_settings(monkeypatch, {"enrich": {"flag": "yes"}})
        with pytest.raises(config_load.ConfigValueError, match="must be true or false"):
            config._get_bool("MY_FLAG", "enrich", "flag", default=False)

    def test_int_env_var_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": 3}})
        monkeypatch.setenv("MY_COUNT", "9")
        assert config._get_int("MY_COUNT", "enrich", "count", default=1) == 9

    def test_int_falls_back_to_toml_number(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": 3}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        assert config._get_int("MY_COUNT", "enrich", "count", default=1) == 3

    def test_int_default_when_missing(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        assert config._get_int("MY_COUNT", "enrich", "count", default=5) == 5

    def test_int_accepts_a_whole_valued_float(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": 3.0}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        assert config._get_int("MY_COUNT", "enrich", "count", default=1) == 3

    def test_int_accepts_a_quoted_whole_number_in_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": "3"}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        assert config._get_int("MY_COUNT", "enrich", "count", default=1) == 3

    def test_int_raises_on_fractional_toml_value(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": 3.9}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a whole number"):
            config._get_int("MY_COUNT", "enrich", "count", default=1)

    def test_int_raises_on_fractional_env_var(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": 3}})
        monkeypatch.setenv("MY_COUNT", "3.5")
        with pytest.raises(config_load.ConfigValueError, match="must be a whole number"):
            config._get_int("MY_COUNT", "enrich", "count", default=1)

    def test_int_raises_on_bool_in_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": True}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a whole number"):
            config._get_int("MY_COUNT", "enrich", "count", default=1)

    @pytest.mark.parametrize("raw", ["3.0", "1e3"])
    def test_int_raises_on_a_float_shaped_string(self, monkeypatch, raw):
        toml_settings(monkeypatch, {"enrich": {"count": raw}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a whole number"):
            config._get_int("MY_COUNT", "enrich", "count", default=1)

    def test_int_raises_on_non_numeric_string(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"count": "many"}})
        monkeypatch.delenv("MY_COUNT", raising=False)
        with pytest.raises(config_load.ConfigValueError, match="must be a whole number"):
            config._get_int("MY_COUNT", "enrich", "count", default=1)


# A sanity check on the constants as computed from the real config.toml; the
# unversioned-data scan's one registered exception (docs/TECHNICAL-DEBT.md).
class TestRealConfigToml:
    def test_bib_file_path_under_repo_root(self):
        assert config.BIB_FILE_PATH == config.PROJECT_ROOT / "papers" / "bibliography.bib"

    def test_content_dir_layout(self):
        assert config.CONTENT_DIR == config.PROJECT_ROOT / "content"
        assert config.PARSED_DIR == config.CONTENT_DIR / "parsed"
        assert config.LEDGER_PATH == config.CONTENT_DIR / "ledger.sqlite"
        assert config.RETRIEVAL_INDEX_PATH == config.CONTENT_DIR / "retrieval_index.json"

    def test_embedding_model_default(self):
        assert config.EMBEDDING_MODEL == "sentence-transformers/all-mpnet-base-v2"

    def test_csl_style_defaults_to_the_vendored_ieee_style(self):
        assert config.CSL_STYLE_PATH == config.shipped("assets", "csl", "ieee.csl")
        assert config.CSL_STYLE_PATH.is_file()

    def test_citations_collapse_by_default(self):
        assert config.RENDER_COLLAPSE_CITATIONS is True

    def test_acronyms_points_at_the_projects_own_file(self):
        assert config.ACRONYMS_PATH == config.PROJECT_ROOT / "content" / "acronyms.toml"

    def test_the_vendored_floor_is_still_vendored_and_still_loads(self):
        assert config.ACRONYMS_DEFAULT_PATH == (config.shipped("assets", "style", "acronyms.toml"))
        assert config.ACRONYMS_DEFAULT_PATH.is_file()

    def test_acronym_expansion_is_on_in_the_shipped_config(self):
        assert config.ACRONYM_EXPANSION is True


class TestGetWorkers:
    @pytest.fixture(autouse=True)
    def _toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {}})

    def test_missing_key_uses_default(self):
        assert config._get_workers("W", "parser", "workers", default=1) == 1

    def test_int_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"workers": 8}})
        assert config._get_workers("W", "parser", "workers", default=1) == 8

    def test_auto_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"workers": "auto"}})
        assert config._get_workers("W", "parser", "workers", default=1) == "auto"

    @pytest.mark.parametrize("raw", ["auto", "AUTO", " Auto "])
    def test_auto_is_case_and_space_insensitive(self, monkeypatch, raw):
        monkeypatch.setenv("W", raw)
        assert config._get_workers("W", "parser", "workers", default=1) == "auto"

    def test_env_override_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"workers": 8}})
        monkeypatch.setenv("W", "3")
        assert config._get_workers("W", "parser", "workers", default=1) == 3

    @pytest.mark.parametrize("raw", ["0", "-1"])
    def test_below_one_is_rejected(self, monkeypatch, raw):
        monkeypatch.setenv("W", raw)
        with pytest.raises(config_load.ConfigValueError, match="positive integer"):
            config._get_workers("W", "parser", "workers", default=1)

    def test_nonsense_string_is_rejected(self, monkeypatch):
        monkeypatch.setenv("W", "lots")
        with pytest.raises(config_load.ConfigValueError, match="positive integer"):
            config._get_workers("W", "parser", "workers", default=1)

    def test_bool_is_rejected(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"workers": True}})
        with pytest.raises(config_load.ConfigValueError, match="positive integer"):
            config._get_workers("W", "parser", "workers", default=1)


class TestGetPositiveInt:
    @pytest.fixture(autouse=True)
    def _toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {}})

    def test_missing_key_uses_default(self):
        assert config._get_positive_int("N", "enrich", "embed_top_k", default=5) == 5

    def test_int_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"embed_top_k": 9}})
        assert config._get_positive_int("N", "enrich", "embed_top_k", default=5) == 9

    def test_env_override_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"embed_top_k": 9}})
        monkeypatch.setenv("N", "2")
        assert config._get_positive_int("N", "enrich", "embed_top_k", default=5) == 2

    @pytest.mark.parametrize("raw", ["0", "-1"])
    def test_below_one_is_rejected(self, monkeypatch, raw):
        monkeypatch.setenv("N", raw)
        with pytest.raises(config_load.ConfigValueError, match="whole number >= 1"):
            config._get_positive_int("N", "enrich", "embed_top_k", default=5)

    def test_nonsense_string_is_rejected(self, monkeypatch):
        monkeypatch.setenv("N", "several")
        with pytest.raises(config_load.ConfigValueError, match="whole number >= 1"):
            config._get_positive_int("N", "enrich", "embed_top_k", default=5)

    def test_bool_is_rejected(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"embed_top_k": True}})
        with pytest.raises(config_load.ConfigValueError, match="whole number >= 1"):
            config._get_positive_int("N", "enrich", "embed_top_k", default=5)

    def test_a_float_is_rejected_rather_than_truncated(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"embed_top_k": 2.7}})
        with pytest.raises(config_load.ConfigValueError, match="whole number >= 1"):
            config._get_positive_int("N", "enrich", "embed_top_k", default=5)


class TestGetStartMethod:
    @pytest.fixture(autouse=True)
    def _toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {}})

    def test_missing_key_uses_default(self):
        assert (
            config._get_choice(
                "M", "parser", "start_method", default="auto", choices=config.PARSER_START_METHODS
            )
            == "auto"
        )

    def test_value_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"start_method": "spawn"}})
        assert (
            config._get_choice(
                "M", "parser", "start_method", default="auto", choices=config.PARSER_START_METHODS
            )
            == "spawn"
        )

    @pytest.mark.parametrize("raw", ["FORKSERVER", " forkserver "])
    def test_case_and_space_insensitive(self, monkeypatch, raw):
        monkeypatch.setenv("M", raw)
        assert (
            config._get_choice(
                "M", "parser", "start_method", default="auto", choices=config.PARSER_START_METHODS
            )
            == "forkserver"
        )

    def test_env_override_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"start_method": "spawn"}})
        monkeypatch.setenv("M", "forkserver")
        assert (
            config._get_choice(
                "M", "parser", "start_method", default="auto", choices=config.PARSER_START_METHODS
            )
            == "forkserver"
        )

    def test_a_typo_is_rejected_with_the_alternatives(self, monkeypatch):
        monkeypatch.setenv("M", "forkserv")
        with pytest.raises(config_load.ConfigValueError, match="auto, forkserver, spawn"):
            config._get_choice(
                "M", "parser", "start_method", default="auto", choices=config.PARSER_START_METHODS
            )

    def test_fork_is_rejected(self, monkeypatch):
        monkeypatch.setenv("M", "fork")
        with pytest.raises(config_load.ConfigValueError, match="auto, forkserver, spawn"):
            config._get_choice(
                "M", "parser", "start_method", default="auto", choices=config.PARSER_START_METHODS
            )


class TestGetLogLevel:
    @pytest.fixture(autouse=True)
    def _toml(self, monkeypatch):
        toml_settings(monkeypatch, {"logging": {}})

    def test_missing_key_uses_default(self):
        assert (
            config._get_choice("M", "logging", "level", default="INFO", choices=config.LOG_LEVELS)
            == "INFO"
        )

    def test_value_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"logging": {"level": "DEBUG"}})
        assert (
            config._get_choice("M", "logging", "level", default="INFO", choices=config.LOG_LEVELS)
            == "DEBUG"
        )

    @pytest.mark.parametrize("raw", ["warning", " WARNING "])
    def test_case_and_space_insensitive(self, monkeypatch, raw):
        monkeypatch.setenv("M", raw)
        assert (
            config._get_choice("M", "logging", "level", default="INFO", choices=config.LOG_LEVELS)
            == "WARNING"
        )

    def test_env_override_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"logging": {"level": "DEBUG"}})
        monkeypatch.setenv("M", "ERROR")
        assert (
            config._get_choice("M", "logging", "level", default="INFO", choices=config.LOG_LEVELS)
            == "ERROR"
        )

    def test_a_typo_is_rejected_with_the_alternatives(self, monkeypatch):
        monkeypatch.setenv("M", "WARN")
        with pytest.raises(
            config_load.ConfigValueError, match="DEBUG, INFO, WARNING, ERROR, CRITICAL"
        ):
            config._get_choice("M", "logging", "level", default="INFO", choices=config.LOG_LEVELS)


class TestModuleReloadWithEnvOverrides:
    @pytest.fixture(autouse=True)
    def _restore_config_after(self):
        saved = dict(os.environ)
        yield
        os.environ.clear()
        os.environ.update(saved)
        importlib.reload(config)

    @pytest.fixture
    def _empty_config_toml(self, tmp_path, monkeypatch):
        empty_toml = tmp_path / "config.toml"
        empty_toml.write_text("", encoding="utf-8")
        monkeypatch.setenv("CONFIG_PATH", str(empty_toml))

    def test_old_collections_field_key_loads_and_is_flagged(self, tmp_path, monkeypatch):
        toml = tmp_path / "config.toml"
        toml.write_text('[bib]\ncollections_field = "groups"\n', encoding="utf-8")
        monkeypatch.setenv("CONFIG_PATH", str(toml))
        monkeypatch.delenv("BIB_COLLECTIONS_FIELD", raising=False)
        importlib.reload(config)
        assert config.LEGACY_COLLECTIONS_FIELD is True
        assert not hasattr(config, "BIB_COLLECTIONS_FIELD")

    def test_old_collections_field_env_var_is_flagged(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("BIB_COLLECTIONS_FIELD", "groups")
        importlib.reload(config)
        assert config.LEGACY_COLLECTIONS_FIELD is True

    def test_a_reload_re_reads_the_enrich_settings(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("EMBED_TOP_K", "7")
        monkeypatch.setattr(config_enrich, "EMBED_TOP_K", -1)
        importlib.reload(config)
        assert config_enrich.EMBED_TOP_K == 7
        assert config.EMBED_TOP_K == 7

    def test_no_old_collections_field_setting(self, monkeypatch, _empty_config_toml):
        monkeypatch.delenv("BIB_COLLECTIONS_FIELD", raising=False)
        importlib.reload(config)
        assert config.LEGACY_COLLECTIONS_FIELD is False

    def test_retrieval_field_weights_default_to_one(self, monkeypatch, _empty_config_toml):
        for field in ("TITLE", "ABSTRACT"):
            monkeypatch.delenv(f"RETRIEVAL_WEIGHT_{field}", raising=False)
        importlib.reload(config)
        assert config.RETRIEVAL_FIELD_WEIGHTS == {"title": 1.0, "abstract": 1.0}

    @pytest.mark.parametrize("bad", ["-1.0", "inf", "-inf"])
    def test_a_negative_or_infinite_field_weight_is_rejected(
        self, monkeypatch, _empty_config_toml, bad
    ):
        monkeypatch.setenv("RETRIEVAL_WEIGHT_TITLE", bad)
        with pytest.raises(config_load.ConfigValueError) as excinfo:
            importlib.reload(config)
        assert "weight_title" in str(excinfo.value)
        monkeypatch.delenv("RETRIEVAL_WEIGHT_TITLE")
        importlib.reload(config)

    def test_a_parser_backend_is_folded_to_its_spelling_at_load(
        self, monkeypatch, _empty_config_toml
    ):
        monkeypatch.setenv("PARSER", "Docling")
        importlib.reload(config)
        assert config.PARSER == "docling"

    def test_an_unknown_parser_backend_is_rejected_at_load(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("PARSER", "ocrmypdf")
        with pytest.raises(
            config_load.ConfigValueError, match="pdftotext, docling, not 'ocrmypdf'"
        ):
            importlib.reload(config)
        monkeypatch.delenv("PARSER")
        importlib.reload(config)

    def test_acronyms_unset_falls_back_to_the_vendored_floor(self, _empty_config_toml):
        importlib.reload(config)
        assert config.ACRONYMS_PATH == config.ACRONYMS_DEFAULT_PATH

    def test_acronym_expansion_defaults_to_on(self, _empty_config_toml):
        assert config.ACRONYM_EXPANSION is True

    def test_acronym_expansion_can_be_switched_off(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("RETRIEVAL_ACRONYM_EXPANSION", "false")
        importlib.reload(config)
        assert config.ACRONYM_EXPANSION is False
        monkeypatch.delenv("RETRIEVAL_ACRONYM_EXPANSION")
        importlib.reload(config)

    def test_spelling_correction_defaults_to_off(self, _empty_config_toml):
        assert config.SPELLING_CORRECTION is False

    def test_spelling_correction_can_be_switched_on(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("RETRIEVAL_SPELLING_CORRECTION", "true")
        importlib.reload(config)
        assert config.SPELLING_CORRECTION is True
        monkeypatch.delenv("RETRIEVAL_SPELLING_CORRECTION")
        importlib.reload(config)

    def test_a_zero_field_weight_is_allowed(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("RETRIEVAL_WEIGHT_ABSTRACT", "0")
        importlib.reload(config)
        assert config.RETRIEVAL_FIELD_WEIGHTS["abstract"] == 0.0

    def test_bm25_constants_default_to_the_swept_values(self, monkeypatch, _empty_config_toml):
        for name in ("RETRIEVAL_K1", "RETRIEVAL_B"):
            monkeypatch.delenv(name, raising=False)
        importlib.reload(config)
        assert (config.RETRIEVAL_K1, config.RETRIEVAL_B) == (1.5, 0.75)

    @pytest.mark.parametrize("bad", ["-0.5", "inf", "nan"])
    def test_a_negative_or_non_finite_k1_is_rejected(self, monkeypatch, _empty_config_toml, bad):
        monkeypatch.setenv("RETRIEVAL_K1", bad)
        with pytest.raises(config_load.ConfigValueError) as excinfo:
            importlib.reload(config)
        assert "[retrieval].k1" in str(excinfo.value)
        monkeypatch.delenv("RETRIEVAL_K1")
        importlib.reload(config)

    @pytest.mark.parametrize("bad", ["-0.1", "1.5"])
    def test_a_b_outside_the_unit_interval_is_rejected(self, monkeypatch, _empty_config_toml, bad):
        monkeypatch.setenv("RETRIEVAL_B", bad)
        with pytest.raises(config_load.ConfigValueError) as excinfo:
            importlib.reload(config)
        assert "[retrieval].b" in str(excinfo.value)
        monkeypatch.delenv("RETRIEVAL_B")
        importlib.reload(config)

    @pytest.mark.parametrize("edge", ["0", "1"])
    def test_both_ends_of_b_are_allowed(self, monkeypatch, _empty_config_toml, edge):
        monkeypatch.setenv("RETRIEVAL_B", edge)
        importlib.reload(config)
        assert config.RETRIEVAL_B == float(edge)

    def test_a_k1_of_zero_is_allowed(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("RETRIEVAL_K1", "0")
        importlib.reload(config)
        assert config.RETRIEVAL_K1 == 0.0

    def test_bib_file_env_override(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("BIB_FILE", "/tmp/other.bib")
        importlib.reload(config)
        assert config.BIB_FILE_PATH == config.PROJECT_ROOT / "/tmp/other.bib"

    def test_parser_ocr_defaults_off(self, monkeypatch, _empty_config_toml):
        monkeypatch.delenv("PARSER_OCR", raising=False)
        importlib.reload(config)
        assert config.PARSER_OCR is False

    def test_parser_ocr_env_override(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("PARSER_OCR", "true")
        importlib.reload(config)
        assert config.PARSER_OCR is True

    def test_embedding_model_env_override(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("EMBEDDING_MODEL", "sentence-transformers/other-model")
        importlib.reload(config)
        assert config.EMBEDDING_MODEL == "sentence-transformers/other-model"

    def test_docling_formulas_defaults_off(self, monkeypatch, _empty_config_toml):
        monkeypatch.delenv("DOCLING_FORMULAS", raising=False)
        importlib.reload(config)
        assert config.DOCLING_FORMULAS is False

    def test_docling_formulas_env_override(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("DOCLING_FORMULAS", "true")
        importlib.reload(config)
        assert config.DOCLING_FORMULAS is True

    def test_keyword_extraction_defaults(self, monkeypatch, _empty_config_toml):
        for var in ("KEYWORD_TOP_N", "KEYWORD_MIN_DF", "KEYWORDS_PATH"):
            monkeypatch.delenv(var, raising=False)
        importlib.reload(config)
        assert config.KEYWORD_TOP_N == 40
        assert config.KEYWORD_MIN_DF == 2
        assert config.KEYWORDS_PATH == config.CONTENT_DIR / "keywords.toml"

    def test_keyword_extraction_env_overrides(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("KEYWORD_TOP_N", "7")
        monkeypatch.setenv("KEYWORD_MIN_DF", "3")
        monkeypatch.setenv("KEYWORDS_PATH", "elsewhere/kw.toml")
        importlib.reload(config)
        assert config.KEYWORD_TOP_N == 7
        assert config.KEYWORD_MIN_DF == 3
        assert config.KEYWORDS_PATH == config.CONTENT_DIR / "elsewhere/kw.toml"

    def test_keywords_path_absolute_stays_absolute(self, monkeypatch, tmp_path, _empty_config_toml):
        absolute = tmp_path / "kw.toml"
        monkeypatch.setenv("KEYWORDS_PATH", str(absolute))
        importlib.reload(config)
        assert config.KEYWORDS_PATH == absolute

    def test_missing_config_file_names_the_fix(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CONFIG_PATH", str(tmp_path / "config.toml"))
        with pytest.raises(FileNotFoundError) as excinfo:
            importlib.reload(config)
        message = str(excinfo.value)
        assert "cp config.toml.example config.toml" in message
        assert str(tmp_path / "config.toml") in message

    def test_help_reads_the_defaults_when_the_config_is_missing(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CONFIG_PATH", str(tmp_path / "config.toml"))
        monkeypatch.setattr("sys.argv", ["chitragupta", "doctor", "--help"])
        importlib.reload(config)
        assert config_load._toml == {}
        assert config.CONTENT_DIR == config.PROJECT_ROOT / "content"

    def test_help_is_not_asked_for_after_a_double_dash(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CONFIG_PATH", str(tmp_path / "config.toml"))
        monkeypatch.setattr("sys.argv", ["chitragupta", "x", "--", "--help"])
        with pytest.raises(FileNotFoundError):
            importlib.reload(config)

    def test_custom_config_path(self, monkeypatch, tmp_path):
        custom_toml = tmp_path / "custom.toml"
        custom_toml.write_text(
            '[bib]\npath = "elsewhere.bib"\n[enrich]\nembedding_model = "custom/model"\n'
        )
        monkeypatch.setenv("CONFIG_PATH", str(custom_toml))
        importlib.reload(config)
        assert config.CONFIG_PATH == custom_toml
        assert config.BIB_FILE_PATH == config.PROJECT_ROOT / "elsewhere.bib"
        assert config.EMBEDDING_MODEL == "custom/model"

    def test_min_passage_chars_defaults_to_sixty(self, monkeypatch, _empty_config_toml):
        monkeypatch.delenv("WEBAPP_MIN_PASSAGE_CHARS", raising=False)
        importlib.reload(config)
        assert config.WEBAPP_MIN_PASSAGE_CHARS == 60

    def test_min_passage_chars_is_read_from_the_webapp_table(self, tmp_path, monkeypatch):
        toml = tmp_path / "config.toml"
        toml.write_text("[webapp]\nmin_passage_chars = 0\n", encoding="utf-8")
        monkeypatch.setenv("CONFIG_PATH", str(toml))
        monkeypatch.delenv("WEBAPP_MIN_PASSAGE_CHARS", raising=False)
        importlib.reload(config)
        assert config.WEBAPP_MIN_PASSAGE_CHARS == 0

    def test_min_passage_chars_env_var_wins(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("WEBAPP_MIN_PASSAGE_CHARS", "25")
        importlib.reload(config)
        assert config.WEBAPP_MIN_PASSAGE_CHARS == 25
        monkeypatch.delenv("WEBAPP_MIN_PASSAGE_CHARS")
        importlib.reload(config)

    def test_a_negative_min_passage_chars_is_rejected(self, monkeypatch, _empty_config_toml):
        monkeypatch.setenv("WEBAPP_MIN_PASSAGE_CHARS", "-1")
        with pytest.raises(
            config_load.ConfigValueError, match=r"min_passage_chars \(or WEBAPP_MIN_PASSAGE_CHARS\)"
        ):
            importlib.reload(config)
        monkeypatch.delenv("WEBAPP_MIN_PASSAGE_CHARS")
        importlib.reload(config)

    def test_checks_workers_default_to_three_and_two_slow(self, monkeypatch, _empty_config_toml):
        monkeypatch.delenv("CHECKS_WORKERS", raising=False)
        monkeypatch.delenv("CHECKS_SLOW_WORKERS", raising=False)
        importlib.reload(config)
        assert config.CHECK_WORKERS == 3
        assert config.SLOW_CHECK_WORKERS == 2

    def test_checks_workers_are_read_from_the_checks_table(self, tmp_path, monkeypatch):
        toml = tmp_path / "config.toml"
        toml.write_text("[checks]\nworkers = 5\nslow_workers = 4\n", encoding="utf-8")
        monkeypatch.setenv("CONFIG_PATH", str(toml))
        monkeypatch.delenv("CHECKS_WORKERS", raising=False)
        monkeypatch.delenv("CHECKS_SLOW_WORKERS", raising=False)
        importlib.reload(config)
        assert (config.CHECK_WORKERS, config.SLOW_CHECK_WORKERS) == (5, 4)

    @pytest.mark.parametrize(
        ("workers", "slow", "named"),
        [
            ("1", "1", "checks/workers"),
            ("3", "3", "checks/slow_workers"),
            ("3", "4", "checks/slow_workers"),
        ],
    )
    def test_checks_workers_that_leave_no_quick_worker_are_rejected(
        self, monkeypatch, _empty_config_toml, workers, slow, named
    ):
        monkeypatch.setenv("CHECKS_WORKERS", workers)
        monkeypatch.setenv("CHECKS_SLOW_WORKERS", slow)
        with pytest.raises(config_load.ConfigValueError, match=named):
            importlib.reload(config)
        monkeypatch.delenv("CHECKS_WORKERS")
        monkeypatch.delenv("CHECKS_SLOW_WORKERS")
        importlib.reload(config)


class TestGetOptionalPositiveInt:
    @pytest.fixture(autouse=True)
    def _toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {}})

    def test_missing_key_is_uncapped(self):
        assert config_load._get_optional_positive_int("K", "enrich", "k") is None

    def test_number_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"k": 32}})
        assert config_load._get_optional_positive_int("K", "enrich", "k") == 32

    @pytest.mark.parametrize("raw", ["", "off", "none", "false", "OFF", " off "])
    def test_off_words_work_from_either_source(self, monkeypatch, raw):
        toml_settings(monkeypatch, {"enrich": {"k": raw}})
        assert config_load._get_optional_positive_int("K", "enrich", "k") is None

    def test_env_override_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"k": 32}})
        monkeypatch.setenv("K", "8")
        assert config_load._get_optional_positive_int("K", "enrich", "k") == 8

    def test_a_quoted_integer_is_accepted(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"k": "16"}})
        assert config_load._get_optional_positive_int("K", "enrich", "k") == 16

    @pytest.mark.parametrize("raw", ["0", "-5"])
    def test_non_positive_is_rejected(self, monkeypatch, raw):
        monkeypatch.setenv("K", raw)
        with pytest.raises(config_load.ConfigValueError, match=">= 1"):
            config_load._get_optional_positive_int("K", "enrich", "k")

    def test_nonsense_is_rejected(self, monkeypatch):
        monkeypatch.setenv("K", "lots")
        with pytest.raises(config_load.ConfigValueError, match=">= 1"):
            config_load._get_optional_positive_int("K", "enrich", "k")

    def test_bool_in_toml_is_rejected(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"k": True}})
        with pytest.raises(config_load.ConfigValueError, match=">= 1"):
            config_load._get_optional_positive_int("K", "enrich", "k")

    def test_a_float_is_rejected(self, monkeypatch):
        toml_settings(monkeypatch, {"enrich": {"k": 8.5}})
        with pytest.raises(config_load.ConfigValueError, match=">= 1"):
            config_load._get_optional_positive_int("K", "enrich", "k")


class TestGetOptionalFloat:
    @pytest.fixture(autouse=True)
    def _toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {}})

    def test_missing_key_is_off(self):
        assert config._get_optional_float("T", "parser", "t") is None

    def test_number_from_toml(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"t": 600}})
        assert config._get_optional_float("T", "parser", "t") == 600.0

    @pytest.mark.parametrize("raw", ["", "off", "none", "false", "OFF"])
    def test_env_can_switch_it_off(self, monkeypatch, raw):
        toml_settings(monkeypatch, {"parser": {"t": 600}})
        monkeypatch.setenv("T", raw)
        assert config._get_optional_float("T", "parser", "t") is None

    def test_env_override_wins(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"t": 600}})
        monkeypatch.setenv("T", "90")
        assert config._get_optional_float("T", "parser", "t") == 90.0

    @pytest.mark.parametrize("raw", ["0", "-5"])
    def test_non_positive_is_rejected(self, monkeypatch, raw):
        monkeypatch.setenv("T", raw)
        with pytest.raises(config_load.ConfigValueError, match="positive number"):
            config._get_optional_float("T", "parser", "t")

    def test_nonsense_is_rejected(self, monkeypatch):
        monkeypatch.setenv("T", "soon")
        with pytest.raises(config_load.ConfigValueError, match="positive number"):
            config._get_optional_float("T", "parser", "t")

    def test_bool_in_toml_is_rejected(self, monkeypatch):
        toml_settings(monkeypatch, {"parser": {"t": True}})
        with pytest.raises(config_load.ConfigValueError, match="positive number"):
            config._get_optional_float("T", "parser", "t")

    @pytest.mark.parametrize("raw", ["off", "none", "OFF", " off "])
    def test_off_words_work_from_the_toml_too_not_just_the_env(self, monkeypatch, raw):
        toml_settings(monkeypatch, {"parser": {"t": raw}})
        assert config._get_optional_float("T", "parser", "t", default=1800.0) is None

    def test_default_applies_when_absent(self):
        assert config._get_optional_float("T", "parser", "t", default=1800.0) == 1800.0

    def test_an_explicit_off_beats_a_non_none_default(self, monkeypatch):
        monkeypatch.setenv("T", "off")
        assert config._get_optional_float("T", "parser", "t", default=1800.0) is None

    @pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "Infinity"])
    def test_non_finite_durations_are_rejected(self, monkeypatch, raw):
        monkeypatch.setenv("T", raw)
        with pytest.raises(config_load.ConfigValueError, match="positive number"):
            config._get_optional_float("T", "parser", "t")


class TestDiscoverProjectRoot:
    def test_explicit_env_var_wins(self, tmp_path):
        marked = tmp_path / "marked"
        (marked / "nested").mkdir(parents=True)
        (marked / config.PROJECT_MARKER).write_text("", encoding="utf-8")
        chosen = tmp_path / "elsewhere"
        found = config.discover_project_root(
            cwd=marked / "nested", environ={"CHITRAGUPTA_PROJECT": str(chosen)}
        )
        assert found == chosen.resolve()

    def test_a_relative_env_var_resolves_against_the_cwd(self, tmp_path):
        (tmp_path / "proj").mkdir()
        here = tmp_path / "elsewhere"
        here.mkdir()
        found = config.discover_project_root(cwd=here, environ={"CHITRAGUPTA_PROJECT": "../proj"})
        assert found == (tmp_path / "proj").resolve()
        assert found.is_absolute()

    def test_a_relative_env_var_is_absolute_in_a_real_child(self, tmp_path):
        proj = tmp_path / "proj"
        proj.mkdir()
        (proj / config.PROJECT_MARKER).write_text("", encoding="utf-8")
        other = tmp_path / "other"
        other.mkdir()
        result = run_python(
            "-c",
            "from chitragupta.core import config; print(config.PARSED_DIR)",
            cwd=other,
            env={**os.environ, "CHITRAGUPTA_PROJECT": "../proj"},
            check=True,
        )
        assert Path(result.stdout.strip()) == proj.resolve() / "content" / "parsed"

    def test_walks_up_from_a_nested_cwd(self, tmp_path):
        (tmp_path / config.PROJECT_MARKER).write_text("", encoding="utf-8")
        deep = tmp_path / "content" / "drafts" / "a"
        deep.mkdir(parents=True)
        assert config.discover_project_root(cwd=deep, environ={}) == tmp_path.resolve()

    def test_the_nearest_marker_wins(self, tmp_path):
        (tmp_path / config.PROJECT_MARKER).write_text("", encoding="utf-8")
        inner = tmp_path / "inner"
        inner.mkdir()
        (inner / config.PROJECT_MARKER).write_text("", encoding="utf-8")
        assert config.discover_project_root(cwd=inner, environ={}) == inner.resolve()

    def test_falls_back_to_the_directory_above_the_package(self, tmp_path, monkeypatch):
        checkout = tmp_path / "checkout"
        (checkout / "chitragupta").mkdir(parents=True)
        (checkout / config.PROJECT_MARKER).write_text("", encoding="utf-8")
        monkeypatch.setattr(project_root, "PACKAGE_ROOT", checkout / "chitragupta")
        unrelated = tmp_path / "unrelated"
        unrelated.mkdir()
        assert config.discover_project_root(cwd=unrelated, environ={}) == checkout

    def test_no_project_anywhere_is_none_rather_than_a_guess(self, tmp_path, monkeypatch):
        monkeypatch.setattr(project_root, "PACKAGE_ROOT", tmp_path / "pkg" / "src")
        bare = tmp_path / "bare"
        bare.mkdir()
        assert config.discover_project_root(cwd=bare, environ={}) is None


class TestShipped:
    def test_resolves_beside_the_package(self):
        assert config.shipped("assets", "csl", "ieee.csl") == (
            config.PACKAGE_ROOT.parent / "assets" / "csl" / "ieee.csl"
        )

    def test_the_vendored_assets_it_names_actually_exist(self):
        for path in (
            config.CSL_STYLE_PATH,
            config.VALE_CONFIG_PATH,
            config.SHIPPED_VALE_CONFIG_PATH,
            config.ACRONYMS_DEFAULT_PATH,
            config.STYLE_CONFLICTS_PATH,
        ):
            assert path.is_file(), path


class TestHelpRequested:
    @pytest.mark.parametrize(
        "argv",
        [
            ["p", "-h"],
            ["p", "draft", "gate", "--help"],
            ["p", "a", "-h", "--", "b"],
            ["p", "gate", "--json", "-h"],
            ["p", "draft", "style", "x.md", "--help"],
        ],
    )
    def test_a_help_flag_is_seen(self, argv):
        assert config_load.help_requested(argv)

    @pytest.mark.parametrize(
        "argv",
        [
            ["p"],
            ["-h"],
            ["p", "draft", "gate", "x.md"],
            ["p", "--", "--help"],
            ["p", "gate", "x.md", "--help"],
            ["p", "draft", "gate", "--json", "x.md", "-h"],
        ],
    )
    def test_anything_else_is_not(self, argv):
        assert not config_load.help_requested(argv)

    def test_load_without_the_flag_still_fails(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            config_load.load(tmp_path / "none.toml")

    def test_load_with_the_flag_empties_the_settings(self, tmp_path, monkeypatch):
        toml_settings(monkeypatch, {"a": 1})
        config_load.load(tmp_path / "none.toml", missing_ok=True)
        assert config_load._toml == {}


class TestNoProjectError:
    @pytest.fixture(autouse=True)
    def _no_overrides(self, monkeypatch):
        monkeypatch.delenv("CONFIG_PATH", raising=False)
        monkeypatch.delenv("CHITRAGUPTA_PROJECT", raising=False)

    def test_it_is_a_file_not_found_error(self):
        with pytest.raises(FileNotFoundError) as excinfo:
            config_load.load(Path("none.toml"))
        assert isinstance(excinfo.value, config_load.NoProjectError)

    def test_a_checkout_is_told_to_copy_the_example(self):
        error = config_load.NoProjectError(Path("/p/config.toml"), checkout=True)
        assert "cp config.toml.example config.toml" in str(error)
        assert str(Path("/p/config.toml")) in str(error)
        assert error.fix == "run `cp config.toml.example config.toml`"

    def test_an_installed_package_is_told_to_init(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        error = config_load.NoProjectError(Path("/site/config.toml"), checkout=False)
        text = str(error)
        assert "\n" not in text
        assert f"no config.toml found from {Path.cwd()} upward" in text
        assert "`chitragupta init`" in text
        assert "CHITRAGUPTA_PROJECT" in text
        assert "example" not in text
        assert error.fix == "run `chitragupta init`"

    def test_a_named_project_folder_without_a_config_is_said_so(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path))
        text = str(config_load.NoProjectError(tmp_path / "config.toml", checkout=False))
        assert f"CHITRAGUPTA_PROJECT names {tmp_path}, which holds no config.toml" in text

    def test_a_named_config_file_that_is_absent_is_said_so(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CONFIG_PATH", str(tmp_path / "mine.toml"))
        text = str(config_load.NoProjectError(tmp_path / "mine.toml", checkout=False))
        assert f"CONFIG_PATH names {tmp_path / 'mine.toml'}, which does not exist" in text

    def test_the_kind_is_read_from_a_pyproject_beside_the_package(self, tmp_path, monkeypatch):
        (tmp_path / "chitragupta" / "core").mkdir(parents=True)
        monkeypatch.setattr(config_load, "__file__", str(tmp_path / "chitragupta/core/x.py"))
        assert not config_load.is_checkout()
        (tmp_path / "pyproject.toml").write_text("")
        assert config_load.is_checkout()


class TestAuthorId:
    @staticmethod
    def _read(monkeypatch, toml):
        toml_settings(monkeypatch, toml)
        monkeypatch.delenv("AUTHOR_ID", raising=False)
        return config_author.get_author_id("AUTHOR_ID", "author", "id", default="person")

    @pytest.mark.parametrize("name", ["ana", "ana-b2", "9lives", "a" * 32, "person"])
    def test_author_id_is_read(self, monkeypatch, name):
        assert self._read(monkeypatch, {"author": {"id": name}}) == name

    def test_author_id_defaults_to_person(self, monkeypatch):
        assert self._read(monkeypatch, {}) == "person"

    def test_the_setting_reaches_config(self, tmp_path):
        found = run_python(
            "-c",
            "from chitragupta.core import config; print(config.AUTHOR_ID)",
            env={**os.environ, "AUTHOR_ID": "ana"},
        )
        assert found.stdout.strip() == "ana"

    @pytest.mark.parametrize(
        "name",
        [
            "",
            "Ana",
            "ana b",
            "ana\n",
            "-ana",
            "ana.b",
            "../ana",
            "a" * 33,
            "agents",
            "declared",
            "r0123456789ab",
            "snapshot-003",
            "con",
            "lpt1",
        ],
    )
    def test_a_bad_author_id_is_refused(self, monkeypatch, name):
        with pytest.raises(config_load.ConfigValueError, match="author/id") as refused:
            self._read(monkeypatch, {"author": {"id": name}})
        assert repr(name) in str(refused.value)


@pytest.mark.parametrize(
    ("getter", "kwargs"),
    [
        (config_load._get, {}),
        (config_load._get_float, {"default": 1.0}),
        (config_load._get_int, {"default": 1}),
        (config_load._get_positive_int, {"default": 1}),
        (config_load._get_optional_float, {}),
        (config_load._get_bool, {"default": True}),
        (config_load._get_workers, {"default": 1}),
        (config_load._get_choice, {"default": "a", "choices": ("a", "b")}),
    ],
)
@pytest.mark.parametrize(
    ("node", "shown"), [({"token": "s3cret"}, "a table"), (["s3cret"], "an array")]
)
def test_a_table_or_array_where_a_value_belongs_is_named_not_printed(
    monkeypatch, getter, kwargs, node, shown
):
    monkeypatch.delenv("MY_SETTING", raising=False)
    toml_settings(monkeypatch, {"enrich": {"setting": node}})
    with pytest.raises(config_load.ConfigValueError) as refused:
        getter("MY_SETTING", "enrich", "setting", **kwargs)
    assert "s3cret" not in str(refused.value)
    assert str(refused.value).endswith(f"not {shown}.")


def test_a_malformed_config_toml_is_one_refusal_naming_the_file(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[retrieval\nsecret = "s3cret"\n', encoding="utf-8")
    with pytest.raises(config_load.ConfigValueError) as refused:
        config_load.load(path)
    assert str(refused.value).startswith(f"{path} is not valid TOML: ")
    assert "s3cret" not in str(refused.value)


READ_ONLY = {
    "PACKAGE_ROOT",
    "CONFIG_PATH",
    "CSL_STYLE_PATH",
    "SHIPPED_VALE_CONFIG_PATH",
    "VALE_CONFIG_PATH",
    "ACRONYMS_DEFAULT_PATH",
    "STYLE_CONFLICTS_PATH",
    "SAMPLE_CARDS_DIR",
    "SAMPLE_PROFILES_DIR",
    "CATALOGUE_DIR",
}


class TestTheSandboxMovesEveryPath:
    def test_every_path_is_in_the_sandbox_or_read_only(self, isolated_config, tmp_path):
        outside = {
            name
            for name, value in vars(isolated_config).items()
            if isinstance(value, Path) and not value.is_relative_to(tmp_path)
        }
        assert outside == READ_ONLY

    def test_each_keeps_its_own_place_under_content(self, isolated_config):
        places = isolated_config.content_paths()
        assert places["CONTENT_DIR"] == Path(".")
        assert places["ACTIONS_PATH"] == Path("style", "actions.json")
        assert places["OLD_ACTIONS_PATH"] == Path("actions.json")
        assert "BIB_FILE_PATH" not in places and "LOGS_DIR" not in places

    def test_a_new_constant_needs_no_registration(self, isolated_config, monkeypatch):
        added = isolated_config.CONTENT_DIR / "added.json"
        monkeypatch.setattr(config, "ADDED_PATH", added, raising=False)
        assert config.content_paths()["ADDED_PATH"] == Path("added.json")
