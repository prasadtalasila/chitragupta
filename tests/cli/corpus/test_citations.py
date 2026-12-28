import shlex

import pytest

from chitragupta.cli.corpus import citations
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.citations import _gexf, build_citations
from tests.citations_project import SOURCE, plant_network, with_attribute, without_attribute
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.conftest import run_python

MESSAGE = """\
No citation network yet.
This view is optional. It reads papers/citation-network.gexf, and this project
does not have that file. Everything else works without it.

To build it, run this in your project folder:
    chitragupta-importer network --out papers

It needs chitragupta-importer 0.4.0 or later and a free OpenAlex key in
OPENALEX_API_KEY. A first build takes about 25 minutes for 600 papers.
"""
BUILD = "chitragupta-importer network --out papers"
UNMATCHED = "sample_ml_anomaly_2023"
RETRACTED = '<attvalue for="5" value="true" />'


@pytest.fixture
def no_network(citations_unsynced):
    config.CITATION_NETWORK_PATH.unlink()


def shown(capsys, *argv):
    assert citations.main(list(argv)) == 0
    out, err = capsys.readouterr()
    assert err == ""
    return out


def lines(capsys, *argv):
    return shown(capsys, *argv).splitlines()


def test_missing_file_prints_the_message_and_exits_0(no_network, capsys):
    assert citations.main([]) == 0
    assert capsys.readouterr() == (MESSAGE, "")


@pytest.mark.parametrize("argv", [["--fields"], ["--paper", "W1"], ["--filter", "nothing"]])
def test_missing_file_answers_every_view_the_same(no_network, capsys, argv):
    assert shown(capsys, *argv) == MESSAGE


def test_missing_file_as_json(no_network, capsys):
    document = assert_same_dict("corpus citations", [], capsys)
    assert document["view"] == "no_network"
    assert citations.main(["--json"]) == 0


def test_lists_one_line_per_paper(citations_corpus, capsys):
    assert shown(capsys, "--filter", "year:2023..", "--sort", "cited_by_count", "--desc") == (
        "sample_dt_overview_2024  sample_dt_overview_2024  corpus    3  46\n"
        "sample_dt_sync_2023      sample_dt_sync_2023      corpus    2  28\n"
        "W1000000006              Farah 2023               external  3  15\n"
        "W1000000004              Krogh 2026               external  4  12\n"
        "W1000000005              Lund 2025                external  3  4\n"
        "sample_ml_anomaly_2023   sample_ml_anomaly_2023   corpus    0  -\n"
        "\n"
        "6 of 11 papers.\n"
    )


@pytest.mark.parametrize("name", ["corpus_links", "name", "kind"])
def test_a_column_already_shown_is_not_repeated(citations_corpus, capsys, name):
    (row,) = [line for line in lines(capsys, "--sort", name) if line.startswith("W1000000004")]
    assert row.split() == ["W1000000004", "Krogh", "2026", "external", "4"]


def test_the_sorted_column_can_be_any_attribute_the_file_brings(citations_corpus, capsys):
    with_attribute("peer review", "boolean", {"W1000000004": "true"})
    assert lines(capsys, "--sort", "peer review")[0].endswith("  4  true")
    assert lines(capsys, "--sort", "authors")[0].endswith("  A. Author; B. Builder")


def test_a_line_end_in_a_value_does_not_break_the_line(citations_corpus, capsys):
    plant_network(SOURCE.replace("Krogh 2026", "Krogh&#10;2026"))
    assert "W1000000004  Krogh 2026  external  4" in lines(capsys, "--find", "surveys")


def test_fields_prints_what_can_be_filtered(citations_corpus, capsys):
    found = lines(capsys, "--fields")
    assert found[0] == "corpus_links  range  0..4  (11 of 11 papers)"
    assert "cited_by_count  range  4..1840  (10 of 11 papers)" in found
    assert "work_type  choice  article 8, review 2  (10 of 11 papers)" in found
    assert "retracted  boolean  (10 of 11 papers)" in found
    assert any(line.startswith("title  text  (") for line in found)


