import hashlib
from pathlib import Path
from xml.etree import ElementTree

from chitragupta.core import config
from chitragupta.core.corpus import bib_reader, ledger
from chitragupta.core.corpus.citations import build_citations

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "tests/fixtures/citations/network.gexf").read_text(encoding="utf-8")
BIB = (ROOT / "docs/examples/sample-project/papers/bibliography.bib").read_bytes()
SPACE = "{http://www.gexf.net/1.2draft}"


def importer_hash():
    text = config.BIB_FILE_PATH.read_text(encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plant_network(text=SOURCE):
    text = text.replace(
        "9fd980e99523532deed6e0b612f421f186851b69e841cb76b943b30bf43165b5",
        importer_hash(),
    )
    config.CITATION_NETWORK_PATH.write_text(text, encoding="utf-8")


def plant_ledger():
    with ledger.connection() as con:
        for reference in bib_reader.read_library().references:
            ledger.upsert_reference(con, reference)


def with_attribute(name, kind, values, source=SOURCE):
    root = ElementTree.fromstring(source)
    declared = root.find(f"{SPACE}graph/{SPACE}attributes")
    ElementTree.SubElement(
        declared, f"{SPACE}attribute", {"id": "new", "title": name, "type": kind}
    )
    for node in root.iter(f"{SPACE}node"):
        if node.get("id") in values:
            given = {"for": "new", "value": str(values[node.get("id")])}
            ElementTree.SubElement(node.find(f"{SPACE}attvalues"), f"{SPACE}attvalue", given)
    plant_network(ElementTree.tostring(root, encoding="unicode"))


def without_attribute(name):
    root = ElementTree.fromstring(SOURCE)
    declared = root.find(f"{SPACE}graph/{SPACE}attributes")
    gone = next(each for each in declared if each.get("title") == name)
    declared.remove(gone)
    for values in root.iter(f"{SPACE}attvalues"):
        for value in [each for each in values if each.get("for") == gone.get("id")]:
            values.remove(value)
    plant_network(ElementTree.tostring(root, encoding="unicode"))


def ids(payload):
    return [paper["id"] for paper in payload["papers"]]


def paper_of(name):
    return build_citations(paper=name)["paper"]


def fields_by_name():
    return {field["name"]: field for field in build_citations(fields=True)["fields"]}


def with_edges(*edges, source=SOURCE):
    root = ElementTree.fromstring(source)
    holder = root.find(f"{SPACE}graph/{SPACE}edges")
    holder.clear()
    for at, (citing, cited) in enumerate(edges):
        given = {"id": str(at), "source": citing, "target": cited}
        ElementTree.SubElement(holder, f"{SPACE}edge", given)
    plant_network(ElementTree.tostring(root, encoding="unicode"))
