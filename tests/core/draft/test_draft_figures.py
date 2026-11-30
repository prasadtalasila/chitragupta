import ast
import json
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import draft_figures
from chitragupta.core.envelope import version
from chitragupta.core.refusals import NotFound


RECORDS = [
    {
        "page": 7,
        "caption": "Figure 3. Sensor placement",
        "cite": "Figure 3 of [@a2024], p.7",
        "image": "a2024_artifacts/picture_000002.png",
        "bbox": [10.0, 120.0, 130.0, 40.0],
    },
    {
        "page": 9,
        "caption": None,
        "cite": "the figure on p.9 of [@a2024]",
        "image": None,
        "bbox": [5.0, 90.0, 200.0, 10.0],
    },
]


def _write_index(records) -> Path:
    path = config.DOCLING_DIR / "a2024.figures.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return path


class TestFigures:
    def test_returns_the_recorded_figures(self, figured_paper):
        _write_index(RECORDS)
        found, reason = draft_figures.figures("a2024")
        assert reason is None
        assert [f["caption"] for f in found] == ["Figure 3. Sensor placement", None]

    def test_resolves_the_image_to_a_path_a_caller_can_open(self, figured_paper):
        _write_index(RECORDS)
        found, _ = draft_figures.figures("a2024")
        assert found[0]["image_path"] == str(
            config.DOCLING_DIR / "a2024_artifacts" / "picture_000002.png"
        )
        assert found[1]["image_path"] is None

    def test_an_unenriched_citekey_says_so_and_names_the_command(self, figured_paper):
        found, reason = draft_figures.figures("a2024")
        assert found is None
        assert "chitragupta.enrich" in reason

    def test_a_paper_with_no_figures_is_not_an_unenriched_one(self, figured_paper):
        _write_index([])
        found, reason = draft_figures.figures("a2024")
        assert found == []
        assert reason is None

    def test_a_citekey_the_ledger_lacks_is_reported_as_that(self, figured_paper):
        with pytest.raises(KeyError, match="not in the ledger"):
            draft_figures.figures("nosuchkey_2024")

    @pytest.mark.parametrize(
        "name", ["../../outside.png", "a2024_artifacts/../../../outside.png", "/etc/passwd"]
    )
    def test_an_image_name_that_leaves_the_docling_directory_is_refused(self, figured_paper, name):
        _write_index([{**RECORDS[0], "image": name}])
        with pytest.raises(draft_figures.FigureIndexError, match="outside"):
            draft_figures.figures("a2024")

    def test_an_image_name_with_a_nul_byte_is_refused_rather_than_crashing(self, figured_paper):
        _write_index([{**RECORDS[0], "image": "a\u0000b.png"}])
        with pytest.raises(draft_figures.FigureIndexError, match="outside"):
            draft_figures.figures("a2024")

    def test_an_image_name_in_a_symlink_loop_is_refused_rather_than_crashing(self, figured_paper):
        (config.DOCLING_DIR / "loop_a.png").symlink_to(config.DOCLING_DIR / "loop_b.png")
        (config.DOCLING_DIR / "loop_b.png").symlink_to(config.DOCLING_DIR / "loop_a.png")
        _write_index([{**RECORDS[0], "image": "loop_a.png"}])
        with pytest.raises(draft_figures.FigureIndexError, match="outside"):
            draft_figures.figures("a2024")

    def test_a_nested_name_inside_the_directory_is_not_refused(self, figured_paper):
        _write_index(RECORDS)
        found, _ = draft_figures.figures("a2024")
        assert found[0]["image_path"].endswith("picture_000002.png")


class TestLayerBoundary:
    def test_it_imports_nothing_from_the_enrichment_layer(self):
        source = Path(draft_figures.__file__).read_text(encoding="utf-8")
        imported = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
        assert not [name for name in imported if "enrich" in name], imported


class TestBuildFigures:
    def test_the_payload_is_the_citekey_its_records_and_the_reason(self, figured_paper):
        assert draft_figures.build_figures("a2024") == {
            "verb": "draft figures",
            "command": "python -m chitragupta.draft figures a2024 --json",
            "version": version(),
            "citekey": "a2024",
            "figures": None,
            "reason": draft_figures._NOT_ENRICHED.format(citekey="a2024"),
            "notes": [],
        }

    def test_a_citekey_the_ledger_lacks_is_not_found_in_the_keyerrors_words(self, figured_paper):
        with pytest.raises(NotFound, match="^'nosuchkey_2024 is not in the ledger'$"):
            draft_figures.build_figures("nosuchkey_2024")
