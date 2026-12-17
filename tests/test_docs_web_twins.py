import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"
WEB = DOCS / "web"
INDEX = DOCS / "INDEX.md"
MKDOCS = REPO_ROOT / "mkdocs.yml"
SHORTCUTS = REPO_ROOT / "frontend" / "src" / "keys" / "shortcuts.ts"
CARD_KEYS = REPO_ROOT / "frontend" / "src" / "cards" / "keys.ts"
OVERVIEW = WEB / "README.md"
NO_BACK_LINK = {"QUICKSTART.md"}

TASK_PAGES = sorted(path for path in WEB.glob("*.md") if path != OVERVIEW)

_LINK = re.compile(r"\]\(([^)\s]+)\)")
_SHORTCUT_ROW = re.compile(r'\{[^{}]*?keys: "([^"]+)", description: "([^"]+)"')


def _slug(heading: str) -> str:
    text = heading.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _first_paragraph(lines: list[str]) -> str:
    start = next(i for i, line in enumerate(lines) if line.startswith("#")) + 1
    while start < len(lines) and not lines[start].strip():
        start += 1
    end = start
    while end < len(lines) and lines[end].strip():
        end += 1
    return " ".join(lines[start:end])


def _opening(path: Path, anchor: str) -> str:
    lines = path.read_text(encoding="utf-8").split("\n")
    if anchor:
        found = [
            i
            for i, line in enumerate(lines)
            if line.startswith("#") and _slug(line.lstrip("#")) == anchor
        ]
        assert found, f"{path.relative_to(REPO_ROOT)} has no heading #{anchor}"
        lines = lines[found[0] :]
    return _first_paragraph(lines)


def _resolve(source: Path, target: str) -> tuple[Path, str]:
    file, _, anchor = target.partition("#")
    return (source.parent / file).resolve(), anchor


def _twins(page: Path) -> list[tuple[Path, str]]:
    opening = _opening(page, "")
    assert "Terminal twin" in opening, (
        f"{page.relative_to(REPO_ROOT)} must open, right under its title, "
        "with a line naming its terminal twin"
    )
    return [_resolve(page, target) for target in _LINK.findall(opening)]


def _index_rows() -> list[str]:
    text = INDEX.read_text(encoding="utf-8")
    header = "| Task | Terminal | Webapp |"
    assert header in text, "docs/INDEX.md has lost its Task | Terminal | Webapp table"
    rows = text.split(header, 1)[1].split("\n\n", 1)[0].split("\n")
    return [row for row in rows if row.startswith("| ") and not row.startswith("| ---")]


def _cell_targets(cell: str) -> set[Path]:
    return {_resolve(INDEX, target)[0] for target in _LINK.findall(cell)}


def _nav_section(title: str) -> str:
    text = MKDOCS.read_text(encoding="utf-8")
    match = re.search(rf"^  - {re.escape(title)}:\n((?:    .*\n|\n)*)", text, re.MULTILINE)
    assert match, f"mkdocs.yml has no top-level nav section {title!r}"
    return match.group(1)


def test_there_are_pages_to_check():
    assert len(TASK_PAGES) >= 10


@pytest.mark.parametrize("page", TASK_PAGES, ids=lambda path: path.name)
def test_each_page_names_a_terminal_twin_that_exists(page):
    twins = _twins(page)
    assert twins, f"{page.relative_to(REPO_ROOT)}'s first line links no terminal twin"
    for twin, anchor in twins:
        assert twin.is_file(), f"{page.relative_to(REPO_ROOT)} names {twin}, which does not exist"
        assert WEB not in twin.parents, (
            f"{page.relative_to(REPO_ROOT)} names another webapp page as its twin"
        )
        _opening(twin, anchor)


@pytest.mark.parametrize("page", TASK_PAGES, ids=lambda path: path.name)
def test_each_twin_names_its_webapp_page_back_at_its_top(page):
    for twin, anchor in [] if page.name in NO_BACK_LINK else _twins(page):
        opening = _opening(twin, anchor)
        back = {_resolve(twin, target)[0] for target in _LINK.findall(opening)}
        assert "Webapp twin" in opening and page.resolve() in back, (
            f"{twin.relative_to(REPO_ROOT)}{'#' + anchor if anchor else ''} must open with a "
            f"'Webapp twin' line linking {page.relative_to(REPO_ROOT)}"
        )


@pytest.mark.parametrize("page", TASK_PAGES, ids=lambda path: path.name)
def test_the_index_table_lists_each_page_with_all_its_twins(page):
    rows = [row.split(" | ") for row in _index_rows()]
    matching = [row for row in rows if page.resolve() in _cell_targets(row[-1])]
    assert len(matching) == 1, (
        f"docs/INDEX.md's table lists {page.name} {len(matching)} times, not once"
    )
    terminal = _cell_targets(matching[0][1])
    missing = [twin for twin, _ in _twins(page) if twin not in terminal]
    assert not missing, f"docs/INDEX.md's row for {page.name} leaves out the twins {missing}"


def test_the_index_table_names_no_page_that_is_not_there():
    listed = set().union(*(_cell_targets(row.split(" | ")[-1]) for row in _index_rows()))
    assert listed == {page.resolve() for page in TASK_PAGES}


def test_every_webapp_page_sits_in_the_nav_section():
    section = _nav_section("In the webapp")
    named = set(re.findall(r"docs/web/[A-Z-]+\.md", section))
    expected = {path.relative_to(REPO_ROOT).as_posix() for path in [OVERVIEW, *TASK_PAGES]}
    assert named == expected


def test_the_overview_lists_every_shortcut_the_webapp_matches():
    rows = _SHORTCUT_ROW.findall(SHORTCUTS.read_text(encoding="utf-8"))
    assert len(rows) >= 15
    rows += _SHORTCUT_ROW.findall(CARD_KEYS.read_text(encoding="utf-8"))
    overview = OVERVIEW.read_text(encoding="utf-8")
    table = [line for line in overview.split("\n") if line.startswith("| ")]
    for keys, description in rows:
        assert any(
            description in line and keys.split(",")[0].split(" ")[0] in line for line in table
        ), f"docs/web/README.md's shortcut table has no row for {keys!r}: {description!r}"
