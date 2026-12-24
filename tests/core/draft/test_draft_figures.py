import ast
import json
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import draft_figures
from chitragupta.core.envelope import version
from chitragupta.core.refusals import NotFound
from tests._ledger_items import plant_sidecar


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

    @pytest.mark.parametrize(
        "text",
        [
            '[{"page": 7, "cap',
            '{"page": 7}',
            "[1, 2]",
            '[{"page": 7, "caption": null, "image": null}]',
            '[{"page": "7", "caption": null, "cite": "c", "image": null}]',
            '[{"page": 7, "caption": 3, "cite": "c", "image": null}]',
            '[{"page": 7, "caption": null, "cite": "c", "image": 5}]',
            '[{"page": true, "caption": null, "cite": "c", "image": null}]',
        ],
    )
    def test_a_damaged_index_is_refused_naming_the_file_and_the_stage(self, figured_paper, text):
        (config.DOCLING_DIR / "a2024.figures.json").write_text(text, encoding="utf-8")
        with pytest.raises(draft_figures.FigureIndexError) as raised:
            draft_figures.figures("a2024")
        assert "a2024.figures.json" in str(raised.value)
        assert "--stages docling" in str(raised.value)

    def test_an_index_that_is_not_utf8_is_refused(self, figured_paper):
        (config.DOCLING_DIR / "a2024.figures.json").write_bytes(b'[{"cite": "\xff"}]')
        with pytest.raises(draft_figures.FigureIndexError, match="a2024.figures.json"):
            draft_figures.figures("a2024")

    def test_a_record_without_the_optional_keys_is_accepted(self, figured_paper):
        _write_index([{"cite": "the figure on p.9 of [@a2024]"}])
        found, _ = draft_figures.figures("a2024")
        assert found[0]["image_path"] is None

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
            "draft": None,
            "section": None,
            "unmatched": [],
            "notes": [],
        }

    def test_a_citekey_the_ledger_lacks_is_not_found_in_the_keyerrors_words(self, figured_paper):
        with pytest.raises(NotFound, match="^'nosuchkey_2024 is not in the ledger'$"):
            draft_figures.build_figures("nosuchkey_2024")

    def test_each_figure_says_which_passage_it_comes_before(self, figured_paper):
        figured_paper.execute("UPDATE items SET status = 'parsed'")
        figured_paper.commit()
        _write_index(RECORDS)
        plant_sidecar(
            "a2024",
            [
                {"text": "Before it", "label": "text", "page": 7},
                {"text": "After it", "label": "text", "page": 7},
                {"text": "The end", "label": "text", "page": 9},
            ],
        )
        (config.DOCLING_DIR / "a2024.md").write_text(
            f"Before it\n\n![Image]({RECORDS[0]['image']})\n\nAfter it\n", encoding="utf-8"
        )
        found = draft_figures.build_figures("a2024")["figures"]
        assert [figure["before"] for figure in found] == [1, 3]

    def test_a_missing_markdown_leaves_figures_at_the_end_of_their_page(self, figured_paper):
        figured_paper.execute("UPDATE items SET status = 'parsed'")
        figured_paper.commit()
        _write_index(RECORDS)
        plant_sidecar("a2024", [{"text": "Before it", "label": "text", "page": 7}])
        found = draft_figures.build_figures("a2024")["figures"]
        assert [figure["before"] for figure in found] == [1, 1]

    def test_a_paper_with_no_passages_places_no_figure(self, figured_paper):
        _write_index(RECORDS)
        found = draft_figures.build_figures("a2024")["figures"]
        assert [figure["before"] for figure in found] == [None, None]


@pytest.fixture
def evidenced_draft(figured_paper, drafts_survey):
    from chitragupta.core.draft import dossier

    target = dossier.dossier_dir(drafts_survey)
    target.mkdir(parents=True, exist_ok=True)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n## a2024\n\n- claim: c\n"
        "- figures (2. Layers): Figure 3 of [@a2024], p.7; Figure 8 of [@a2024], p.9\n"
        "- figures (3.  Loop): the figure on p.9 of [@a2024]\n",
        encoding="utf-8",
    )
    _write_index(RECORDS)
    return drafts_survey


class TestSectionFigures:
    def test_only_the_asked_sections_figures(self, evidenced_draft):
        payload = draft_figures.build_figures(draft=str(evidenced_draft), section="2. Layers")
        assert [(f["citekey"], f["cite"]) for f in payload["figures"]] == [
            ("a2024", "Figure 3 of [@a2024], p.7")
        ]
        assert "before" not in payload["figures"][0]
        assert payload["unmatched"] == ["Figure 8 of [@a2024], p.9"]
        assert (payload["citekey"], payload["section"]) == (None, "2. Layers")

    def test_a_section_matches_with_whitespace_collapsed(self, evidenced_draft):
        payload = draft_figures.build_figures(draft=str(evidenced_draft), section="3. Loop")
        assert [f["cite"] for f in payload["figures"]] == ["the figure on p.9 of [@a2024]"]

    def test_an_unknown_section_is_an_empty_answer(self, evidenced_draft):
        payload = draft_figures.build_figures(draft=str(evidenced_draft), section="9. None")
        assert (payload["figures"], payload["unmatched"]) == ([], [])

    def test_a_citekey_without_an_index_leaves_its_cites_unmatched(self, evidenced_draft):
        (config.DOCLING_DIR / "a2024.figures.json").unlink()
        payload = draft_figures.build_figures(draft=str(evidenced_draft), section="2. Layers")
        assert payload["figures"] == []
        assert len(payload["unmatched"]) == 2

    def test_a_citekey_the_ledger_lacks_leaves_its_cites_unmatched(self, evidenced_draft):
        from chitragupta.core.draft import dossier

        evidence = dossier.dossier_dir(evidenced_draft) / "evidence.md"
        evidence.write_text(
            "## gone2024\n\n- figures (2. Layers): Figure 1 of [@gone2024], p.1\n",
            encoding="utf-8",
        )
        payload = draft_figures.build_figures(draft=str(evidenced_draft), section="2. Layers")
        assert payload["unmatched"] == ["Figure 1 of [@gone2024], p.1"]

    def test_no_evidence_file_is_an_empty_answer(self, figured_paper, drafts_survey):
        payload = draft_figures.build_figures(draft=str(drafts_survey), section="2. Layers")
        assert payload["figures"] == []

    @pytest.mark.parametrize(
        "arguments",
        [
            {},
            {"citekey": "a2024", "draft": "x.md", "section": "s"},
            {"draft": "x.md"},
            {"section": "s"},
        ],
    )
    def test_exactly_one_mode_is_a_usage_refusal(self, figured_paper, arguments):
        from chitragupta.core.refusals import UsageRefused

        with pytest.raises(UsageRefused):
            draft_figures.build_figures(**arguments)

    def test_the_citekey_mode_is_unchanged(self, figured_paper):
        _write_index(RECORDS)
        payload = draft_figures.build_figures("a2024")
        assert (payload["draft"], payload["section"], payload["unmatched"]) == (None, None, [])
        assert len(payload["figures"]) == 2
