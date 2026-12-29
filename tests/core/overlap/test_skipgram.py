import json

import pytest

from chitragupta.core import config, overlap
from chitragupta.core.overlap import skipgram
from tests.conftest import add_parsed_item
from tests.substitutes import before_fingerprinting


class TestStemFilter:
    def test_stopwords_are_dropped(self):
        stems, positions = skipgram.stem_filter(["the", "validation", "of", "twins"])
        assert stems == ["valid", "twin"]
        assert positions == [1, 3]

    def test_positions_index_the_original_list(self):
        words = ["digital", "the", "twin", "a", "requires"]
        stems, positions = skipgram.stem_filter(words)
        assert [words[p] for p in positions] == ["digital", "twin", "requires"]

    def test_a_purely_numeric_token_is_kept_unstemmed(self):
        stems, positions = skipgram.stem_filter(["figure", "2024", "shows"])
        assert stems == ["figur", "2024", "show"]
        assert positions == [0, 1, 2]

    def test_all_stopwords_yields_empty(self):
        assert skipgram.stem_filter(["the", "a", "of"]) == ([], [])


class TestSkipgramPostings:
    def test_identical_text_matches_on_both_families(self):
        words = (
            "the validation of a digital twin requires continuous comparison "
            "against measurements taken from the physical asset"
        ).split()
        a = skipgram.skipgram_postings(words, skipgram.DEFAULT_N)
        b = skipgram.skipgram_postings(words, skipgram.DEFAULT_N)
        assert a == b
        assert len(a) >= 1

    def test_wholly_different_text_shares_no_hash(self):
        a = skipgram.skipgram_postings(
            (
                "the validation of a digital twin requires continuous comparison "
                "against measurements taken from the physical asset"
            ).split(),
            skipgram.DEFAULT_N,
        )
        b = skipgram.skipgram_postings(
            (
                "a recipe for sourdough bread needs flour water salt and patient "
                "overnight fermentation before baking"
            ).split(),
            skipgram.DEFAULT_N,
        )
        assert {h for h, _s, _e in a}.isdisjoint({h for h, _s, _e in b})

    def test_a_single_word_substitution_only_breaks_its_own_family(self):
        source = (
            "the validation of a digital twin requires continuous comparison "
            "against measurements taken from the physical asset"
        ).split()
        edited = list(source)
        edited[4] = "physical"  # even index

        n = skipgram.DEFAULT_N
        source_odd = {h for h, s, _e in skipgram.skipgram_postings(source, n) if s % 2 == 1}
        edited_odd = {h for h, s, _e in skipgram.skipgram_postings(edited, n) if s % 2 == 1}
        assert source_odd
        assert source_odd == edited_odd

    def test_a_stopword_for_content_word_swap_at_a_fixed_position_still_matches(self):
        source = (
            "the validation of a digital twin requires continuous "
            "comparison against measurements taken from the physical asset"
        ).split()
        draft = (
            "the validation of one digital twin requires constant "
            "comparison against measurements drawn from the physical plant"
        ).split()
        n = skipgram.DEFAULT_N
        source_hashes = {h for h, _s, _e in skipgram.skipgram_postings(source, n)}
        draft_postings = skipgram.skipgram_postings(draft, n)
        assert any(h in source_hashes for h, _s, _e in draft_postings), (
            "no skip-gram survived a same-position stopword/content-word swap"
        )

    def test_start_and_end_bound_the_matched_window(self):
        words = "alpha beta gamma delta epsilon zeta eta theta iota".split()
        for gh, start, end in skipgram.skipgram_postings(words, 3):
            assert 0 <= start < end <= len(words)

    def test_too_few_family_members_yields_no_postings(self):
        assert (
            skipgram.skipgram_postings("alpha beta gamma delta".split(), skipgram.DEFAULT_N) == []
        )


class TestNumericWindowsAreNotEvidence:
    def test_an_all_numeric_table_row_yields_no_postings(self):
        assert (
            skipgram.skipgram_postings("1 4 2 7 3 9 0 6 5 8 2 3 8 1".split(), skipgram.DEFAULT_N)
            == []
        )

    def test_a_figure_among_content_words_still_yields_postings(self):
        words = (
            "annual revenue reached 48 2 billion dollars during the "
            "2021 fiscal year across every regional market"
        ).split()
        starts = [s for _h, s, _e in skipgram.skipgram_postings(words, 5)]
        assert 0 in starts, "a window holding a figure among content words was dropped"

    def test_the_bar_is_fewer_than_half_the_window(self):
        three = "the 1 the alpha the 2 the beta the 3".split()
        two = "the 1 the alpha the 2 the beta the delta".split()
        assert skipgram.skipgram_postings(three, 5) == []
        assert len(skipgram.skipgram_postings(two, 5)) == 1


