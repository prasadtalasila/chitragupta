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
SHORTCUTS_PAGE = WEB / "KEYBOARD-SHORTCUTS.md"
BLOB = "https://github.com/prasadtalasila/chitragupta/blob/main/"

_LINK = re.compile(r"\]\(([^)\s]+)\)")
_SHORTCUT_ROW = re.compile(
    r'\{ group: "([^"]+)",[^{}]*?keys: "([^"]+)", description: "([^"]+)"([^{}]*)\}'
)


def _nav_pages(title: str) -> list[Path]:
    text = MKDOCS.read_text(encoding="utf-8")
    match = re.search(rf"^  - {re.escape(title)}:\n((?:    .*\n|\n)*)", text, re.MULTILINE)
    assert match, f"mkdocs.yml has no top-level nav section {title!r}"
    return [REPO_ROOT / name for name in re.findall(r"[\w./-]+\.md", match.group(1))]


def _linked(page: Path, text: str) -> set[Path]:
    found = set()
    for target in _LINK.findall(text):
        file = target.partition("#")[0]
        if file.startswith(BLOB):
            found.add(REPO_ROOT / file.removeprefix(BLOB))
        elif file and not file.startswith(("http:", "https:", "mailto:")):
            found.add((page.parent / file).resolve())
    return found


CLI_PAGES = _nav_pages("CLI")
WEBAPP_PAGES = _nav_pages("Webapp")


def test_every_webapp_page_sits_in_the_nav_section():
    assert sorted(WEBAPP_PAGES) == sorted(WEB.glob("*.md"))
    assert len(CLI_PAGES) >= 50


@pytest.mark.parametrize(
    ("page", "others"),
    [(page, WEBAPP_PAGES) for page in CLI_PAGES] + [(page, CLI_PAGES) for page in WEBAPP_PAGES],
    ids=lambda value: value.relative_to(REPO_ROOT).as_posix() if isinstance(value, Path) else "",
)
def test_cli_and_webapp_pages_do_not_link_to_each_other(page, others):
    crossed = _linked(page, page.read_text(encoding="utf-8")) & set(others)
    assert not crossed, (
        f"{page.relative_to(REPO_ROOT)} links to {sorted(str(p) for p in crossed)}. A page in the "
        "CLI or the Webapp category stands alone: say what the reader needs here instead."
    )


def test_a_link_is_read_whether_relative_or_on_github():
    page = WEB / "QUERY.md"
    text = f"[a](../CLI.md#x) [b]({BLOB}docs/CLI.md) [c](#here) [d](https://example.org/CLI.md)"
    assert _linked(page, text) == {DOCS / "CLI.md"}


def test_the_index_lists_every_webapp_page():
    listed = _linked(INDEX, INDEX.read_text(encoding="utf-8"))
    missing = set(WEBAPP_PAGES) - listed
    assert not missing, f"docs/INDEX.md leaves out {sorted(str(p) for p in missing)}"


def _shortcut_tables() -> dict[str, list[list[str]]]:
    tables = {}
    for section in SHORTCUTS_PAGE.read_text(encoding="utf-8").split("\n## ")[1:]:
        lines = section.split("\n")
        rows = [line.strip("| ").split(" | ") for line in lines if line.startswith("| ")]
        if rows:
            assert rows[0] == ["Command", "Windows, Linux", "macOS"]
            tables[lines[0].split(" ", 1)[1]] = rows[2:]
    return tables


def _bare(keys: str) -> str:
    return re.sub(r"[`\s]", "", keys)


def test_the_shortcuts_page_holds_the_webapps_own_table():
    rows = _SHORTCUT_ROW.findall(SHORTCUTS.read_text(encoding="utf-8"))
    assert len(rows) >= 20
    rows += _SHORTCUT_ROW.findall(CARD_KEYS.read_text(encoding="utf-8"))
    expected: dict[str, set[tuple[str, str, str]]] = {}
    for group, keys, description, rest in rows:
        mac = keys.replace("Ctrl", "Cmd") if "primary: true" in rest else keys
        expected.setdefault(group, set()).add((description, _bare(keys), _bare(mac)))
    listed = {
        group: {(command, _bare(other), _bare(mac)) for command, other, mac in table}
        for group, table in _shortcut_tables().items()
    }
    assert listed == expected
