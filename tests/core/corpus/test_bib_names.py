import pytest

from chitragupta.core.corpus import bib_names, bib_reader
from chitragupta.core import references_ieee


class TestSplitName:
    def test_comma_form_is_family_then_given(self):
        assert bib_names.split_name("Doe, Jane") == ("Jane", "Doe")

    def test_space_form_is_given_then_family(self):
        assert bib_names.split_name("Jane Doe") == ("Jane", "Doe")

    def test_a_single_token_is_all_family(self):
        assert bib_names.split_name("Cher") == ("", "Cher")

    def test_only_the_last_space_splits(self):
        assert bib_names.split_name("Jane Mary Doe") == ("Jane Mary", "Doe")

    def test_only_the_first_comma_splits(self):
        assert bib_names.split_name("Doe, Jr., Jane") == ("Jr., Jane", "Doe")

    def test_whitespace_around_the_comma_is_dropped(self):
        assert bib_names.split_name("Doe ,   Jane") == ("Jane", "Doe")

    def test_an_empty_name_is_an_empty_family_name(self):
        assert bib_names.split_name("") == ("", "")


class TestBothCallersUseTheSharedGrammar:
    _NAMES = ["Doe, Jane", "Jane Doe", "Cher", "Jane Mary Doe", "van Beethoven"]

    @pytest.mark.parametrize("name", _NAMES)
    def test_bib_reader_returns_exactly_what_the_helper_split(self, name):
        assert bib_reader._parse_authors(name) == [bib_names.split_name(name)]

    @pytest.mark.parametrize("name", _NAMES)
    def test_references_initializes_exactly_what_the_helper_split(self, name):
        first, last = bib_names.split_name(name)
        assert (
            references_ieee._format_name(name)
            == f"{references_ieee._initials(first)} {last}".strip()
        )

    @pytest.mark.parametrize("name", _NAMES)
    def test_both_modules_agree_on_the_family_name(self, name):
        assert bib_reader._parse_authors(name)[0][1] in references_ieee._format_name(name)

    def test_extending_the_grammar_reaches_both_callers(self, monkeypatch):
        monkeypatch.setattr(bib_names, "split_name", lambda name: ("GIVEN", "FAMILY"))
        assert bib_reader._parse_authors("Doe, Jane") == [("GIVEN", "FAMILY")]
        assert references_ieee._format_name("Doe, Jane") == "G. FAMILY"

    def test_a_corporate_author_does_not_reach_the_shared_grammar(self, monkeypatch):
        monkeypatch.setattr(bib_names, "split_name", lambda name: ("GIVEN", "FAMILY"))
        assert references_ieee._format_name("{IEEE Standards Association}") == (
            "IEEE Standards Association"
        )


class TestSplitAuthors:
    def test_a_wrapped_and_splits_like_a_spaced_one(self):
        assert bib_names.split_authors("Doe, Jane and\n  Roe, Rick") == (
            ["Doe, Jane", "Roe, Rick"],
            False,
        )

    def test_and_inside_a_word_does_not_split(self):
        assert bib_names.split_authors("Sandra Anderson and Rand Paul") == (
            ["Sandra Anderson", "Rand Paul"],
            False,
        )

    def test_and_others_is_dropped_and_reported(self):
        assert bib_names.split_authors("Doe, Jane and others") == (["Doe, Jane"], True)
        assert bib_names.split_authors("Doe, Jane and Others") == (["Doe, Jane"], True)

    def test_a_braced_name_stays_one_unit(self):
        assert bib_names.split_authors("{Barnes and Noble} and Doe, Jane") == (
            ["{Barnes and Noble}", "Doe, Jane"],
            False,
        )

    def test_nested_braces_close_before_the_split(self):
        assert bib_names.split_authors("{A {and} B} and C") == (["{A {and} B}", "C"], False)

    @pytest.mark.parametrize("separator", ["AND", "And", "aNd"])
    def test_and_in_any_case_separates_authors(self, separator):
        assert bib_names.split_authors(f"Ludwig van Beethoven {separator} Bob Stone") == (
            ["Ludwig van Beethoven", "Bob Stone"],
            False,
        )

    def test_and_in_capitals_inside_braces_does_not_split(self):
        assert bib_names.split_authors("{Barnes AND Noble} AND Doe, Jane") == (
            ["{Barnes AND Noble}", "Doe, Jane"],
            False,
        )

    def test_an_empty_field_has_no_authors(self):
        assert bib_names.split_authors("") == ([], False)
        assert bib_names.split_authors("  and  ") == ([], False)

    def test_others_alone_is_no_author(self):
        assert bib_names.split_authors("others") == ([], True)


class TestIsBraced:
    @pytest.mark.parametrize(
        "name, braced",
        [
            ("{World Health Organization}", True),
            ("{A {and} B}", True),
            ("{\\'E}mile {Zola}", False),
            ("{D}oe, Jane", False),
            ("Doe, {Jane}", False),
            ("Doe, Jane", False),
            ("{unclosed", False),
            ("", False),
        ],
    )
    def test_only_a_name_that_is_one_braced_group_counts(self, name, braced):
        assert bib_names.is_braced(name) is braced


class TestFullName:
    @pytest.mark.parametrize(
        "name, full",
        [
            ("Doe, Jane", "Jane Doe"),
            ("Jane Doe", "Jane Doe"),
            ("Cher", "Cher"),
            ("{IEEE Standards Association}", "IEEE Standards Association"),
            ("  Doe, Jane ", "Jane Doe"),
        ],
    )
    def test_a_name_reads_given_then_family(self, name, full):
        assert bib_names.full_name(name) == full


class TestBothCallersSplitTheFieldAlike:
    def test_bib_reader_drops_and_others(self):
        assert bib_reader._parse_authors("Doe, Jane and others") == [("Jane", "Doe")]

    def test_bib_reader_keeps_a_braced_name_whole(self):
        assert len(bib_reader._parse_authors("{Barnes and Noble} and Doe, Jane")) == 2

    def test_references_keeps_a_braced_name_whole(self):
        assert references_ieee._format_authors("{Barnes and Noble} and Doe, Jane") == (
            "Barnes and Noble and J. Doe"
        )

    def test_references_reads_and_others_as_et_al(self):
        assert references_ieee._format_authors("Doe, Jane and others") == "J. Doe et al."

    def test_extending_the_split_reaches_both_callers(self, monkeypatch):
        monkeypatch.setattr(bib_names, "split_authors", lambda field: (["Doe, Jane"], False))
        assert bib_reader._parse_authors("anything") == [("Jane", "Doe")]
        assert references_ieee._format_authors("anything") == "J. Doe"