class TestGradedParaphraseDetection:
    SOURCE = (
        "the validation of a digital twin requires continuous comparison "
        "against measurements taken from the physical asset every single "
        "time an engineer wants a trustworthy answer about the system"
    ).split()

    @staticmethod
    def _swap_every_nth_word(words, stride, replacement="X"):
        edited = list(words)
        for i in range(stride - 1, len(edited), stride):
            edited[i] = f"{replacement}{i}"
        return edited

    @pytest.mark.parametrize("stride", [4, 6, 8, 10])
    def test_every_nth_word_swap_is_caught(self, stride):
        n = skipgram.DEFAULT_N
        edited = self._swap_every_nth_word(self.SOURCE, stride)
        source_hashes = {h for h, _s, _e in skipgram.skipgram_postings(self.SOURCE, n)}
        edited_postings = skipgram.skipgram_postings(edited, n)
        assert any(h in source_hashes for h, _s, _e in edited_postings), (
            f"no skip-gram survived an every-{stride}th-word swap"
        )

    def test_a_full_clean_restatement_is_not_caught(self):
        restated = (
            "engineers routinely check that a simulated model still tracks "
            "its physical counterpart by repeatedly measuring the gap "
            "between what each one reports"
        ).split()
        n = skipgram.DEFAULT_N
        source_hashes = {h for h, _s, _e in skipgram.skipgram_postings(self.SOURCE, n)}
        restated_hashes = {h for h, _s, _e in skipgram.skipgram_postings(restated, n)}
        assert source_hashes.isdisjoint(restated_hashes)


class TestFingerprintDocument:
    def test_cache_file_is_written(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text(
            "the validation of a digital twin requires continuous "
            "comparison against measurements taken from physical assets"
        )
        skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=5)
        cache_path = config.OVERLAP_DIR / "docs" / "smith_2024.skipgram.fpr"
        assert cache_path.exists()
        data = json.loads(cache_path.read_text())
        assert data["n"] == 5
        assert data["key"][0] == "hash1"

    def test_unchanged_key_reuses_cache_without_rebuilding(
        self, isolated_config, tmp_path, monkeypatch
    ):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text(
            "digital twins require continuous validation against physical measurements"
        )
        first = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=5)

        def _boom(*a, **kw):
            raise AssertionError("should not rebuild when the cache key is unchanged")

        before_fingerprinting(monkeypatch, _boom)
        second = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=5)
        assert second.postings == first.postings

    def test_changed_pdf_hash_triggers_rebuild(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text(
            "digital twins require continuous validation against physical measurements"
        )
        skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=5)
        second = skipgram.fingerprint_document("smith_2024", "hash2", str(parsed), n=5)
        assert second.key[0] == "hash2"

    def test_changed_n_triggers_rebuild(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text("alpha beta gamma delta epsilon zeta eta theta iota kappa")
        fp5 = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=5)
        fp4 = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=4)
        assert fp5.n == 5
        assert fp4.n == 4

    def test_non_dict_cache_content_is_treated_as_miss(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text("alpha beta gamma delta epsilon")
        cache_path = config.OVERLAP_DIR / "docs" / "smith_2024.skipgram.fpr"
        cache_path.parent.mkdir(parents=True)
        cache_path.write_text("[1, 2, 3]")
        fp = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=4)
        assert fp.n == 4

    def test_non_list_postings_field_is_treated_as_miss(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text("alpha beta gamma delta epsilon")
        key = skipgram._fingerprint_key("hash1", str(parsed))
        cache_path = config.OVERLAP_DIR / "docs" / "smith_2024.skipgram.fpr"
        cache_path.parent.mkdir(parents=True)
        cache_path.write_text(
            json.dumps(
                {
                    "tokenizer_version": skipgram._TOKENIZER_VERSION,
                    "n": 4,
                    "key": key,
                    "postings": "nope",
                }
            )
        )
        fp = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=4)
        assert fp.n == 4

    def test_malformed_posting_entry_is_treated_as_miss(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text("alpha beta gamma delta epsilon")
        key = skipgram._fingerprint_key("hash1", str(parsed))
        cache_path = config.OVERLAP_DIR / "docs" / "smith_2024.skipgram.fpr"
        cache_path.parent.mkdir(parents=True)
        cache_path.write_text(
            json.dumps(
                {
                    "tokenizer_version": skipgram._TOKENIZER_VERSION,
                    "n": 4,
                    "key": key,
                    "postings": [["not-an-int", 1, 0]],
                }
            )
        )
        fp = skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=4)
        assert fp.n == 4

    def test_own_cache_file_is_independent_of_the_exact_tiers(self, isolated_config, tmp_path):
        parsed = tmp_path / "smith_2024.txt"
        parsed.write_text(
            "digital twins require continuous validation against physical measurements"
        )
        overlap.fingerprint_document("smith_2024", "hash1", str(parsed), n=8)
        skipgram.fingerprint_document("smith_2024", "hash1", str(parsed), n=5)
        assert (config.OVERLAP_DIR / "docs" / "smith_2024.fpr").exists()
        assert (config.OVERLAP_DIR / "docs" / "smith_2024.skipgram.fpr").exists()


