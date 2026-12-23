import pytest

from chitragupta.core.draft.citation_gate import citation_places, is_latex
from tests.conftest import REPO_ROOT

OVERVIEW, SYNC = "sample_dt_overview_2024", "sample_dt_sync_2023"
SAMPLE_DRAFTS = [
    path
    for pattern in ("*.md", "*.tex")
    for path in (REPO_ROOT / "docs/examples/sample-project/content/drafts").rglob(pattern)
]


@pytest.mark.parametrize(
    "text, latex, written",
    [
        (f"A 🙂 [see @{OVERVIEW}, p. 2; -@{SYNC}].", False, [f"@{OVERVIEW}", f"-@{SYNC}"]),
        (f"`code` <!-- c --> As @{OVERVIEW} says.", False, [f"@{OVERVIEW}"]),
        (f"W % c\n\\citep[see][p. 3]{{{OVERVIEW}, {SYNC}}}", True, [OVERVIEW, SYNC]),
        (f"\\cites{{{OVERVIEW}}}{{{SYNC}}}", True, [OVERVIEW, SYNC]),
        (f"\\citep{{{OVERVIEW},, {SYNC},}}", True, [OVERVIEW, SYNC]),
    ],
)
def test_each_place_slices_back_to_the_key_as_written(text, latex, written):
    found = citation_places(text, latex=latex)
    assert [text[each.start : each.end] for each in found] == written


def test_a_wrapped_latex_command_keeps_the_commands_line_and_the_keys_own_offset():
    text = f"One.\n\\citep{{{OVERVIEW},\n  {SYNC}}}"
    first, second = citation_places(text, latex=True)
    assert (first.line, second.line) == (2, 2)
    assert text[second.start : second.end] == SYNC


def test_the_sample_drafts_are_found():
    assert SAMPLE_DRAFTS


@pytest.mark.parametrize("draft", sorted(SAMPLE_DRAFTS), ids=lambda path: path.name)
def test_every_place_in_a_sample_draft_slices_to_its_citekey(draft):
    text, latex = draft.read_text(encoding="utf-8"), is_latex(draft)
    places = citation_places(text, latex=latex)
    written = [text[each.start : each.end].removeprefix("-") for each in places]
    assert written == [each.citekey if latex else f"@{each.citekey}" for each in places]
