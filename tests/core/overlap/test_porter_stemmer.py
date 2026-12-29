import pytest

from chitragupta.core.overlap.porter_stemmer import stem


class TestStem:
    @pytest.mark.parametrize(
        "word, root",
        [
            pytest.param("cats", "cat", id="plural s is stripped"),
            pytest.param("ponies", "poni", id="ies becomes i"),
            pytest.param("sizing", "size", id="ing restores a silent e after at bl iz"),
            pytest.param("hopping", "hop", id="ing undoubles a final consonant"),
            pytest.param("sing", "sing", id="ing alone is kept when the stem has no vowel"),
        ],
    )
    def test_a_word_is_cut_to_its_root(self, word, root):
        assert stem(word) == root

    def test_eed_only_strips_with_positive_measure(self):
        assert stem("agreed") == "agre"
        assert stem("feed") == "feed"

    def test_derivational_suffix_reduces_to_a_root(self):
        assert stem("relational") == "relat"
        assert stem("conditional") == "condit"

    def test_step4_stops_at_the_longest_matching_suffix(self):
        assert stem("argument") == "argument"
        assert stem("agreement") == "agreement"
        assert stem("basement") == "basement"
        assert stem("casement") == "casement"

    def test_short_word_is_returned_unchanged(self):
        assert stem("as") == "as"
        assert stem("is") == "is"

    def test_deterministic_and_idempotent_on_an_already_short_stem(self):
        once = stem("controlling")
        assert stem(once) == once

    def test_unrelated_words_stem_differently(self):
        assert stem("digital") != stem("physical")

    def test_synonym_swap_does_not_converge(self):
        assert stem("continuous") != stem("constant")


class TestWordsOutsideAZ:
    def test_a_word_with_any_other_letter_is_returned_unchanged(self):
        assert [stem(word) for word in ("relations", "relationés", "отношения", "λόγοσ")] == [
            "relat",
            "relationés",
            "отношения",
            "λόγοσ",
        ]
