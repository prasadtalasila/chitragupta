import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.citations import CitationNetworkError, build_citations
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.citations_project import SOURCE, ids, plant_network, without_attribute

OVERVIEW = "sample_dt_overview_2024"
MESSAGE = """\
No citation network yet.
This view is optional. It reads papers/citation-network.gexf, and this project
does not have that file. Everything else works without it.

To build it, run this in your project folder:
    chitragupta-importer network --out papers

It needs chitragupta-importer 0.4.0 or later and a free OpenAlex key in
OPENALEX_API_KEY. A first build takes about 25 minutes for 600 papers."""


def test_no_file_stops_before_the_ledger(citations_unsynced, monkeypatch):
    def fail():
        pytest.fail("the ledger was read")

    monkeypatch.setattr(ledger, "read_connection", fail)
    config.CITATION_NETWORK_PATH.unlink()
    payload = build_citations(filters=["nothing"], sort="nothing", paper="nothing")
    assert payload["view"] == "no_network"
    assert payload["path"] == "papers/citation-network.gexf"
    assert payload["build"] == "chitragupta-importer network --out papers"
    assert payload["message"] == MESSAGE


def test_a_directory_with_a_space_is_quoted(citations_unsynced, monkeypatch, tmp_path):
    network = tmp_path / "my papers" / "citation-network.gexf"
    monkeypatch.setattr(config, "CITATION_NETWORK_PATH", network)
    payload = build_citations()
    assert payload["path"] == "my papers/citation-network.gexf"
    assert payload["build"] == "chitragupta-importer network --out 'my papers'"
    assert payload["path"] in payload["message"] and payload["build"] in payload["message"]


def test_a_file_outside_the_project_is_named_in_full(citations_unsynced, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "project")
    outside = tmp_path / "project" / ".." / "refs" / "citation-network.gexf"
    monkeypatch.setattr(config, "CITATION_NETWORK_PATH", outside)
    assert build_citations()["path"] == str(tmp_path / "refs" / "citation-network.gexf")


def test_the_network_carries_its_filters_and_links(citations_corpus):
    payload = build_citations(filters=["kind:corpus"])
    assert payload["verb"] == "corpus citations"
    assert payload["command"] == (
        "python -m chitragupta.corpus citations --filter kind:corpus --json"
    )
    assert payload["view"] == "network"
    assert payload["fields"] == build_citations(fields=True)["fields"]
    assert payload["built"] == "2026-12-22"
    assert payload["build"] == "chitragupta-importer network --out papers"
    assert [(edge["citing"], edge["cited"]) for edge in payload["edges"]] == [
        ("sample_dt_factory_2022", "sample_std_interop_2021"),
        (OVERVIEW, "sample_dt_factory_2022"),
        (OVERVIEW, "sample_dt_sync_2023"),
        (OVERVIEW, "sample_std_interop_2021"),
        ("sample_dt_sync_2023", "sample_std_interop_2021"),
    ]
    whole = build_citations()["edges"]
    assert len(whole) == 25
    assert whole[0] == {"citing": "W1000000004", "cited": "sample_dt_factory_2022"}


def test_missing_preset(citations_corpus):
    payload = build_citations(missing=True)
    assert ids(payload) == [
        "W1000000001",
        "W1000000004",
        "W1000000002",
        "W1000000003",
        "W1000000005",
    ]
    assert payload["filters"] == ["kind:external", "maybe_corpus:unknown"]


def test_influential_preset(citations_corpus):
    payload = build_citations(influential=True)
    assert ids(payload)[0] == "sample_std_interop_2021"
    assert (payload["sort"], payload["desc"]) == ("cited_by_count", True)
    assert len(payload["papers"]) == 5


def test_a_sort_of_ones_own_replaces_the_presets(citations_corpus):
    payload = build_citations(missing=True, sort="year")
    assert (payload["sort"], payload["desc"]) == ("year", False)
    assert ids(payload)[0] == "W1000000001"


def test_presets_are_given_with_the_fields(citations_corpus):
    payload = build_citations(fields=True)
    assert payload["view"] == "fields"
    assert payload["total"] == 11
    assert payload["presets"] == [
        {
            "name": "missing",
            "label": "Missing from my corpus",
            "filters": ["kind:external", "maybe_corpus:unknown"],
            "sort": "corpus_links",
            "desc": True,
        },
        {
            "name": "influential",
            "label": "Influential in my corpus",
            "filters": ["kind:corpus"],
            "sort": "cited_by_count",
            "desc": True,
        },
    ]
    assert build_citations()["presets"] == payload["presets"]


