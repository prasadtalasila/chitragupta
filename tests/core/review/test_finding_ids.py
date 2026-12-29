import pytest

from chitragupta.core.review import (
    _citation_provenance_render,
    _citekey_union_render,
    _claim_support_render,
    _quotation_render,
    citation_coverage,
    synthesis,
    uncited_prose,
)
from chitragupta.core.review.agenda import _identity
from chitragupta.core.review.verbatim_check import _shared


@pytest.mark.parametrize(
    "found, filed",
    [
        (citation_coverage.finding_id("key_1", "uncited_candidates"), "d1ea97f089ae"),
        (synthesis.finding_id("section", "Łódź twins."), "d8bd74f23b8e"),
        (_citation_provenance_render.finding_id("key_1", "A claim."), "a6356bfc4f57"),
        (_claim_support_render.finding_id("key_1", "A claim."), "a6356bfc4f57"),
        (_citekey_union_render.finding_id("key_1", "dropped"), "649cdf2ed231"),
        (_quotation_render.finding_id("key_1", "a quoted span"), "27c779e9b707"),
        (_shared.finding_id("key_1", 3, "a copied run"), "f22e2de24dfa"),
        (
            _identity.item_id("verbatim", "copied", "Method", "key_1", "a copied run"),
            "df2cc285d67a",
        ),
        (
            _identity.item_id("uncited", "uncited-claim", None, None, "A sentence."),
            "59eb92ae007a",
        ),
        (uncited_prose.finding_id(None, "A sentence."), "59eb92ae007a"),
    ],
    ids=[
        "coverage",
        "synthesis",
        "provenance",
        "support",
        "union",
        "quotation",
        "verbatim",
        "item",
        "item-without-section-or-citekey",
        "uncited",
    ],
)
def test_an_id_already_filed_still_names_its_finding(found, filed):
    assert found == filed
