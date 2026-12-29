import pytest

from chitragupta.core import config, overlap
from chitragupta.core.overlap import skipgram
from chitragupta.core.corpus import sync_pool
from chitragupta.core.corpus.enrich import _docling_pool

from tests.substitutes import before_fingerprinting, parse_pool


@pytest.mark.parametrize("parser", ["docling", "pdftotext"])
def test_every_parse_pool_comes_from_the_substitute(monkeypatch, parser):
    monkeypatch.setattr(config, "PARSER", parser)
    parse_pool(monkeypatch, lambda workers: f"{workers} fake workers")
    assert sync_pool._executor_for(3) == "3 fake workers"
    assert _docling_pool._executor_for(3) == "3 fake workers"


@pytest.mark.parametrize("module", [overlap, skipgram])
def test_each_fingerprint_build_reaches_the_hook(isolated_config, tmp_path, monkeypatch, module):
    parsed = tmp_path / "a.txt"
    parsed.write_text("digital twins require continuous validation against measurements")
    built = []
    before_fingerprinting(monkeypatch, lambda citekey, *_: built.append(citekey))
    module.fingerprint_document("a2024", "hash", str(parsed), n=5)
    assert built == ["a2024"]
