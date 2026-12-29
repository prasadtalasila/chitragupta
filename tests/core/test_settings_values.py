import pytest

from chitragupta.core import settings
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import values


@pytest.mark.parametrize(
    "name,text",
    [
        ("retrieval.b", "1.5"),
        ("retrieval.k1", "nan"),
        ("retrieval.k1", "inf"),
        ("review.check_count", "0"),
        ("review.check_count", "true"),
        ("parser.workers", "true"),
        ("parser.workers", "0"),
        ("parser.backend", "word"),
        ("parser.ocr", "maybe"),
        ("author.id", "agents"),
        ("parser.stall_timeout", "0"),
        ("provenance.weak_score", "nan"),
        ("content.dir", ""),
        ("bib.path", ""),
        ("enrich.embedding_model", " "),
        ("style.language", "en\udcff"),
    ],
)
def test_a_value_the_loader_would_refuse_is_refused(name, text):
    with pytest.raises(Refusal, match=name):
        values.parse(settings.by_name(name), text)


@pytest.mark.parametrize(
    "name,text,value",
    [
        ("parser.backend", " Docling ", "docling"),
        ("parser.workers", "AUTO", "auto"),
        ("parser.workers", "4", 4),
        ("parser.stall_timeout", "off", None),
        ("parser.stall_timeout", "1800", 1800.0),
        ("enrich.support_premise_topk", "128", 128),
        ("enrich.support_premise_topk", "off", None),
        ("parser.ocr", "true", True),
        ("style.language", "", ""),
        ("style.acronyms", "", ""),
        ("retrieval.b", "0.5", 0.5),
    ],
)
def test_a_good_value_is_read_as_the_loader_reads_it(name, text, value):
    assert values.parse(settings.by_name(name), text) == value


@pytest.mark.parametrize("value,text", [(None, "off"), (True, "true"), (3, "3"), ("a", "a")])
def test_a_value_is_shown_as_it_is_typed(value, text):
    assert values.to_text(value) == text
