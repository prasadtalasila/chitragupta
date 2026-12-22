import importlib.util
import os
import sys
import unicodedata
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.citations import CitationNetworkError, _gexf, read_network
from chitragupta.core.refusals import Refusal

FIXTURE = Path(__file__).parents[2] / "fixtures" / "citations" / "network.gexf"
SOURCE = FIXTURE.read_text(encoding="utf-8")
YEAR = '<attribute id="1" title="year" type="long" />'
KIND = '<attvalue for="0" value="external" />'


def write(tmp_path, text):
    path = tmp_path / "citation-network.gexf"
    path.write_text(text, encoding="utf-8")
    return path


def swapped(old, new):
    def edit(path):
        assert old in SOURCE
        path.write_text(SOURCE.replace(old, new, 1), encoding="utf-8")

    return edit


def truncate(path):
    path.write_text(SOURCE[:-20], encoding="utf-8")


def not_utf8(path):
    path.write_bytes(SOURCE.replace("Holm", "Hölm").encode("latin-1"))


def oversized(path):
    with open(path, "wb") as handle:
        handle.truncate(64 * 1024 * 1024 + 1)


@pytest.fixture(autouse=True)
def empty_cache():
    _gexf._CACHE.clear()
    yield
    _gexf._CACHE.clear()


def test_the_file_sits_beside_the_bibliography():
    assert config.CITATION_NETWORK_PATH == config.BIB_FILE_PATH.parent / "citation-network.gexf"


def test_reads_nodes_edges_and_record():
    net = read_network(FIXTURE)
    assert (len(net.nodes), len(net.edges)) == (11, 25)
    assert net.nodes["W1000000001"]["cited_by_count"] == 1840
    assert net.nodes["W1000000003"]["retracted"] is True
    assert net.nodes["W1000000001"]["retracted"] is False
    assert net.nodes["W1000000001"]["fwci"] == 14.2
    assert "fwci" not in net.nodes["sample_dt_sync_2023"]
    assert net.record["version"] == "1"
    assert net.record["min_links"] == "3"
    assert net.built == "2026-12-22"
    assert list(net.attributes)[0] == "kind" and net.attributes["fwci"] == "double"


def test_links_run_from_the_citing_paper_to_the_cited_one():
    edges = read_network(FIXTURE).edges
    assert ("W1000000004", "sample_dt_overview_2024") in edges
    assert ("sample_dt_overview_2024", "W1000000001") in edges


def test_a_node_without_a_label_is_labelled_by_its_id(tmp_path):
    path = write(tmp_path, SOURCE.replace(' label="Holm 2017"', ""))
    labels = read_network(path).labels
    assert labels["W1000000001"] == "W1000000001"
    assert labels["W1000000002"] == "Iversen 2019"


def test_unprintable_is_the_controls_and_the_bidirectional_ones():
    found = {code for code in range(0x110000) if _gexf.UNPRINTABLE.match(chr(code))}
    controls = {code for code in range(0x110000) if unicodedata.category(chr(code)) == "Cc"}
    marks = {0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A)}
    assert found == controls | marks


def test_a_title_may_hold_a_zero_width_joiner(tmp_path):
    path = write(tmp_path, SOURCE.replace('title="year"', 'title="ye&#x200d;ar"'))
    assert "ye\u200dar" in read_network(path).attributes


def test_no_file_is_none(tmp_path):
    assert read_network(tmp_path / "none.gexf") is None


def test_attributes_resolve_by_title_not_position(tmp_path):
    text = SOURCE
    for number in range(18):
        text = text.replace(f'<attribute id="{number}"', f'<attribute id="a{40 - number}"')
        text = text.replace(f'for="{number}"', f'for="a{40 - number}"')
    assert read_network(write(tmp_path, text)).nodes == read_network(FIXTURE).nodes


