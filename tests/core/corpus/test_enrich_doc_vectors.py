import os

import pytest

from chitragupta.core.corpus.enrich import doc_vectors


class TestLoadEmbedCacheDegradesCleanly:
    def test_missing_cache_file_is_empty(self, isolated_config):
        assert doc_vectors._load_embed_cache() == {}

    def test_corrupt_json_is_treated_as_empty(self, isolated_config):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_EMBED_CACHE_PATH.write_text("{not valid json", encoding="utf-8")
        assert doc_vectors._load_embed_cache() == {}

    def test_non_dict_top_level_is_treated_as_empty(self, isolated_config):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        isolated_config.TOPIC_EMBED_CACHE_PATH.write_text("[1, 2, 3]", encoding="utf-8")
        assert doc_vectors._load_embed_cache() == {}

    def test_a_valid_cache_round_trips(self, isolated_config):
        cache = {"a2024": {"hash": "x", "model": "m", "method": "v", "embedding": [1.0]}}
        doc_vectors._save_embed_cache(cache)
        assert doc_vectors._load_embed_cache() == cache


class TestSaveEmbedCacheIsAtomic:
    def test_two_writers_never_share_a_temp_file(self, isolated_config, monkeypatch):
        temps = []
        real = os.replace

        def spy(src, dst):
            temps.append(src)
            real(src, dst)

        monkeypatch.setattr(os, "replace", spy)
        doc_vectors._save_embed_cache({"a2024": {"hash": "x"}})
        doc_vectors._save_embed_cache({"a2024": {"hash": "y"}})
        assert len(set(temps)) == 2

    def test_a_write_that_dies_mid_save_leaves_only_the_previous_cache(
        self, isolated_config, monkeypatch
    ):
        old = {"a2024": {"hash": "old", "embedding": [1.0]}}
        doc_vectors._save_embed_cache(old)

        def dying_replace(*a, **kw):
            raise OSError("disk full")

        monkeypatch.setattr(os, "replace", dying_replace)
        with pytest.raises(OSError, match="disk full"):
            doc_vectors._save_embed_cache({"a2024": {"hash": "new", "embedding": [2.0]}})

        assert doc_vectors._load_embed_cache() == old
        cache = isolated_config.TOPIC_EMBED_CACHE_PATH
        assert list(isolated_config.CONTENT_DIR.iterdir()) == [cache]
