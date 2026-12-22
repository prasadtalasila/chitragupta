import pytest

from chitragupta.core.corpus.doi import bare_doi


@pytest.mark.parametrize(
    "written",
    [
        "10.1000/XYZ123",
        " doi:10.1000/XYZ123 ",
        "DOI: 10.1000/XYZ123",
        "https://doi.org/10.1000/XYZ123",
        "HTTP://DX.DOI.ORG/10.1000/XYZ123",
    ],
)
def test_a_bare_doi_loses_its_prefix_and_keeps_its_case(written):
    assert bare_doi(written) == "10.1000/XYZ123"


def test_text_that_is_no_doi_stays_as_it_is():
    assert bare_doi("see https://doi.org/10.1/x") == "see https://doi.org/10.1/x"
