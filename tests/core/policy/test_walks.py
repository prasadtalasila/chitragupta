import glob
import os
import random
import stat
import sys
import time
from pathlib import Path

import pytest

from chitragupta.core.policy import private, reach, walks
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.scope import READ
from chitragupta.core.policy.several import decide_all

posix = pytest.mark.skipif(sys.platform == "win32", reason="POSIX links")
windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows directory junctions")


def _glob_private(path, hidden, secret):
    folded = Path(str(path).casefold())
    if ".codex" in folded.parts or (secret and private.secret_part(folded)):
        return True
    return any(folded.is_relative_to(Path(str(d.resolve()).casefold())) for d in hidden)


def glob_reaches(start, hidden, secret):
    matches = glob.iglob(
        os.path.join(glob.escape(str(start)), "**"), recursive=True, include_hidden=True
    )
    for count, match in enumerate(matches, start=1):
        if count > walks.LIMIT or _glob_private(Path(match).resolve(), hidden, secret):
            return True
    return False


def glob_stays(start, layout):
    root = layout.root.resolve()
    tree = os.path.join(glob.escape(str(start)), "**")
    for count, match in enumerate(glob.iglob(tree, recursive=True, include_hidden=True), 1):
        found = Path(match).resolve()
        if count > walks.LIMIT or not found.is_relative_to(root):
            return False
        if reach.secret_file(found, layout) or reach.private_path(found, layout):
            return False
    return True


def new_reaches(start, layout, secret):
    return walks.reaches(start, private.owned(layout), secret)


def new_stays(start, layout):
    return reach.search_stays(start, layout)


def _agree(start, layout):
    hidden = private.owned(layout)
    for secret in (False, True):
        assert new_reaches(start, layout, secret) == glob_reaches(start, hidden, secret), secret
    assert new_stays(start, layout) == glob_stays(start, layout)


@pytest.fixture
def tree(layout):
    content = layout.content
    (content / "drafts" / "rag" / "a.md").write_text("a", encoding="utf-8")
    (content / "dossiers" / "rag" / "a").mkdir(parents=True)
    (content / "dossiers" / "rag" / "a" / "scope.md").write_text("s", encoding="utf-8")
    (content / ".hidden").mkdir()
    (content / ".hidden" / "note.md").write_text("n", encoding="utf-8")
    (layout.root / "config.toml").write_text("", encoding="utf-8")
    return content.resolve()


def test_a_plain_tree_with_hidden_names_is_walked_as_glob_walks_it(tree, layout):
    _agree(tree, layout)
    assert new_stays(tree, layout) and not new_reaches(tree, layout, True)
    names = {Path(entry.path).name for entry in walks.tree(tree).entries}
    assert {".hidden", "note.md", "a.md", "scope.md", "figures"} <= names
    assert len(walks.tree(tree).entries) == len(list(tree.rglob("*"))) + 1


def test_a_start_that_is_no_directory_holds_nothing(tree, layout):
    for start in (tree / "drafts" / "rag" / "a.md", tree / "missing"):
        _agree(start, layout)
        assert walks.tree(start) == walks.Tree((), False)


@pytest.mark.parametrize("name", [".env", ".env.local", ".git", ".GIT", ".codex"])
@pytest.mark.parametrize("kind", ["file", "dir"])
def test_a_secret_or_private_name_in_the_tree_is_found(tree, layout, name, kind):
    held = tree / ".hidden" / name
    held.mkdir() if kind == "dir" else held.write_text("x", encoding="utf-8")
    _agree(tree, layout)
    assert new_reaches(tree, layout, True)
    assert new_stays(tree, layout) == new_reaches(tree, layout, False) == (name == ".codex")


@posix
@pytest.mark.parametrize(
    "target", ["outside_dir", "outside_file", "scope_dir", "config", "dangling"]
)
def test_a_link_out_of_the_tree_is_followed_to_where_it_goes(tree, layout, tmp_path, target):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.md").write_text("p", encoding="utf-8")
    goes = {
        "outside_dir": outside,
        "outside_file": outside / "private.md",
        "scope_dir": layout.scope_dir,
        "config": layout.root / "config.toml",
        "dangling": layout.runtime_dir / "open.html",
    }[target]
    (tree / "drafts" / "link").symlink_to(goes)
    _agree(tree, layout)
    assert not new_stays(tree, layout)
    assert new_reaches(tree, layout, False) == (target in ("scope_dir", "dangling"))


@posix
def test_a_link_to_a_directory_inside_the_tree_is_entered_and_counted_again(tree, layout):
    (tree / "drafts" / "again").symlink_to(tree / "dossiers")
    _agree(tree, layout)
    assert new_stays(tree, layout)
    paths = [Path(entry.path) for entry in walks.tree(tree).entries]
    assert paths.count(tree / "dossiers" / "rag" / "a" / "scope.md") == 2