def test_fields_lists_an_attribute_no_paper_has(citations_corpus, capsys):
    with_attribute("score", "double", {})
    assert lines(capsys, "--fields")[-1] == "score  range  (0 of 11 papers)"


@pytest.mark.parametrize("extra, tail", [(0, ""), (12, ", and 12 more (--json lists all)")])
def test_fields_names_at_most_the_eight_most_frequent_choices(citations_corpus, extra, tail):
    payload = build_citations(fields=True)
    (field,) = [each for each in payload["fields"] if each["name"] == "work_type"]
    field["choices"] = [{"value": f"t{n}", "count": 30 - n} for n in range(8 + extra)]
    assert (
        "work_type  choice  t0 30, t1 29, t2 28, t3 27, t4 26, t5 25, t6 24, t7 23"
        f"{tail}  (10 of 11 papers)"
    ) in citations.render_text(payload).splitlines()


def test_help_works_without_a_file_or_config(tmp_path):
    result = run_python("-m", "chitragupta.corpus", "citations", "--help", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("$ python -m chitragupta.corpus citations --filter ") == 4
    text = " ".join(result.stdout.split())
    assert "NAME:VALUE" in text
    assert "only examples" in text
    assert "--fields lists" in text


def test_help_names_the_console_script_form(monkeypatch):
    monkeypatch.setattr("sys.argv", ["chitragupta"])
    assert citations.build_parser().prog == "chitragupta corpus citations"


def test_says_what_was_hidden(citations_corpus, capsys):
    found = lines(capsys, "--filter", "cited_by_count:10..")
    assert found[-1] == "9 of 11 papers. 1 hidden: cited_by_count unknown."


def test_counts_each_unknown_when_there_are_several(citations_corpus, capsys):
    argv = ["--filter", "cited_by_count:10..", "--filter", "fwci:0.."]
    assert lines(capsys, *argv)[-1] == (
        "8 of 11 papers. 2 hidden: cited_by_count unknown (1), fwci unknown (2)."
    )


def test_retracted_is_marked(citations_corpus, capsys):
    marked = [line for line in lines(capsys) if line.endswith("  retracted")]
    assert [line.split()[0] for line in marked] == ["W1000000003"]


def test_nothing_is_marked_when_the_file_does_not_say(citations_corpus, capsys):
    without_attribute("retracted")
    assert "retracted" not in shown(capsys)


def forget(citekey):
    with ledger.connection() as con:
        con.execute("DELETE FROM items WHERE citekey = ?", (citekey,))
        con.commit()


def test_a_corpus_paper_the_ledger_lacks_is_marked_in_every_list(citations_corpus, capsys):
    assert "not in ledger" not in shown(capsys)
    forget("sample_dt_sync_2023")
    marked = [line for line in lines(capsys) if line.endswith("  2  not in ledger")]
    assert [line.split()[0] for line in marked] == ["sample_dt_sync_2023"]
    cites = shown(capsys, "--paper", "W1000000004").partition("\n\nCited by ")[0]
    assert cites.endswith("  sample_dt_sync_2023      corpus  2  not in ledger")
    cited_by = shown(capsys, "--paper", "sample_std_interop_2021").partition("\n\nCited by ")[2]
    assert "  sample_dt_sync_2023      corpus    2  not in ledger\n" in cited_by


def test_without_a_ledger_every_corpus_paper_is_marked(citations_unsynced, capsys):
    plant_network(SOURCE.replace('<attvalue for="5" value="false" />', RETRACTED))
    rows = lines(capsys)[:-2]
    assert {line.split()[0] for line in rows if line.endswith("not in ledger")} == {
        line.split()[0] for line in rows if " corpus " in line
    }
    assert any(line.endswith("  retracted, not in ledger") for line in rows)


def test_stale_note_goes_first(citations_corpus, capsys):
    config.BIB_FILE_PATH.write_text("changed", encoding="utf-8")
    assert lines(capsys)[:2] == [
        "Built 2026-12-22 from an older bibliography. Papers added since are not here. "
        f"To rebuild: {BUILD}",
        "",
    ]


def test_stale_note_without_a_date(citations_corpus, capsys):
    plant_network(SOURCE.replace(' lastmodifieddate="2026-12-22"', ""))
    config.BIB_FILE_PATH.write_text("changed", encoding="utf-8")
    assert lines(capsys)[0].startswith("Built from an older bibliography. ")


def test_paper_text_says_an_outside_paper_cannot_be_cited(citations_corpus, capsys):
    text = shown(capsys, "--paper", "W1000000004")
    assert text.startswith(
        "Krogh 2026\n"
        "A Survey of Twin Maintenance (made-up paper)\n"
        "Ulla Krogh; Vera Vang; Willy Winther\n"
        "Made-up Surveys\n"
        "\n"
        "Corpus links: 4\n"
    )
    assert "\nYear: 2026\n" in text
    assert "\nRetracted: false\n" in text
    assert (
        "\n\nCites 4 (4 in corpus):\n"
        "  sample_dt_overview_2024  sample_dt_overview_2024  corpus  3\n"
    ) in text
    assert text.endswith(
        "\n\nCited by 0 (0 in corpus)\n"
        "\n"
        "Not in your corpus, so a draft cannot cite it. To use it, add it to your "
        "reference manager, import, then sync.\n"
    )


def test_paper_text_shows_an_attribute_the_file_brings(citations_corpus, capsys):
    with_attribute("peer review", "string", {"W1000000004": "open; signed"})
    assert "\nPeer review: open; signed\n" in shown(capsys, "--paper", "W1000000004")


def test_paper_text_counts_the_corpus_papers_among_its_links(citations_corpus, capsys):
    text = shown(capsys, "--paper", "sample_dt_overview_2024")
    assert "\nCites 6 (3 in corpus):\n" in text
    assert "\nCited by 3 (0 in corpus):\n" in text
    assert "Not in your corpus" not in text
    assert "To fix it" not in text
    assert "ledger" not in text


def test_unmatched_paper_text_gives_the_fix(citations_corpus, capsys):
    assert shown(capsys, "--paper", UNMATCHED).endswith(
        "\n\nCited by 0 (0 in corpus)\n"
        "\n"
        "Not matched to an OpenAlex paper. Reason: no-match. Missing fields: doi. "
        "To fix it, add the DOI in your reference manager and import again, or pin its "
        f"OpenAlex ID in papers/openalex.lock. Then rebuild the network: {BUILD}\n"
    )


def test_paper_text_gives_each_piece_of_advice_its_own_paragraph(citations_unsynced, capsys):
    *_, unmatched, ledger = shown(capsys, "--paper", UNMATCHED).split("\n\n")
    assert unmatched.startswith("Not matched to an OpenAlex paper. ")
    assert ledger.startswith("Not in the ledger. ")


HOSTILE = "a&#x9b;31m&#x85;b&#x202e;c&#x2066;d&#x200f;e&#x61c;f"


def test_control_characters_never_reach_the_terminal(citations_corpus, capsys):
    text = SOURCE.replace("Krogh 2026", HOSTILE).replace("Made-up Surveys", HOSTILE)
    text = text.replace('value="review"', f'value="{HOSTILE}"')
    text = text.replace('value="sample_ml_anomaly_2023"', f'value="{HOSTILE}"')
    text = text.replace('lastmodifieddate="2026-12-22"', f'lastmodifieddate="{HOSTILE}"')
    plant_network(text)
    config.BIB_FILE_PATH.write_text("changed", encoding="utf-8")
    clean = "a 31m b c d e f"
    network = shown(capsys, "--sort", "venue")
    fields = shown(capsys, "--fields")
    paper = shown(capsys, "--paper", "W1000000004") + shown(capsys, "--paper", "W1000000006")
    assert not _gexf.UNPRINTABLE.search("".join([network, fields, paper]).replace("\n", ""))
    assert network.startswith(f"Built {clean} from an older bibliography.")
    assert f"W1000000004              {clean} " in network
    assert f"work_type  choice  article 8, {clean} 2" in fields
    assert f"\nVenue: {clean}\n" in paper
    assert f"This may be your own {clean}, which" in paper


def test_a_zero_width_joiner_is_kept(citations_corpus, capsys):
    plant_network(SOURCE.replace("Krogh 2026", "Kro&#x200d;gh 2026"))
    assert shown(capsys, "--paper", "W1000000004").startswith("Kro\u200dgh 2026\n")


@pytest.mark.parametrize("flags", [[], ["--fields"], ["--paper", "W1000000004"]])
def test_bad_file_exits_1(citations_corpus, capsys, flags):
    config.CITATION_NETWORK_PATH.write_text(SOURCE[:900], encoding="utf-8")
    assert citations.main(flags) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith(f"{config.CITATION_NETWORK_PATH} is not valid XML: ")
    assert err.count("\n") == 1


@pytest.mark.parametrize(
    "argv, said",
    [
        (["--filter", "colour:red"], "The network has no attribute colour. It has: "),
        (["--filter", "year"], "The filter 'year' is not NAME:VALUE."),
        (["--sort", "colour"], "The network has no attribute colour. It has: name, "),
        (["--missing", "--influential"], "Give --missing or --influential, not both."),
    ],
)
def test_bad_option_exits_2(citations_corpus, capsys, argv, said):
    assert citations.main(argv) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith(said)


def test_an_unknown_paper_exits_1(citations_corpus, capsys):
    assert citations.main(["--paper", "W1999999999", "--json"]) == 1
    out, err = capsys.readouterr()
    refusal_in(out, "corpus citations", "not_found", 1)
    assert err == "W1999999999 is not in the citation network.\n"


def test_no_match_says_so(citations_corpus, capsys):
    assert shown(capsys, "--find", "nothing like this") == (
        "No paper matches these filters.\n\n0 of 11 papers.\n"
    )


def test_an_empty_network_blames_no_filter(citations_corpus, capsys):
    head = SOURCE.partition("<nodes>")[0]
    plant_network(f"{head}<nodes></nodes></graph></gexf>")
    assert shown(capsys) == "0 of 0 papers.\n"


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--missing"],
        ["--influential", "--find", "twin"],
        ["--filter", "kind:external", "--filter", "year:2020..", "--sort", "year", "--desc"],
        ["--fields"],
        ["--paper", UNMATCHED],
    ],
)
def test_each_view_prints_the_document_its_text_renders_from(citations_corpus, capsys, argv):
    document = assert_same_dict("corpus citations", argv, capsys)
    assert document["command"] == shlex.join(
        ["python", "-m", "chitragupta.corpus", "citations", *order(argv), "--json"]
    )


