import hashlib
import json
import re

from chitragupta.cli.draft import paper
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_item, plant_sidecar
from tests.document_schemas import mismatch

OVERVIEW = "sample_dt_overview_2024"
FACTORY = "sample_dt_factory_2022"
RECORDS = [
    {"text": "Digital twins mirror a physical asset.", "label": "section_header", "page": 1},
    {"text": "A twin keeps its state in step with the asset.", "label": "text", "page": 2},
]


def _papered():
    add_item(OVERVIEW, parsed_text="page one\fpage two")
    plant_sidecar(OVERVIEW, RECORDS, docling=True)


def test_the_digest_is_the_sha256_of_the_text():
    assert passage_digest("abc") == hashlib.sha256(b"abc").hexdigest()


def test_json_is_the_passages_with_the_envelope(isolated_config, capsys):
    _papered()
    assert paper.main([OVERVIEW, "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["verb"] == "draft paper"
    assert document["command"].endswith(f"draft paper {OVERVIEW} --json")
    assert document["passages"] == paper_passages(OVERVIEW)["passages"]
    assert mismatch(document, "draft paper") is None


def test_each_line_names_the_index_page_and_the_digest_a_pick_needs(isolated_config, capsys):
    _papered()
    assert paper.main([OVERVIEW]) == 0
    lines = capsys.readouterr().out.splitlines()
    second = next(line for line in lines if line.startswith("[1]"))
    assert re.match(r"^\[1\]\s+p\.2\s", second)
    assert passage_digest(RECORDS[1]["text"])[:8] in second
    assert "A twin keeps its state" in second


def test_a_whole_page_says_it_is_not_quotable_and_has_no_digest(isolated_config, capsys):
    add_item(FACTORY, parsed_text="first page\n\fsecond page\n")
    assert paper.main([FACTORY]) == 0
    out = capsys.readouterr().out
    first = next(line for line in out.splitlines() if line.startswith("[0]"))
    assert "not quotable" in first
    assert passage_digest("first page")[:8] not in first


def test_the_text_is_rendered_from_the_printed_document(isolated_config, capsys):
    _papered()
    document = assert_same_dict("draft paper", [OVERVIEW], capsys)
    assert len(document["passages"]) == 2


def test_an_unknown_citekey_is_refused_with_nothing_printed(isolated_config, capsys):
    _papered()
    assert paper.main([FACTORY]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"{FACTORY} is not in the corpus" in captured.err


def test_an_unknown_citekey_under_json_is_a_refusal_document(isolated_config, capsys):
    _papered()
    assert paper.main([FACTORY, "--json"]) == 1
    refusal_in(capsys.readouterr().out, "draft paper", "not_found", 1)


def test_an_unsafe_citekey_is_a_usage_refusal(isolated_config, capsys):
    _papered()
    assert paper.main(["../config"]) == 2
    assert "not a usable citekey" in capsys.readouterr().err


def test_a_paper_with_no_passages_prints_the_reason(isolated_config, capsys):
    add_item(OVERVIEW, parsed_text="page one\fpage two")
    con = ledger.connect()
    try:
        ledger.mark_parse_failed(con, OVERVIEW, "boom")
    finally:
        con.close()
    assert paper.main([OVERVIEW]) == 0
    assert "no current parsed text" in capsys.readouterr().out


FIVE = [{"text": f"Passage number {n}.", "page": n + 1, "label": "text"} for n in range(5)]


def _five():
    add_item(OVERVIEW)
    plant_sidecar(OVERVIEW, FIVE, docling=True)


def test_a_passage_prints_with_its_neighbours_and_their_full_indexes(isolated_config, capsys):
    _five()
    digest = passage_digest(FIVE[2]["text"])
    assert paper.main([OVERVIEW, "--passage", digest[:8], "--context", "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line[:4] for line in lines[1:]] == ["[1] ", "[2]*", "[3] "]
    assert lines[2].endswith("Passage number 2.")


def test_a_passage_under_json_carries_its_focus(isolated_config, capsys):
    _five()
    digest = passage_digest(FIVE[4]["text"])
    assert paper.main([OVERVIEW, "--passage", digest, "--context", "2", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert (document["focus"], document["first"], len(document["passages"])) == (4, 2, 3)
    assert document["command"].endswith(f"--passage {digest} --context 2 --json")
    assert mismatch(document, "draft paper") is None


def test_a_passage_no_longer_in_the_paper_exits_2(isolated_config, capsys):
    _five()
    assert paper.main([OVERVIEW, "--passage", "0" * 64]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "this passage is no longer in the paper" in captured.err.lower()


def test_a_page_prints_its_passages_in_full_with_their_full_indexes(isolated_config, capsys):
    long = "A long passage on page two. " * 6
    records = [{"text": "One.", "page": 1}, {"text": long.strip(), "page": 2}]
    add_item(OVERVIEW)
    plant_sidecar(OVERVIEW, records, docling=True)
    assert paper.main([OVERVIEW, "--page", "2"]) == 0
    [line] = capsys.readouterr().out.splitlines()[1:]
    assert line.startswith("[1] ")
    assert line.endswith(long.strip())


def test_a_page_under_json_carries_its_first_index(isolated_config, capsys):
    _five()
    assert paper.main([OVERVIEW, "--page", "3", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert (document["first"], len(document["passages"])) == (2, 1)
    assert document["command"].endswith("--page 3 --json")
    assert mismatch(document, "draft paper") is None


def test_a_page_the_paper_does_not_have_exits_2(isolated_config, capsys):
    _five()
    assert paper.main([OVERVIEW, "--page", "9"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "This paper has no passage on page 9." in captured.err


def test_a_page_and_a_passage_together_exit_2(isolated_config, capsys):
    _five()
    assert paper.main([OVERVIEW, "--page", "2", "--passage", "0" * 64]) == 2
    assert "Give --page or --passage, not both." in capsys.readouterr().err


def test_a_place_prints_the_passage_there(isolated_config, capsys):
    add_item(OVERVIEW)
    plant_sidecar(OVERVIEW, [{"text": "Boxed.", "page": 1, "bbox": [50, 700, 300, 600]}])
    argv = [OVERVIEW, "--page", "1", "--at", "60,650", "--words", "Boxed"]
    document = assert_same_dict("draft paper", argv, capsys)
    assert (document["selection"], document["focus"]) == ("one", 0)


def test_a_place_with_no_single_passage_says_so(isolated_config, capsys):
    add_item(OVERVIEW)
    boxes = [[50, 700, 300, 600], [50, 580, 300, 500]]
    plant_sidecar(OVERVIEW, [{"text": f"No. {b}", "page": 1, "bbox": b} for b in boxes])
    assert paper.main([OVERVIEW, "--page", "1", "--at", "400,20"]) == 0
    assert capsys.readouterr().out.endswith("\nNo passage holds that place.\n")
    assert paper.main([OVERVIEW, "--page", "1", "--at", "60,650", "--at", "60,550"]) == 0
    assert capsys.readouterr().out.endswith("\nThe selection covers several passages.\n")
