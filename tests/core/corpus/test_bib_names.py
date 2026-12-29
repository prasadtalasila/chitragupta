import pytest

from chitragupta.core.corpus import bib_names, bib_reader
from chitragupta.core import references_ieee


def _printed(authors):
    entry = references_ieee.format_entry("k", "T", "", {"author": authors})
    return entry.removesuffix(", *T*.")


class TestSplitName:
    @pytest.mark.parametrize(
        "name, expected",
        [
            pytest.param("Doe, Jane", ("Jane", "Doe"), id="comma form is family then given"),
            pytest.param("Jane Doe", ("Jane", "Doe"), id="space form is given then family"),
            pytest.param("Cher", ("", "Cher"), id="a single token is all family"),
            pytest.param("Jane Mary Doe", ("Jane Mary", "Doe"), id="only the last space splits"),
            pytest.param("Doe, Jr., Jane", ("Jr., Jane", "Doe"), id="only the first comma splits"),
            pytest.param(
                "Doe ,   Jane", ("Jane", "Doe"), id="whitespace around the comma is dropped"
            ),
            pytest.param("", ("", ""), id="an empty name is an empty family name"),
        ],
    )
    def test_a_name_splits_into_given_and_family(self, name, expected):
        assert bib_names.split_name(name) == expected


class TestBothCallersUseTheSharedGrammar:
    _NAMES = ["Doe, Jane", "Jane Doe", "Cher", "Jane Mary Doe", "van Beethoven"]

    @pytest.mark.parametrize("name", _NAMES)
    def test_bib_reader_returns_exactly_what_the_helper_split(self, name):
        assert bib_reader._parse_authors(name) == [bib_names.split_name(name)]

    @pytest.mark.parametrize("name", _NAMES)
    def test_references_initializes_exactly_what_the_helper_split(self, name):
        first, last = bib_names.split_name(name)
        initials = " ".join(f"{part[0]}." for part in first.split())
        assert _printed(name) == f"{initials} {last}".strip()

    @pytest.mark.parametrize("name", _NAMES)
    def test_both_modules_agree_on_the_family_name(self, name):
        assert bib_reader._parse_authors(name)[0][1] in _printed(name)

    def test_extending_the_grammar_reaches_both_callers(self, monkeypatch):
        monkeypatch.setattr(bib_names, "split_name", lambda name: ("GIVEN", "FAMILY"))
        assert bib_reader._parse_authors("Doe, Jane") == [("GIVEN", "FAMILY")]
        assert _printed("Doe, Jane") == "G. FAMILY"

    def test_a_corporate_author_does_not_reach_the_shared_grammar(self, monkeypatch):
        monkeypatch.setattr(bib_names, "split_name", lambda name: ("GIVEN", "FAMILY"))
        assert _printed("{IEEE Standards Association}") == "IEEE Standards Association"


class TestSplitAuthors:
    @pytest.mark.parametrize(
        "field, expected",
        [
            pytest.param(
                "Doe, Jane and\n  Roe, Rick",
                (["Doe, Jane", "Roe, Rick"], False),
                id="a wrapped and splits like a spaced one",
            ),
            pytest.param(
                "Sandra Anderson and Rand Paul",
                (["Sandra Anderson", "Rand Paul"], False),
                id="and inside a word does not split",
            ),
            pytest.param(
                "{Barnes and Noble} and Doe, Jane",
                (["{Barnes and Noble}", "Doe, Jane"], False),
                id="a braced name stays one unit",
            ),
            pytest.param(
                "{A {and} B} and C",
                (["{A {and} B}", "C"], False),
                id="nested braces close before the split",
            ),
            pytest.param(
                "{Barnes AND Noble} AND Doe, Jane",
                (["{Barnes AND Noble}", "Doe, Jane"], False),
                id="and in capitals inside braces does not split",
            ),
            pytest.param("others", ([], True), id="others alone is no author"),
        ],
    )
    def test_a_field_splits_into_its_authors(self, field, expected):
        assert bib_names.split_authors(field) == expected

    def test_and_others_is_dropped_and_reported(self):
        assert bib_names.split_authors("Doe, Jane and others") == (["Doe, Jane"], True)
        assert bib_names.split_authors("Doe, Jane and Others") == (["Doe, Jane"], True)

    @pytest.mark.parametrize("separator", ["AND", "And", "aNd"])
    def test_and_in_any_case_separates_authors(self, separator):
        assert bib_names.split_authors(f"Ludwig van Beethoven {separator} Bob Stone") == (
            ["Ludwig van Beethoven", "Bob Stone"],
            False,
        )

    def test_an_empty_field_has_no_authors(self):
        assert bib_names.split_authors("") == ([], False)
        assert bib_names.split_authors("  and  ") == ([], False)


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
        assert _printed("{Barnes and Noble} and Doe, Jane") == "Barnes and Noble and J. Doe"

    def test_references_reads_and_others_as_et_al(self):
        assert _printed("Doe, Jane and others") == "J. Doe et al."

    def test_extending_the_split_reaches_both_callers(self, monkeypatch):
        monkeypatch.setattr(bib_names, "split_authors", lambda field: (["Doe, Jane"], False))
        assert bib_reader._parse_authors("anything") == [("Jane", "Doe")]
        assert _printed("anything") == "J. Doe"