def order(argv):
    return ["--find", "twin", "--influential"] if "--influential" in argv else argv


@pytest.mark.parametrize("asked", [{}, {"fields": True}, {"paper": UNMATCHED}])
def test_each_view_renders_from_its_payload_alone(citations_corpus, tmp_path, monkeypatch, asked):
    payload = build_citations(**asked)
    assert_renders_from_its_payload(citations.render_text, payload, tmp_path, monkeypatch)


def test_around_ends_with_how_many_and_around_what(citations_corpus, capsys):
    said = lines(capsys, "--around", UNMATCHED, "--around", "sample_dt_sync_2023", "--limit", "3")
    assert said[-1] == f"3 of 9 papers around {UNMATCHED}; sample_dt_sync_2023."
    assert [line.split()[0] for line in said[:2]] == [UNMATCHED, "sample_dt_sync_2023"]


def test_around_names_what_the_network_lacks(citations_corpus, capsys):
    said = lines(capsys, "--around", UNMATCHED, "--around", "nothing")
    assert said[-2:] == [f"1 of 1 papers around {UNMATCHED}.", "Not in the network: nothing."]


def test_around_nothing_the_network_has(citations_corpus, capsys):
    assert lines(capsys, "--around", "nothing") == ["Not in the network: nothing."]


def test_around_json_carries_its_command(citations_corpus, capsys):
    argv = ["--around", UNMATCHED, "--direction", "cites", "--min-cites", "2", "--limit", "5"]
    document = assert_same_dict("corpus citations", argv, capsys)
    assert document["command"].endswith(" ".join([*argv, "--json"]))