def test_presets_adapt_to_the_file(citations_corpus):
    without_attribute("maybe_corpus")
    payload = build_citations(missing=True)
    assert payload["filters"] == ["kind:external"]
    assert payload["presets"][0]["filters"] == ["kind:external"]
    assert len(payload["papers"]) == 6
    without_attribute("cited_by_count")
    assert [preset["name"] for preset in build_citations()["presets"]] == ["missing"]
    with pytest.raises(UsageRefused, match="cited_by_count"):
        build_citations(influential=True)


def test_a_preset_can_be_narrowed_but_not_contradicted(citations_corpus):
    payload = build_citations(missing=True, filters=["year:2020..", "kind:External"])
    assert ids(payload) == ["W1000000004", "W1000000005"]
    assert payload["filters"] == ["kind:external", "maybe_corpus:unknown", "year:2020.."]
    with pytest.raises(UsageRefused, match="--missing"):
        build_citations(missing=True, filters=["kind:corpus"])


def test_both_presets_are_refused_with_or_without_the_file(citations_corpus):
    with pytest.raises(UsageRefused):
        build_citations(missing=True, influential=True)
    config.CITATION_NETWORK_PATH.unlink()
    with pytest.raises(UsageRefused):
        build_citations(missing=True, influential=True)


def test_stale_when_the_bibliography_changed(citations_corpus):
    assert build_citations()["stale"] is False
    with open(config.BIB_FILE_PATH, "ab") as handle:
        handle.write(b"\n")
    assert build_citations()["stale"] is True


def test_a_bibliography_with_windows_line_ends_is_not_stale(citations_corpus):
    lines = config.BIB_FILE_PATH.read_bytes().splitlines()
    config.BIB_FILE_PATH.write_bytes(b"\r\n".join(lines) + b"\r\n")
    plant_network()
    assert build_citations()["stale"] is False


def test_stale_when_the_bibliography_is_not_utf8(citations_corpus):
    config.BIB_FILE_PATH.write_bytes(b"% H\xf6lm")
    assert build_citations()["stale"] is True


def test_a_link_listed_twice_is_drawn_once(citations_corpus):
    link = '<edge source="W1000000004" target="sample_dt_overview_2024" id="1" />'
    assert link in SOURCE
    before = build_citations()["edges"]
    plant_network(SOURCE.replace(link, link + link.replace('"1"', '"99"')))
    assert build_citations()["edges"] == before


def test_stale_when_the_bibliography_is_gone(citations_corpus):
    config.BIB_FILE_PATH.unlink()
    assert build_citations()["stale"] is True


def test_stale_when_the_file_does_not_say(citations_corpus):
    text = config.CITATION_NETWORK_PATH.read_text(encoding="utf-8")
    plant_network(text.replace("bibliography_sha256=", "bibliography="))
    assert build_citations()["stale"] is True


def test_paper_view_lists_every_neighbour(citations_corpus):
    payload = build_citations(paper=OVERVIEW)
    assert payload["view"] == "paper"
    assert payload["paper"]["id"] == OVERVIEW
    assert [paper["id"] for paper in payload["cites"]] == [
        "W1000000001",
        "W1000000002",
        "W1000000003",
        "sample_std_interop_2021",
        "sample_dt_factory_2022",
        "sample_dt_sync_2023",
    ]
    assert [paper["id"] for paper in payload["cited_by"]] == [
        "W1000000004",
        "W1000000006",
        "W1000000005",
    ]
    assert payload["fields"] == build_citations(fields=True)["fields"]
    assert payload["lock"] == "papers/openalex.lock"
    assert payload["build"] == "chitragupta-importer network --out papers"


def test_unknown_paper_is_not_found(citations_corpus):
    with pytest.raises(NotFound, match="W1999999999") as refused:
        build_citations(paper="W1999999999")
    assert (refused.value.exit_code, refused.value.http_status) == (1, 404)


def test_an_unusable_file_is_refused(citations_corpus):
    plant_network("<gexf/>")
    with pytest.raises(CitationNetworkError):
        build_citations()