class TestBuildCorpusIndex:
    def test_empty_corpus_returns_empty_index(self, isolated_config):
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == []
        assert len(index.grams) == 0

    def test_index_is_sorted_and_lookup_finds_a_known_gram(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "smith_2024",
            "the validation of a digital twin requires continuous comparison "
            "against measurements taken from the physical asset",
        )
        add_parsed_item(
            ledger_con,
            tmp_path,
            "doe_2023",
            "a recipe for sourdough bread needs flour water salt and patient "
            "overnight fermentation before baking",
        )
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == ["doe_2023", "smith_2024"]
        assert list(index.grams) == sorted(index.grams)

    def test_unchanged_corpus_is_a_full_cache_hit(self, ledger_con, tmp_path, monkeypatch):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "smith_2024",
            "digital twins require continuous validation against physical measurements",
        )
        skipgram.build_corpus_index(n=5)

        def _boom(*a, **kw):
            raise AssertionError("must not re-fingerprint an unchanged corpus")

        before_fingerprinting(monkeypatch, _boom)
        second = skipgram.build_corpus_index(n=5)
        assert second.citekeys == ["smith_2024"]

    def test_header_not_a_dict_triggers_rebuild(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con, tmp_path, "smith_2024", "digital twins require continuous validation"
        )
        skipgram.build_corpus_index(n=5)
        (config.OVERLAP_DIR / "skipgram_index.json").write_text("[1, 2, 3]")
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == ["smith_2024"]

    def test_header_version_mismatch_triggers_rebuild(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con, tmp_path, "smith_2024", "digital twins require continuous validation"
        )
        skipgram.build_corpus_index(n=5)
        header_path = config.OVERLAP_DIR / "skipgram_index.json"
        header = json.loads(header_path.read_text())
        header["version"] = 999
        header_path.write_text(json.dumps(header))
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == ["smith_2024"]

    def test_header_citekeys_not_a_list_triggers_rebuild(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con, tmp_path, "smith_2024", "digital twins require continuous validation"
        )
        skipgram.build_corpus_index(n=5)
        header_path = config.OVERLAP_DIR / "skipgram_index.json"
        header = json.loads(header_path.read_text())
        header["citekeys"] = "not-a-list"
        header_path.write_text(json.dumps(header))
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == ["smith_2024"]

    def test_missing_index_bin_triggers_rebuild(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con, tmp_path, "smith_2024", "digital twins require continuous validation"
        )
        skipgram.build_corpus_index(n=5)
        (config.OVERLAP_DIR / "skipgram_index.bin").unlink()
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == ["smith_2024"]
        assert (config.OVERLAP_DIR / "skipgram_index.bin").exists()

    def test_truncated_index_bin_triggers_rebuild(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "smith_2024",
            "the validation of a digital twin requires continuous comparison "
            "against measurements taken from the physical asset",
        )
        skipgram.build_corpus_index(n=5)
        bin_path = config.OVERLAP_DIR / "skipgram_index.bin"
        original = bin_path.read_bytes()
        assert original, "fixture text produced no postings -- nothing to truncate"
        bin_path.write_bytes(original[:-1])
        index = skipgram.build_corpus_index(n=5)
        assert index.citekeys == ["smith_2024"]

    def test_postings_for_gram_returns_citekey_page_position(self, ledger_con, tmp_path):
        add_parsed_item(
            ledger_con,
            tmp_path,
            "smith_2024",
            "the validation of a digital twin requires continuous comparison "
            "against measurements taken from the physical asset",
        )
        index = skipgram.build_corpus_index(n=5)
        assert len(index.grams) > 0
        gh = index.grams[0]
        postings = overlap.postings_for_gram(index, gh)
        assert postings
        for citekey, page, position in postings:
            assert citekey == "smith_2024"
            assert page >= 1
            assert position >= 0


def test_each_tiers_files_keep_the_names_and_fields_an_earlier_release_wrote(ledger_con, tmp_path):
    add_parsed_item(ledger_con, tmp_path, "smith_2024", "digital twins need validation " * 4)
    overlap.build_corpus_index()
    skipgram.build_corpus_index()
    written = {
        p.relative_to(config.OVERLAP_DIR).as_posix() for p in config.OVERLAP_DIR.rglob("*.*")
    }
    assert written == {
        "docs/smith_2024.fpr",
        "docs/smith_2024.skipgram.fpr",
        "index.bin",
        "index.json",
        "skipgram_index.bin",
        "skipgram_index.json",
    }
    for name in written - {"index.bin", "skipgram_index.bin"}:
        held = json.loads((config.OVERLAP_DIR / name).read_text(encoding="utf-8"))
        fields = ["tokenizer_version", "n", "key"]
        if name.startswith("docs/"):
            assert list(held) == [*fields, "postings"]
        else:
            assert list(held) == ["version", *fields, "citekeys", "count"]
            assert held["version"] == 1