@pytest.mark.parametrize(
    "edit, says",
    [
        (truncate, "is not valid XML"),
        (swapped("<gexf", '<!DOCTYPE gexf [<!ENTITY a "b">]><gexf'), "has a DOCTYPE"),
        (swapped("<gexf", "<!-- <gexf --><!DOCTYPE gexf><gexf"), "has a DOCTYPE"),
        (not_utf8, "is not UTF-8"),
        (
            swapped("format=cg-citation-network", "format=other"),
            "was not written by chitragupta-importer",
        ),
        (
            swapped("version=1\n", "version=2\n"),
            "is format version 2; this chitragupta reads version 1",
        ),
        (swapped('value="2017"', 'value="soon"'), "has a bad value for year"),
        (swapped('value="14.2"', 'value="NaN"'), "has a bad value for fwci"),
        (swapped('value="14.2"', 'value="INF"'), "has a bad value for fwci"),
        (swapped('for="5" value="false"', 'for="5" value="no"'), "has a bad value for retracted"),
        (swapped(KIND, ""), "has a paper with no kind"),
        (swapped(KIND, '<attvalue for="0" value="" />'), "has a paper with no kind"),
        (swapped(YEAR, YEAR + YEAR.replace('id="1"', 'id="99"')), "declares year twice"),
        (swapped(YEAR, YEAR + YEAR.replace("year", "month")), "declares attribute ID 1 twice"),
        (swapped(YEAR, YEAR.replace('id="1" ', "")), "declares year with no ID"),
        (swapped(KIND, KIND + KIND), "gives W1000000001 one attribute twice"),
        (swapped(KIND, KIND.replace("external", "preprint")), "has a paper of kind preprint"),
        (swapped('title="year" ', ""), "declares an attribute with no title"),
        *(
            (
                swapped('title="year"', f'title="ye&#x{code:x};ar"'),
                "declares an attribute with an unprintable title",
            )
            for code in (0x0A, 0x9B, 0x061C, 0x200E, 0x200F, 0x202A, 0x202E, 0x2066, 0x2069)
        ),
        (swapped(YEAR, ""), "has a value for an attribute it does not declare"),
        (swapped('<node id="W1000000001"', "<node"), "has a paper with no ID"),
        (swapped('<node id="W1000000002"', '<node id="W1000000001"'), "lists W1000000001 twice"),
        (
            swapped('source="W1000000004"', 'source="W1999999999"'),
            "has a link to a paper it does not list",
        ),
        (
            swapped('target="W1000000001"', 'target="W1999999999"'),
            "has a link to a paper it does not list",
        ),
        (oversized, "is larger than 64 MB"),
    ],
)
def test_unusable_file_is_refused(tmp_path, edit, says):
    path = tmp_path / "citation-network.gexf"
    edit(path)
    with pytest.raises(CitationNetworkError) as refused:
        read_network(path)
    assert str(refused.value).startswith(f"{path} {says}")
    assert isinstance(refused.value, Refusal)


ODD = "&#x9b;2J&#x202e;x&#xa;y"
CLEANED = " 2J x y"
TWO, FOUR = '<node id="W1000000002"', '<node id="W1000000004"'


@pytest.mark.parametrize(
    "edits, says",
    [
        ({TWO: f'<node id="{ODD}"', FOUR: f'<node id="{ODD}"'}, f"lists {CLEANED} twice"),
        ({KIND: KIND.replace("external", f"a{ODD}")}, f"has a paper of kind a{CLEANED}"),
        (
            {YEAR: "".join(YEAR.replace('id="1"', f'id="{ODD}"').replace("year", t) for t in "ab")},
            f"declares attribute ID {CLEANED} twice",
        ),
        (
            {"version=1": "version=&#x9b;2J&#x202e;x"},
            "is format version  2J x; this chitragupta reads version 1",
        ),
    ],
)
def test_a_refusal_carries_no_unprintable_character_from_the_file(tmp_path, edits, says):
    text = SOURCE
    for old, new in edits.items():
        assert old in text
        text = text.replace(old, new, 1)
    path = write(tmp_path, text)
    with pytest.raises(CitationNetworkError) as refused:
        read_network(path)
    assert str(refused.value) == f"{path} {says}"


