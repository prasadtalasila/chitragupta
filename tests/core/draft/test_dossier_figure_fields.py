from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _evidence_check, _renames
from tests.kits.draft import seed_renames

BLOCK = """## a2024

- relevance: the layered view
- claim: the architecture has four layers, and the edge
  layer holds the communication plane
- figures (Mobility: a cloud-edge twin): Figure 2 of [@a2024], p.7; Figure 1 of [@a2024], p.4
- quote: the architecture can be divided into four layers
- figures (Aggregation as a topology): Figure 5 of [@a2024], p.4
"""


def test_a_figures_line_ends_a_multiline_claim():
    assert _evidence_check.fields(BLOCK)["claim"] == (
        "the architecture has four layers, and the edge\n  layer holds the communication plane"
    )


def test_figure_fields_in_file_order_per_cite():
    assert _evidence_check.figure_fields(BLOCK) == [
        ("Mobility: a cloud-edge twin", "Figure 2 of [@a2024], p.7"),
        ("Mobility: a cloud-edge twin", "Figure 1 of [@a2024], p.4"),
        ("Aggregation as a topology", "Figure 5 of [@a2024], p.4"),
    ]


def test_a_heading_with_parentheses_and_a_colon_is_kept_whole():
    block = "- figures (Federation (DTF): scope): Figure 1 of [@a2024], p.7\n"
    assert _evidence_check.figure_fields(block) == [
        ("Federation (DTF): scope", "Figure 1 of [@a2024], p.7")
    ]


def test_a_crlf_block_reads_the_same():
    assert _evidence_check.figure_fields(BLOCK.replace("\n", "\r\n")) == (
        _evidence_check.figure_fields(BLOCK)
    )


def test_a_figures_line_with_no_cite_is_ignored():
    assert _evidence_check.figure_fields("- figures (Intro): none referenced\n") == []


def test_figures_lines_are_not_repeated_fields():
    assert _evidence_check.repeated_fields(BLOCK) == {}


def test_a_rename_rewrites_the_cite_in_a_figures_field(renames_draft):
    evidence = dossier.dossier_dir(renames_draft) / "evidence.md"
    evidence.write_text(
        "# Kept evidence\n\n## old_2023\n\n- claim: c\n"
        "- figures (1. First): Figure 3 of [@old_2023], p.7\n",
        encoding="utf-8",
    )
    seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
    _renames.apply_renames(renames_draft)
    assert "- figures (1. First): Figure 3 of [@new_2023], p.7" in evidence.read_text()


def test_a_copied_next_paragraph_mark_is_dropped():
    block = (
        "- figures (Intro): Figure 3 of [@a2024], p.7 (next paragraph); Figure 1 of [@a2024], p.4\n"
    )
    assert _evidence_check.figure_fields(block) == [
        ("Intro", "Figure 3 of [@a2024], p.7"),
        ("Intro", "Figure 1 of [@a2024], p.4"),
    ]