@posix
def test_a_hard_linked_file_and_a_link_to_the_config_are_secret(tree, layout):
    os.link(tree / "drafts" / "rag" / "a.md", tree / "drafts" / "twin.md")
    _agree(tree, layout)
    assert not new_stays(tree, layout)


@posix
@pytest.mark.parametrize("target", [".", "..", "../.."])
def test_a_link_back_into_the_walk_is_never_a_tree_to_allow(tree, layout, target):
    (tree / "drafts" / "rag" / "loop").symlink_to(target)
    found = walks.tree(tree)
    assert found.unbounded and len(found.entries) < 30
    assert new_reaches(tree, layout, False) and not new_stays(tree, layout)


@posix
def test_a_link_to_itself_is_a_name_and_not_a_directory(tree, layout):
    (tree / "drafts" / "self").symlink_to("self")
    assert not walks.tree(tree).unbounded
    assert new_stays(tree, layout) == glob_stays(tree, layout)


@pytest.mark.parametrize("over", [False, True], ids=["at_the_limit", "one_over"])
def test_a_tree_over_the_limit_is_never_allowed(tree, layout, monkeypatch, over):
    root = layout.root.resolve()
    for number in range(5 + over):
        (tree / f"f{number}.md").write_text("x", encoding="utf-8")
    limit = len(list(root.rglob("*"))) + 1 - over
    monkeypatch.setattr(walks, "LIMIT", limit)
    found = walks.tree(root)
    assert (found.unbounded, len(found.entries)) == (over, limit + over)
    assert new_reaches(root, layout, False) is over
    assert new_reaches(root, layout, False) == glob_reaches(root, private.owned(layout), False)
    decision = decide_all([Command("grep -rn x content")], READ, layout)
    assert decision.verdict == ("deny" if over else "allow")


def test_a_search_root_over_the_limit_does_not_stay(tree, layout, monkeypatch):
    assert new_stays(tree, layout)
    monkeypatch.setattr(walks, "LIMIT", len(list(tree.rglob("*"))))
    assert walks.tree(tree).unbounded
    assert not new_stays(tree, layout) and not glob_stays(tree, layout)


def _grown(tree, rng, outside):
    dirs = [tree]
    for number in range(rng.randrange(5, 40)):
        parent = rng.choice(dirs)
        name = rng.choice(
            ["n", ".n", "N", ".env", ".git", ".codex", "x"][: rng.choice([3, 3, 3, 7])]
        )
        path = parent / f"{name}{number}" if name in ("n", ".n", "N", "x") else parent / name
        kind = rng.choice(["dir", "dir", "file", "file", "file", "link", "hard"])
        if path.exists() or path.is_symlink():
            continue
        if kind == "dir":
            path.mkdir()
            dirs.append(path)
        elif kind == "file":
            path.write_text("x", encoding="utf-8")
        elif kind == "link":
            files = [p for p in tree.rglob("*") if p.is_file()]
            later = [d for d in dirs if d != tree and not path.is_relative_to(d)]
            path.symlink_to(rng.choice([*files, *later, *outside, tree / "missing"]))
        else:
            files = [p for p in tree.rglob("*") if p.is_file() and not p.is_symlink()]
            if files:
                os.link(rng.choice(files), path)


def _cyclic(tree):
    return walks.tree(tree).unbounded and len(walks.tree(tree).entries) <= walks.LIMIT


@posix
@pytest.mark.parametrize("seed", range(60))
def test_random_trees_get_the_glob_walks_verdicts(tree, layout, tmp_path, seed):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "f.md").write_text("x", encoding="utf-8")
    _grown(tree, random.Random(seed), [outside, outside / "f.md", layout.scope_dir])
    if _cyclic(tree):
        assert new_reaches(tree, layout, False) and not new_stays(tree, layout)
    else:
        _agree(tree, layout)


def test_one_recursive_search_walks_each_start_once(tree, layout, monkeypatch):
    walked = []
    real = walks._walk
    monkeypatch.setattr(walks, "_walk", lambda start: walked.append(start) or real(start))
    decision = decide_all([Command("grep -rn x content")], READ, layout)
    assert decision.verdict == "allow"
    assert sorted(walked) == sorted({layout.root.resolve(), tree, layout.root.resolve() / "x"})


def test_a_walk_is_not_remembered_past_its_decision(tree, layout):
    assert decide_all([Command("grep -rn x content")], READ, layout).verdict == "allow"
    (tree / ".env").write_text("K=1", encoding="utf-8")
    assert decide_all([Command("grep -rn x content")], READ, layout).verdict == "ask"
    assert walks._MEMO.get() is None


def test_a_walk_outside_a_decision_is_made_each_time(tree):
    assert walks.tree(tree) is not walks.tree(tree)
    with walks.remembered():
        first = walks.tree(tree)
        with walks.remembered():
            assert walks.tree(tree) is first
        assert walks.tree(tree) is first


