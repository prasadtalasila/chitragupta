import re

import pytest

from chitragupta.core import install
from tests.cli._census import leaves
from tests.conftest import REPO_ROOT, run_python

PACKAGING = (REPO_ROOT / "docs" / "PACKAGING.md").read_text(encoding="utf-8")
CHOICES_RE = re.compile(r"\(one of: ([a-z0-9, _-]+)\)")
SECTIONED = ("corpus", "draft", "review")


def _tree():
    tree = {}
    for leaf in leaves():
        *group, verb = leaf.split()
        for depth in range(len(group)):
            tree.setdefault(" ".join(group[:depth]), set()).add(group[depth])
        tree.setdefault(" ".join(group), set()).add(verb)
    return tree


TREE = _tree()
GROUPS = sorted(set(TREE) - set(leaves()))


def _documented(leaf, text=PACKAGING):
    layer, *rest = leaf.split()
    if layer not in SECTIONED:
        return f"`chitragupta {leaf}" in text
    start = text.index(f"`{layer}` -- ")
    place = text[start : text.index("\n##", start)]
    if len(rest) > 1:
        row = re.search(rf"(?m)^\| [^|]*`{rest[0]}`[^|]*\| (.*)", place)
        place = row[1] if row else place
    return f"`{rest[-1]}`" in place


def _help(*module_args) -> str:
    result = run_python("-m", "chitragupta", *module_args, "--help", check=False)
    assert result.returncode == 0, result.stderr
    return result.stdout


def _choices(help_text: str) -> set:
    _, found, rest = help_text.partition("\nCommands:\n")
    if found:
        rows = rest.split("\n\n", 1)[0].splitlines()
        return {row.split()[0] for row in rows if row[2] != " "}
    match = CHOICES_RE.search(" ".join(help_text.split()))
    return set(match.group(1).split(", ")) if match else set()


@pytest.mark.parametrize("group", GROUPS)
def test_the_leaves_are_what_the_commands_own_help_offers(group):
    assert _choices(_help(*group.split())) == TREE[group]


def test_packaging_names_every_command_and_mode():
    assert [leaf for leaf in leaves() if not _documented(leaf)] == []


def test_a_command_packaging_does_not_name_is_seen():
    assert _documented("draft tldr show") and _documented("config set")
    assert not _documented("draft tldr show", PACKAGING.replace("`write`, `show`", "`write`"))
    assert not _documented("config set", PACKAGING.replace("chitragupta config set", ""))
    assert not _documented("corpus no-such") and not _documented("no-such")


def test_the_working_install_stages_are_documented():
    assert all(name in PACKAGING for name in ("os-deps", "enrich", "images"))


def test_the_refused_install_stages_are_real_choices():
    assert _choices(_help("install")) == {"os-deps", "enrich", "images", *install.REFUSED}
