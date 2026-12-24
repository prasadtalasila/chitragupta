from _parity_doc import HEADING, render
from _parity_exclusions import JOB_CASES, NO_ROUTE
from test_parity_census import CASES

from chitragupta.core.policy import rows
from tests.conftest import REPO_ROOT

CLI_MD = REPO_ROOT / "docs" / "CLI.md"


def _section(text: str) -> str:
    start = text.index(HEADING + "\n")
    end = text.index("\n## ", start + len(HEADING))
    return text[start:end].rstrip("\n") + "\n"


def _rendered() -> str:
    return render(rows.ROWS, CASES, JOB_CASES, NO_ROUTE)


def test_the_section_in_cli_md_is_the_census_rendered():
    found = _section(CLI_MD.read_text(encoding="utf-8"))
    assert found == _rendered(), f"paste this over the section in docs/CLI.md:\n\n{_rendered()}"


def test_a_changed_cell_is_caught():
    text = _rendered().replace("| nothing |", "| something |", 1)
    assert _section(text + "\n## next\n") != _rendered()


def test_the_section_opens_with_the_pinned_counts():
    assert "144 of the 158 commands and modes have a route in the webapp; 14 do not" in " ".join(
        _rendered().split()
    )


def test_each_kind_of_exclusion_reads_as_its_own_line():
    text = _rendered()
    assert "| `init` | -- | CLI only: it scaffolds a project" in text
    assert (
        "| `draft tokens mark` | authored content, after a confirmation | agent only: a harness"
        in text
    )
    for verb in (
        "actions save",
        "actions delete",
        "preferences accept",
        "preferences decline",
        "preferences remove",
    ):
        assert f"| `draft {verb}` | authored content, at once | `POST /api/" in text
    assert "shown as the confirmation of `draft dossier prune --apply`" in text
    assert "| `draft carry --apply` | authored content, after a confirmation | `POST /api/" in text
