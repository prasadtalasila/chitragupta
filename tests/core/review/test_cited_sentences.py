import pytest

from chitragupta.core.review import sources
from tests.conftest import REPO_ROOT
from tests.kits.draft import drafted_as

A, B = "sample_dt_overview_2024", "sample_dt_sync_2023"
DRAFTS = REPO_ROOT / "docs/examples/sample-project/content/drafts"
SAMPLES = sorted(DRAFTS.glob("*/*.md")) + sorted(DRAFTS.glob("*/*.tex"))


@pytest.fixture(autouse=True)
def _ledger(ledger_con):
    return ledger_con


def _sentences(text, name="survey.md"):
    return sources.build_sources(drafted_as(text, name))["sentences"]


def _places(sentence):
    return {each["citekey"]: each["places"] for each in sentence["citekeys"]}


def test_a_sentence_holds_each_of_its_citekeys_once_with_every_place():
    text = f"Twins [@{A}] drift [@{B}] and lag [@{A}].\n"
    [sentence] = _sentences(text)
    places = _places(sentence)
    assert list(places) == [A, B]
    assert [(p["line"], p["from_col"]) for p in places[A]] == [
        (1, text.index("@")),
        (1, text.rindex("@")),
    ]
    assert places[A][0]["to_col"] - places[A][0]["from_col"] == len(A) + 1
    assert len(places[B]) == 1


def test_two_sentences_on_one_line_are_two_entries():
    first, second = _sentences(f"Twins drift [@{A}]. Twins lag [@{B}].\n")
    assert [each["citekey"] for each in first["citekeys"]] == [A]
    assert [each["citekey"] for each in second["citekeys"]] == [B]
    assert first["span"]["to_col"] <= second["span"]["from_col"]


def test_a_wrapped_citation_places_each_key_on_its_own_line():
    [sentence] = _sentences(f"Twins drift [@{A};\n@{B}].\n")
    places = _places(sentence)
    assert [p["line"] for p in places[A]] == [1]
    assert [p["line"] for p in places[B]] == [2]
    assert places[B][0]["from_col"] == 0


def test_columns_count_characters():
    [sentence] = _sentences(f"\U0001f642 Twins [@{A}].\n")
    [place] = _places(sentence)[A]
    assert (place["from_col"], place["to_col"]) == (9, 9 + len(f"@{A}"))


def test_a_latex_key_is_the_bare_key():
    [sentence] = _sentences(f"Twins drift \\cite{{{A}}}.\n", "chapter.tex")
    [place] = _places(sentence)[A]
    assert (place["from_col"], place["to_col"]) == (18, 18 + len(A))


def test_a_citekey_repeated_across_sentences_of_a_list_item_keeps_one_entry_per_sentence():
    text = f"- Twins drift [@{A}] [@{B}]. Twins lag [@{A}].\n"
    first, second = _sentences(text)
    assert [each["citekey"] for each in first["citekeys"]] == [A, B]
    assert [each["citekey"] for each in second["citekeys"]] == [A]


@pytest.mark.parametrize("path", SAMPLES, ids=lambda path: path.name)
def test_every_card_is_named_exactly_once(path):
    payload = sources.build_sources(drafted_as(path.read_text(encoding="utf-8"), path.name))
    named = [each["card"] for s in payload["sentences"] for each in s["citekeys"]]
    assert sorted(named) == sorted(card["key"] for card in payload["cards"])
    assert len(set(named)) == len(named)


def test_a_backticked_key_and_a_fenced_one_have_no_place():
    text = f"Twins drift [@{A}] and `@{B}` is code.\n\n```\n[@{B}]\n```\n"
    [sentence] = _sentences(text)
    assert list(_places(sentence)) == [A]
    assert len(_places(sentence)[A]) == 1


def test_sentences_are_there_while_no_report_is_filed():
    payload = sources.build_sources(drafted_as(f"Twins drift [@{A}].\n"))
    assert payload["provenance_report"] == "missing"
    assert len(payload["sentences"]) == 1


CONSTRUCTED = [
    (
        "wrapped.tex",
        f"First \\citep{{{A}}}. Second \\citep{{{B},\n {A}}}. Third \\citep{{{B}}}.\n",
        [["First."], ["Second.", "Second."], ["Third."]],
    ),
    (
        "one_line.md",
        f"Alpha [@{A}]. Beta [@{B}]. Gamma [@{A}; @{B}].\n",
        [["Alpha."], ["Beta."], ["Gamma.", "Gamma."]],
    ),
    (
        "list.md",
        f"- Alpha [@{A}]. Beta [@{B}] and [@{A}].\n- Gamma [@{A}].\n",
        [["Alpha."], ["Beta and.", "Beta and."], ["Gamma."]],
    ),
    (
        "table.md",
        f"| Name | Claim |\n|---|---|\n| Alpha | Twins [@{A}] |\n| Beta | Twins [@{B}] |\n",
        [["Alpha -- Twins"], ["Beta -- Twins"]],
    ),
]


def _pairing(payload):
    cards = {card["key"]: card for card in payload["cards"]}
    used = []
    for sentence in payload["sentences"]:
        suffix = f":{sentence['span']['from_line']}:{sentence['span']['from_col']}"
        for entry in sentence["citekeys"]:
            card = cards[entry["card"]]
            assert card["citekey"] == entry["citekey"]
            assert entry["card"].endswith(suffix)
            used.append(entry["card"])
    assert sorted(used) == sorted(cards)
    return cards


@pytest.mark.parametrize("path", SAMPLES, ids=lambda path: path.name)
def test_each_entry_is_paired_with_its_own_card_in_the_samples(path):
    _pairing(sources.build_sources(drafted_as(path.read_text(encoding="utf-8"), path.name)))


@pytest.mark.parametrize(("name", "text", "claims"), CONSTRUCTED, ids=lambda each: str(each)[:12])
def test_each_entry_is_paired_with_its_own_card_in_constructed_drafts(name, text, claims):
    payload = sources.build_sources(drafted_as(text, name))
    cards = _pairing(payload)
    named = [[cards[e["card"]]["claim"] for e in each["citekeys"]] for each in payload["sentences"]]
    assert named == claims