def test_a_refusal_keeps_the_path_as_it_is(tmp_path):
    folder = tmp_path / "pa\u200epers"
    folder.mkdir()
    path = write(folder, SOURCE[:-20])
    with pytest.raises(CitationNetworkError) as refused:
        read_network(path)
    assert str(refused.value).startswith(f"{path} is not valid XML")


def test_a_file_with_no_description_is_refused(tmp_path):
    start, end = SOURCE.index("<description>"), SOURCE.index("</meta>")
    path = write(tmp_path, SOURCE[:start] + SOURCE[end:])
    with pytest.raises(CitationNetworkError, match="was not written by chitragupta-importer"):
        read_network(path)


def test_an_attribute_nobody_has_heard_of_is_read(tmp_path):
    text = SOURCE.replace(YEAR, YEAR + '<attribute id="77" title="h index" type="integer" />')
    net = read_network(write(tmp_path, text.replace(KIND, KIND + '<attvalue for="77" value="9"/>')))
    assert net.attributes["h index"] == "integer"
    assert net.nodes["W1000000001"]["h index"] == 9


def test_an_unknown_type_is_read_as_text(tmp_path):
    text = SOURCE.replace(YEAR, YEAR.replace("long", "anyURI"))
    assert read_network(write(tmp_path, text)).nodes["W1000000001"]["year"] == "2017"


def test_an_empty_value_is_absent(tmp_path):
    text = SOURCE.replace('value="Petra Holm; Quinn Quist"', 'value=""')
    text = text.replace('value="2017"', 'value=""')
    node = read_network(write(tmp_path, text)).nodes["W1000000001"]
    assert "authors" not in node and "year" not in node


def test_a_declared_default_fills_nodes_without_a_value(tmp_path):
    fwci = '<attribute id="3" title="fwci" type="double"'
    text = SOURCE.replace(f"{fwci} />", f"{fwci}><default> 1.5 </default></attribute>")
    nodes = read_network(write(tmp_path, text)).nodes
    assert nodes["sample_dt_sync_2023"]["fwci"] == 1.5
    assert nodes["W1000000001"]["fwci"] == 14.2


def test_second_read_is_cached_and_a_rewrite_is_not(tmp_path):
    path = write(tmp_path, SOURCE)
    first = read_network(path)
    assert read_network(path) is first
    size_changed = write(tmp_path, SOURCE.replace("Holm 2017", "Holmgren 2017"))
    second = read_network(size_changed)
    assert second.labels["W1000000001"] == "Holmgren 2017"
    os.utime(path, ns=(1, 1))
    assert read_network(path) is not second
    assert len(_gexf._CACHE) == 1


def test_a_deleted_file_is_none_after_a_cached_read(tmp_path):
    path = write(tmp_path, SOURCE)
    assert read_network(path) is not None
    path.unlink()
    assert read_network(path) is None


def test_a_network_cannot_be_changed():
    net = read_network(FIXTURE)
    node = net.nodes["W1000000001"]
    for mapping in (net.attributes, net.labels, net.nodes, node, net.record):
        with pytest.raises(TypeError):
            mapping["added"] = "1"


def test_the_fixture_is_stamped_with_a_fixed_date(monkeypatch):
    for name in ("corpus", "gexf", "matching", "select", "works"):
        monkeypatch.setitem(sys.modules, f"chitragupta_importer.network.{name}", MagicMock())
    for name in ("chitragupta_importer", "chitragupta_importer.network"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    spec = importlib.util.spec_from_file_location("make", FIXTURE.with_name("make_network.py"))
    make = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make)
    assert make.pinned(SOURCE.replace("2026-12-22", "2031-01-01")) == SOURCE


def test_directory_or_unreadable_file_is_refused(tmp_path, monkeypatch):
    with pytest.raises(CitationNetworkError, match="could not be read"):
        read_network(tmp_path)

    def denied(self):
        raise PermissionError(13, "Permission denied")

    path = write(tmp_path, SOURCE)
    monkeypatch.setattr(Path, "read_bytes", denied)
    with pytest.raises(CitationNetworkError, match="could not be read: Permission denied"):
        read_network(path)
