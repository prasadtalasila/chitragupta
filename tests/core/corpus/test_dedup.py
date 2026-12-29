import pytest

from chitragupta.core.corpus import dedup

from tests.conftest import make_reference


class TestNormalizeTitle:
    @pytest.mark.parametrize(
        "title, expected",
        [
            pytest.param(
                "Digital {Twin} {Platform}",
                "digital twin platform",
                id="strips braces and lowercases",
            ),
            pytest.param(
                "A Paper: Part I -- Overview!",
                "a paper part i overview",
                id="collapses punctuation and whitespace",
            ),
            pytest.param(
                "Untitled", "", id="bib readers missing title placeholder normalises to empty"
            ),
            pytest.param("???", "", id="punctuation only title normalises to empty"),
        ],
    )
    def test_a_title_is_normalised(self, title, expected):
        assert dedup._normalize_title(title) == expected


class TestNormalizeDoi:
    def test_strips_url_prefix(self):
        assert dedup._normalize_doi("https://doi.org/10.1000/xyz123") == "10.1000/xyz123"

    def test_strips_doi_colon_prefix(self):
        assert dedup._normalize_doi("doi:10.1000/xyz123") == "10.1000/xyz123"

    def test_lowercases_and_strips_whitespace(self):
        assert dedup._normalize_doi("  10.1000/XYZ123  ") == "10.1000/xyz123"


class TestFindDuplicates:
    def test_no_duplicates_among_distinct_references(self):
        refs = [
            make_reference(citekey="a2024", title="Digital Twins"),
            make_reference(citekey="b2024", title="Composable Architectures"),
        ]
        assert dedup.find_duplicates(refs) == []

    def test_shared_doi_is_flagged(self):
        refs = [
            make_reference(citekey="a2024", title="Title A", doi="10.1000/xyz"),
            make_reference(
                citekey="b2024", title="Title B (preprint)", doi="https://doi.org/10.1000/xyz"
            ),
        ]
        groups = dedup.find_duplicates(refs)
        assert len(groups) == 1
        assert {r.citekey for r in groups[0]} == {"a2024", "b2024"}

    def test_the_old_and_new_doi_resolver_are_one_doi(self):
        refs = [
            make_reference(citekey="a2024", title="Title A", doi="http://dx.doi.org/10.1000/xyz"),
            make_reference(citekey="b2024", title="Title B", doi="https://doi.org/10.1000/xyz"),
        ]
        (group,) = dedup.find_duplicates(refs)
        assert {r.citekey for r in group} == {"a2024", "b2024"}

    def test_shared_title_different_case_and_braces_is_flagged(self):
        refs = [
            make_reference(citekey="a2024", title="Digital {Twin} Platform"),
            make_reference(citekey="b2024", title="digital twin platform"),
        ]
        groups = dedup.find_duplicates(refs)
        assert len(groups) == 1
        assert {r.citekey for r in groups[0]} == {"a2024", "b2024"}

    def test_three_way_title_match_grouped_together(self):
        refs = [
            make_reference(citekey="a2024", title="Same Title"),
            make_reference(citekey="b2024", title="Same Title"),
            make_reference(citekey="c2024", title="Same Title"),
        ]
        groups = dedup.find_duplicates(refs)
        assert len(groups) == 1
        assert {r.citekey for r in groups[0]} == {"a2024", "b2024", "c2024"}

    def test_doi_match_not_double_reported_via_title(self):
        refs = [
            make_reference(citekey="a2024", title="Same Title", doi="10.1000/xyz"),
            make_reference(citekey="b2024", title="Same Title", doi="10.1000/xyz"),
        ]
        groups = dedup.find_duplicates(refs)
        assert len(groups) == 1

    def test_missing_doi_and_title_do_not_crash(self):
        refs = [
            make_reference(citekey="a2024", title="", doi=None),
            make_reference(citekey="b2024", title="", doi=None),
        ]
        assert dedup.find_duplicates(refs) == []

    def test_empty_reference_list(self):
        assert dedup.find_duplicates([]) == []

    def test_entries_missing_a_title_are_not_flagged_as_duplicates(self):
        refs = [
            make_reference(citekey="a2024", title="Untitled"),
            make_reference(citekey="b2024", title="Untitled"),
        ]
        assert dedup.find_duplicates(refs) == []

    def test_punctuation_only_titles_are_not_flagged_as_duplicates(self):
        refs = [
            make_reference(citekey="a2024", title="???"),
            make_reference(citekey="b2024", title="---"),
        ]
        assert dedup.find_duplicates(refs) == []