@pytest.mark.slow
def test_ten_thousand_entries_are_judged_well_inside_the_hooks_deadline(tree, layout):
    for number in range(98):
        folder = tree / "dossiers" / f"d{number}"
        folder.mkdir()
        for name in range(100):
            (folder / f"f{name}.md").write_text("x", encoding="utf-8")
    assert len(walks.tree(tree).entries) > 9_900
    started = time.perf_counter()
    decision = decide_all([Command("grep -rn x content")], READ, layout)
    assert decision.verdict == "allow"
    assert time.perf_counter() - started < 2.5


class _Named:
    def __init__(self, entry, **said):
        self._entry, self._said = entry, said
        self.name, self.path = entry.name, entry.path

    def is_symlink(self):
        return self._said.get("symlink", False)

    def is_junction(self):
        return self._said.get("junction", False)

    def is_dir(self, follow_symlinks=True):
        if self._said.get("unreadable"):
            raise OSError("no type")
        return self._said.get("dir", False)

    def stat(self, follow_symlinks=True):
        if self._said.get("unreadable"):
            raise OSError("no status")
        return self._said.get("status") or self._entry.stat(follow_symlinks=follow_symlinks)


class _Reparse:
    st_file_attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT


def _disguised(monkeypatch, name, **said):
    real = walks._listed

    def listed(path):
        return [_Named(e, **said) if e.name == name else e for e in real(path)]

    monkeypatch.setattr(walks, "_listed", listed)


@posix
@pytest.mark.parametrize(
    "said",
    [{"junction": True}, {"status": _Reparse()}, {"unreadable": True}],
    ids=["junction", "reparse_point", "unclassified"],
)
@pytest.mark.parametrize("goes", ["outside", "private", "cycle"])
def test_a_name_that_is_a_link_in_any_other_form_is_resolved_as_one(
    tree, layout, tmp_path, monkeypatch, said, goes
):
    outside = tmp_path / "outside"
    outside.mkdir()
    target = {"outside": outside, "private": layout.scope_dir, "cycle": tree}[goes]
    (tree / "drafts" / "joined").symlink_to(target)
    _disguised(monkeypatch, "joined", dir=True, **said)
    found = walks.tree(tree)
    assert str(target.resolve()) in [entry.path for entry in found.entries]
    assert found.unbounded is (goes == "cycle")
    assert not new_stays(tree, layout)
    assert new_reaches(tree, layout, False) is (goes != "outside")
    decision = decide_all([Command("grep -rn x content")], READ, layout)
    assert decision.verdict == ("ask" if goes == "outside" else "deny")


def test_a_name_that_cannot_be_resolved_is_never_a_tree_to_allow(tree, layout, monkeypatch):
    real = os.path.realpath

    def resolved(path, **kwargs):
        if str(path).endswith("joined"):
            raise OSError("cannot resolve")
        return real(path, **kwargs)

    (tree / "drafts" / "joined").mkdir()
    _disguised(monkeypatch, "joined", junction=True)
    monkeypatch.setattr(walks.os.path, "realpath", resolved)
    assert walks.tree(tree).unbounded
    assert new_reaches(tree, layout, False) and not new_stays(tree, layout)


def _junction(link, target):
    import _winapi

    _winapi.CreateJunction(str(target), str(link))


@windows
@pytest.mark.parametrize("goes", ["outside", "private"])
def test_a_junction_out_of_the_tree_is_followed_to_where_it_goes(tree, layout, tmp_path, goes):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.md").write_text("p", encoding="utf-8")
    layout.scope_dir.mkdir(exist_ok=True)
    _junction(tree / "drafts" / "joined", outside if goes == "outside" else layout.scope_dir)
    _agree(tree, layout)
    assert not new_stays(tree, layout)
    assert new_reaches(tree, layout, False) is (goes == "private")
    decision = decide_all([Command("grep -rn x content")], READ, layout)
    assert decision.verdict == ("ask" if goes == "outside" else "deny")


@windows
def test_a_junction_back_into_the_walk_ends_and_is_never_a_tree_to_allow(tree, layout, monkeypatch):
    monkeypatch.setattr(walks, "LIMIT", 200)
    _junction(tree / "drafts" / "rag" / "loop", tree)
    found = walks.tree(tree)
    assert found.unbounded and len(found.entries) < 30
    assert new_reaches(tree, layout, False) and not new_stays(tree, layout)
    assert decide_all([Command("grep -rn x content")], READ, layout).verdict == "deny"


def test_a_directory_that_cannot_be_listed_holds_nothing_as_glob_reads_it(tree, monkeypatch):
    real = os.scandir

    def scanned(path):
        if str(path).endswith(".hidden"):
            raise PermissionError("unreadable")
        return real(path)

    monkeypatch.setattr(walks.os, "scandir", scanned)
    names = {Path(entry.path).name for entry in walks.tree(tree).entries}
    assert ".hidden" in names and "note.md" not in names
