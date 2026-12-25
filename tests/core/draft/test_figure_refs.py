import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft import figure_refs

RECORDS = [
    {
        "page": 7,
        "caption": "Figure 3. Sensor placement",
        "cite": "Figure 3 of [@a2024], p.7",
        "image": "a2024_artifacts/picture_000002.png",
    },
    {
        "page": 9,
        "caption": None,
        "cite": "the figure on p.9 of [@a2024]",
        "image": None,
    },
    {
        "page": 12,
        "caption": "Fig. 14.3. Example",
        "cite": "Figure 14.3 of [@a2024], p.12",
        "image": "a2024_artifacts/picture_000005.png",
    },
    {
        "page": 11,
        "caption": "Fig. 14. An illustrative schematic",
        "cite": "Figure 14 of [@a2024], p.11",
        "image": "a2024_artifacts/picture_000004.png",
    },
    {
        "page": 15,
        "caption": "Fig. 14 duplicate label",
        "cite": "Figure 14 of [@a2024], p.15",
        "image": "a2024_artifacts/picture_000006.png",
    },
]


def _index(records=RECORDS):
    path = config.DOCLING_DIR / "a2024.figures.json"
    path.write_text(json.dumps(records), encoding="utf-8")


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("as shown in Fig. 2, the", ["2"]),
        ("(Fig 5)", ["5"]),
        ("Figure 3 and FIGURE 7", ["3", "7"]),
        ("Figs. 5 and 6", ["5", "6"]),
        ("Figures 2, 3 and 5", ["2", "3", "5"]),
        ("Figures 2–4", ["2", "3", "4"]),
        ("Figs. 2-4", ["2", "3", "4"]),
        ("Fig. 4b", ["4"]),
        ("Fig. 4(b)", ["4"]),
        ("Fig. 14.3 shows", ["14.3"]),
        ("see Fig. 3.", ["3"]),
        ("see Fig. 3. Then", ["3"]),
        ("we configure 3 nodes", []),
        ("transfigure 2", []),
        ("Table 3", []),
        ("Fig. 2 and again Fig. 2", ["2"]),
        ("Figs. 1 & 2", ["1", "2"]),
        ("figure 9 in prose", ["9"]),
        ("Figures 1–100", ["1"]),
        ("Figures 5–3", ["5", "3"]),
        ("Figures 1-20 and 22", [str(n) for n in range(1, 21)]),
    ],
)
def test_references_numbers(text, numbers):
    assert [ref["number"] for ref in figure_refs.references(text)] == numbers


def test_references_keep_the_panel_and_raw_text():
    assert figure_refs.references("Fig. 4(b) and Fig. 2c") == [
        {"number": "4", "panel": "b", "raw": "Fig. 4(b)"},
        {"number": "2", "panel": "c", "raw": "Fig. 2c"},
    ]


@pytest.mark.parametrize(
    ("caption", "number"),
    [
        ("Fig. 14. An illustrative", "14"),
        ("Figure 1: Reference", "1"),
        ("FIGURE 7 Architectural", "7"),
        ("Fig. 14.3. Example", "14.3"),
        (None, None),
        ("Sensor placement", None),
        ("Sensor placement, as in Figure 2", None),
    ],
)
def test_caption_number(caption, number):
    assert figure_refs.caption_number(caption) == number


def test_resolve_reports_matched_and_unresolved(figured_paper):
    _index()
    assert figure_refs.resolve("a2024", "as in Figure 3 and Fig. 8") == {
        "status": "indexed",
        "cites": ["Figure 3 of [@a2024], p.7"],
        "unresolved": ["Fig. 8"],
    }


def test_resolve_keeps_chapter_numbers_whole(figured_paper):
    _index()
    assert figure_refs.resolve("a2024", "Fig. 14.3 then Fig. 14")["cites"] == [
        "Figure 14.3 of [@a2024], p.12",
        "Figure 14 of [@a2024], p.11",
    ]


def test_resolve_without_an_index(figured_paper):
    assert figure_refs.resolve("a2024", "Figure 3") == {
        "status": "not_indexed",
        "cites": [],
        "unresolved": [],
    }


def test_resolve_with_no_reference(figured_paper):
    _index()
    assert figure_refs.resolve("a2024", "no figures here") == {
        "status": "indexed",
        "cites": [],
        "unresolved": [],
    }


def test_resolver_reads_each_index_once(figured_paper, monkeypatch):
    _index()
    calls = []
    real = figure_refs.draft_figures.figures

    def counting(citekey):
        calls.append(citekey)
        return real(citekey)

    monkeypatch.setattr(figure_refs.draft_figures, "figures", counting)
    resolver = figure_refs.Resolver()
    resolver.resolve("a2024", "Figure 3")
    resolver.resolve("a2024", "Figure 14")
    assert calls == ["a2024"]


def test_a_huge_range_is_capped_before_it_is_built():
    numbers = [ref["number"] for ref in figure_refs.references("Figures 1-999999999999")]
    assert numbers == ["1"]


def test_an_untrustworthy_index_reads_as_not_indexed(figured_paper):
    _index([{**RECORDS[0], "image": "../../outside.png"}])
    assert figure_refs.resolve("a2024", "Figure 3")["status"] == "not_indexed"


def test_a_truncated_index_reads_as_not_indexed(figured_paper):
    (config.DOCLING_DIR / "a2024.figures.json").write_text('[{"page": 7, "cap', encoding="utf-8")
    assert figure_refs.resolve("a2024", "Figure 3")["status"] == "not_indexed"


def test_a_captioned_record_without_a_cite_reads_as_not_indexed(figured_paper):
    _index([{"page": 7, "caption": "Figure 3. Sensor placement", "image": None}])
    assert figure_refs.resolve("a2024", "Figure 3")["status"] == "not_indexed"


def test_a_citekey_the_ledger_lacks_reads_as_not_indexed(figured_paper):
    assert figure_refs.resolve("gone2024", "Figure 3")["status"] == "not_indexed"


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("Fig. 2 - 2020 data", ["2"]),
        ("Figs. 2-30", ["2"]),
        ("Figs. 2-22", [str(n) for n in range(2, 23)][:20]),
    ],
)
def test_a_range_past_the_cap_is_not_a_range(text, numbers):
    assert [ref["number"] for ref in figure_refs.references(text)] == numbers
