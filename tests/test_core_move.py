import importlib.util
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


core_move = _load("core_move")
rw = core_move.rewrite

MOVES = [
    ("chitragupta/alpha.py", "chitragupta/core/alpha.py"),
    ("chitragupta/beta", "chitragupta/core/beta"),
    ("chitragupta/figure", "chitragupta/core/figure"),
    ("tests/test_alpha.py", "tests/core/test_alpha.py"),
]
PLAN = rw.Plan(
    modules=rw.module_pairs(MOVES),
    paths=sorted(MOVES),
    entry_points=frozenset({"chitragupta.figure"}),
)


def _py(source, plan=PLAN, path="x.py"):
    return rw.rewrite_python(source, path, plan)


class TestModuleNames:
    def test_a_file_or_package_maps_to_its_module_and_other_files_do_not(self):
        pairs = rw.module_pairs(
            [
                ("chitragupta/a.py", "chitragupta/core/a.py"),
                ("chitragupta/p/__init__.py", "chitragupta/core/p/__init__.py"),
                ("chitragupta/q", "chitragupta/core/q"),
                ("tests/web/a.test.js", "tests/topic/a.test.js"),
            ]
        )
        assert pairs == {
            "chitragupta.a": "chitragupta.core.a",
            "chitragupta.p": "chitragupta.core.p",
            "chitragupta.q": "chitragupta.core.q",
        }

    def test_the_longest_moved_prefix_wins_and_a_lookalike_is_left_alone(self):
        modules = {"chitragupta.a": "chitragupta.core.a", "chitragupta.a.b": "chitragupta.x.b"}
        assert rw.renamed("chitragupta.a", modules) == "chitragupta.core.a"
        assert rw.renamed("chitragupta.a.c", modules) == "chitragupta.core.a.c"
        assert rw.renamed("chitragupta.a.b.d", modules) == "chitragupta.x.b.d"
        assert rw.renamed("chitragupta.ab", modules) is None


class TestImports:
    def test_a_plain_import_keeps_its_alias(self):
        source = "import os\nimport chitragupta.alpha\nimport chitragupta.alpha as a\n"
        result = _py(source)
        assert result.text == (
            "import os\nimport chitragupta.core.alpha\nimport chitragupta.core.alpha as a\n"
        )
        assert result.edits == {"import": 2}

    def test_a_from_import_of_a_moved_module_is_renamed(self):
        assert _py("from chitragupta.beta.x import y\n").text == (
            "from chitragupta.core.beta.x import y\n"
        )

    def test_a_from_import_splits_by_new_parent(self):
        source = "def f():\n    from chitragupta import alpha as a, gamma, beta\n"
        assert _py(source).text == (
            "def f():\n"
            "    from chitragupta.core import alpha as a, beta\n"
            "    from chitragupta import gamma\n"
        )

    def test_a_renamed_module_keeps_the_name_it_was_bound_to(self):
        plan = rw.Plan(
            modules=rw.module_pairs([("chitragupta/p/a_cli.py", "chitragupta/cli/p/a.py")]),
            paths=[],
        )
        source = "from chitragupta.p import a, a_cli\nfrom chitragupta.p import a_cli as c\n"
        assert _py(source, plan).text == (
            "from chitragupta.p import a\n"
            "from chitragupta.cli.p import a as a_cli\n"
            "from chitragupta.cli.p import a as c\n"
        )
        assert core_move.canonical(source, plan) == core_move.canonical(_py(source, plan).text)

    def test_a_split_import_keeps_its_comment_on_every_statement(self):
        flat = "from chitragupta import alpha, gamma  # noqa: E402\nX = 1  # chitragupta.alpha\n"
        wrapped = "from chitragupta import (  # noqa: E402\n    alpha,\n    gamma,\n)\n"
        expected = (
            "from chitragupta.core import alpha  # noqa: E402\n"
            "from chitragupta import gamma  # noqa: E402\n"
        )
        assert _py(flat).text == expected + "X = 1  # chitragupta.core.alpha\n"
        assert _py(wrapped).text == expected
        assert _py(expected).text == expected

    def test_unmapped_and_relative_imports_stay_and_a_moved_test_module_follows(self):
        source = (
            "from chitragupta import gamma\nfrom . import alpha\nfrom tests import test_alpha\n"
        )
        result = _py(source)
        assert result.text == source.replace(
            "from tests import test_alpha", "from tests.core import test_alpha"
        )


class TestStrings:
    def test_a_module_string_and_an_f_string_part_are_renamed(self):
        source = "A = 'chitragupta.alpha.f'\nB = f\"chitragupta.beta.{x}\"\nC = 'chitragupta.ab'\n"
        assert _py(source).text == (
            "A = 'chitragupta.core.alpha.f'\nB = f\"chitragupta.core.beta.{x}\"\n"
            "C = 'chitragupta.ab'\n"
        )

    def test_an_entry_point_a_logger_and_an_import_target_are_kept(self):
        source = (
            'run(["python", "-m", "chitragupta.alpha"])\n'
            'run("-m", "chitragupta.alpha.x")\n'
            'logging.getLogger("chitragupta.alpha")\n'
            'getLogger("chitragupta.beta")\n'
            'f(logger="chitragupta.alpha")\n'
            'f(logger="chitragupta/beta/log")\n'
        )
        result = _py(source)
        assert result.text == source
        assert result.refused == []

    def test_a_module_after_dash_m_in_a_split_literal_is_kept(self):
        source = (
            'X = (\n    "run `python -m "\n    "chitragupta.alpha x`, see chitragupta.alpha"\n)\n'
        )
        assert _py(source).text == source.replace(
            "see chitragupta.alpha", "see chitragupta.core.alpha"
        )

    def test_an_escaped_module_after_dash_m_keeps_its_whole_literal(self):
        source = 'X = ("chitragupta\\x2ealpha python -m " "chitragupta.alpha")\n'
        assert _py(source).text == source

    def test_an_undecided_public_entry_point_is_refused(self):
        result = _py('\nNAME = "chitragupta.figure"\n', path="m.py")
        assert result.text == '\nNAME = "chitragupta.figure"\n'
        assert result.refused == ["m.py:2: 'chitragupta.figure' is a public entry point"]

    def test_a_decision_keeps_or_replaces_an_entry_point(self):
        keep = rw.Plan(PLAN.modules, PLAN.paths, PLAN.entry_points, {"m.py:1": "keep"})
        swap = rw.Plan(PLAN.modules, PLAN.paths, PLAN.entry_points, {"m.py:1": "chitragupta.x"})
        assert _py('N = "chitragupta.figure"\n', keep, "m.py").text == 'N = "chitragupta.figure"\n'
        assert _py('N = "chitragupta.figure"\n', swap, "m.py").text == 'N = "chitragupta.x"\n'
        assert _py('N = "chitragupta.figure"\n', swap, "m.py").refused == []

    def test_a_string_split_across_literals_is_refused(self):
        result = _py('N = ("chitragupta.al" "pha")\n', path="m.py")
        assert result.text == 'N = ("chitragupta.al" "pha")\n'
        assert result.refused == ["m.py:1: 'chitragupta.alpha' is not one literal"]

    def test_offsets_count_characters_not_utf8_bytes(self):
        source = 'X = "é—"; Y = "chitragupta.alpha"\n'
        assert _py(source).text == 'X = "é—"; Y = "chitragupta.core.alpha"\n'


class TestProseAndPaths:
    def test_comments_and_docstrings_are_rewritten_except_after_dash_m(self):
        source = (
            '"""Uses chitragupta.alpha.f and chitragupta/beta/x.py."""\n'
            "# python -m chitragupta.alpha does nothing; chitragupta.figure is public\n"
        )
        assert _py(source).text == (
            '"""Uses chitragupta.core.alpha.f and chitragupta/core/beta/x.py."""\n'
            "# python -m chitragupta.alpha does nothing; chitragupta.figure is public\n"
        )

    def test_a_path_chain_and_a_path_string_are_rewritten_at_word_boundaries(self):
        source = (
            'A = REPO_ROOT / "chitragupta" / "beta" / "x.py"\n'
            'B = "chitragupta/alpha.py"\n'
            'C = "chitragupta/alphabet.py"\n'
            'D = "chitragupta/beta.py"\n'
        )
        assert _py(source).text == (
            'A = REPO_ROOT / "chitragupta" / "core" / "beta" / "x.py"\n'
            'B = "chitragupta/core/alpha.py"\n'
            'C = "chitragupta/alphabet.py"\n'
            'D = "chitragupta/beta.py"\n'
        )

    def test_text_files_take_paths_globs_and_dotted_names(self):
        plan = rw.Plan(PLAN.modules, [*PLAN.paths, ("tests/web/*.test.js", "tests/t/*.test.js")])
        text = (
            "See chitragupta/beta. Run `node --test tests/web/*.test.js`.\n"
            "Not .x/chitragupta/beta or chitragupta.alpha_x; yes tests.test_alpha.\n"
            '["-m", "chitragupta.beta"] and python -m chitragupta.beta\n'
        )
        result = rw.rewrite_text(text, plan)
        assert result.text == (
            "See chitragupta/core/beta. Run `node --test tests/t/*.test.js`.\n"
            "Not .x/chitragupta/beta or chitragupta.alpha_x; yes tests.core.test_alpha.\n"
            '["-m", "chitragupta.beta"] and python -m chitragupta.beta\n'
        )
        assert result.edits == {"path": 2, "dotted": 1}

    def test_overlapping_matches_keep_the_longest_and_a_no_op_is_not_counted(self):
        plan = rw.Plan({}, [("a/b", "a/b"), ("a/b/c.md", "z/c.md"), ("a/b", "a/b")])
        result = rw.rewrite_text("see a/b/c.md and a/b\n", plan)
        assert result.text == "see z/c.md and a/b\n"
        assert result.edits == {"path": 1}

    def test_a_second_pass_changes_nothing(self):
        source = (
            "from chitragupta import alpha, gamma\n"
            'P = "chitragupta/alpha.py"  # chitragupta.beta\n'
            'R = REPO_ROOT / "tests" / "test_alpha.py"\n'
        )
        once = _py(source).text
        assert once != source
        assert _py(once).text == once
        assert _py(once).edits == {}


class TestRepoRoot:
    def test_the_assignment_becomes_an_import_after_the_last_one(self):
        source = (
            "import json\nfrom pathlib import Path\n\n"
            "REPO_ROOT = Path(__file__).resolve().parent.parent\n"
            'DATA = Path(__file__).resolve().parent.parent / "d"\n'
        )
        assert rw.anchor_repo_root(source) == (
            "import json\nfrom pathlib import Path\nfrom tests.conftest import REPO_ROOT\n\n"
            'DATA = REPO_ROOT / "d"\n'
        )

    def test_an_existing_import_is_not_repeated(self):
        source = (
            "from tests.conftest import REPO_ROOT, run_python\n"
            'X = Path(__file__).resolve().parent.parent / "x"\n'
        )
        assert rw.anchor_repo_root(source) == (
            'from tests.conftest import REPO_ROOT, run_python\nX = REPO_ROOT / "x"\n'
        )

    def test_a_module_without_imports_gets_the_import_first(self):
        assert rw.anchor_repo_root("X = Path(__file__).resolve().parent.parent\n") == (
            "from tests.conftest import REPO_ROOT\nX = REPO_ROOT\n"
        )

    def test_a_module_without_the_expression_is_unchanged(self):
        assert rw.anchor_repo_root("X = 1\n") == "X = 1\n"


def _write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.encode("utf-8"))


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


TREE = {
    "chitragupta/__init__.py": "",
    "chitragupta/alpha.py": "X = 1\n",
    "chitragupta/beta/__init__.py": "",
    "chitragupta/uses.py": "from chitragupta import alpha, beta\n",
    "tests/test_alpha.py": (
        "from pathlib import Path\n\nREPO_ROOT = Path(__file__).resolve().parent.parent\n"
    ),
    "tests/test_plain.py": "def test_x():\n    pass\n",
    "tests/web/a.test.js": "// tests/web/a.test.js\n",
    "docs/x.md": "See `chitragupta/alpha.py`, `tests/test_alpha.py` and chitragupta.beta.\n",
    "plans/p.md": "chitragupta/alpha.py\n",
    "logo.png": "not text\n",
}

MAPPING = """
entry_points = ["chitragupta.figure"]
skip = ["plans/"]

[slices.s9]
moves = [
    ["chitragupta/alpha.py", "chitragupta/core/alpha.py"],
    ["chitragupta/beta", "chitragupta/core/beta"],
    ["tests/test_alpha.py", "tests/core/test_alpha.py"],
    ["tests/test_plain.py", "tests/core/test_plain.py"],
    ["tests/web/a.test.js", "tests/topic/a.test.js"],
]

[slices.shim]
moves = [["chitragupta/alpha.py", "chitragupta/core/alpha.py"]]
shims = ["chitragupta/alpha.py"]

[slices.bad]
moves = [["chitragupta/uses.py", "chitragupta/alpha.py"]]

[slices.gone]
moves = [["chitragupta/nothing.py", "chitragupta/core/nothing.py"]]
"""


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    _write(root, TREE)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    (tmp_path / "core_move.toml").write_text(MAPPING, encoding="utf-8")
    formatted = []
    monkeypatch.setattr(core_move, "format_python", lambda _root, names: formatted.append(names))

    def run(name="s9"):
        return core_move.main([name], root=root, mapping=tmp_path / "core_move.toml")

    run.root, run.formatted = root, formatted
    return run


def _snapshot(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


class TestASlice:
    def test_a_slice_moves_creates_packages_and_rewrites(self, repo, capsys):
        assert repo() == 0
        root = repo.root
        assert (root / "chitragupta/core/__init__.py").read_bytes() == b""
        assert (root / "tests/core/__init__.py").is_file()
        assert (root / "chitragupta/uses.py").read_text(encoding="utf-8") == (
            "from chitragupta.core import alpha, beta\n"
        )
        assert (root / "tests/core/test_alpha.py").read_text(encoding="utf-8") == (
            "from pathlib import Path\nfrom tests.conftest import REPO_ROOT\n\n"
        )
        assert (root / "docs/x.md").read_text(encoding="utf-8") == (
            "See `chitragupta/core/alpha.py`, `tests/core/test_alpha.py` and "
            "chitragupta.core.beta.\n"
        )
        assert (root / "plans/p.md").read_text(encoding="utf-8") == "chitragupta/alpha.py\n"
        assert (root / "tests/topic/a.test.js").read_text(encoding="utf-8") == (
            "// tests/topic/a.test.js\n"
        )
        out = capsys.readouterr().out
        assert out.startswith("core_move s9: 5 moved, 4 files rewritten\n")
        assert "  created chitragupta/core/__init__.py\n" in out
        assert "  rewrote tests/core/test_alpha.py: repo_root 1\n" in out
        assert sorted(repo.formatted[0]) == [
            "chitragupta/uses.py",
            "docs/x.md",
            "tests/core/test_alpha.py",
            "tests/topic/a.test.js",
        ]

    def test_a_second_run_is_a_no_op(self, repo, capsys):
        repo()
        before = _snapshot(repo.root)
        capsys.readouterr()
        assert repo() == 0
        assert _snapshot(repo.root) == before
        assert capsys.readouterr().out == "core_move s9: 0 moved, 0 files rewritten\n"

    def test_a_refused_site_is_reported_and_exits_1(self, repo, capsys):
        _write(
            repo.root, {"chitragupta/figure/__init__.py": "", "m.py": 'N = "chitragupta.figure"\n'}
        )
        _git(repo.root, "add", "-A")
        mapping = repo.root.parent / "core_move.toml"
        mapping.write_text(
            mapping.read_text(encoding="utf-8")
            + '\n[slices.fig]\nmoves = [["chitragupta/figure", "chitragupta/core/figure"]]\n',
            encoding="utf-8",
        )
        assert repo("fig") == 1
        assert "  refused m.py:1: 'chitragupta.figure' is a public entry point" in (
            capsys.readouterr().out
        )

    def test_a_listed_shim_at_the_old_path_counts_as_moved(self, repo, capsys):
        assert repo("shim") == 0
        _write(repo.root, {"chitragupta/alpha.py": "from chitragupta.core.alpha import X\n"})
        before = _snapshot(repo.root)
        capsys.readouterr()
        assert repo("shim") == 0
        assert _snapshot(repo.root) == before
        assert capsys.readouterr().out == "core_move shim: 0 moved, 0 files rewritten\n"

    def test_an_unlisted_file_at_the_old_path_stops_the_run(self, repo):
        repo()
        _write(repo.root, {"chitragupta/alpha.py": "X = 2\n"})
        with pytest.raises(SystemExit, match="cannot move chitragupta/alpha.py"):
            repo()

    @pytest.mark.parametrize("name", ["bad", "gone"])
    def test_a_move_that_cannot_happen_stops_the_run(self, repo, name):
        with pytest.raises(SystemExit, match="cannot move"):
            repo(name)

    def test_an_unknown_slice_stops_the_run(self, repo):
        with pytest.raises(SystemExit, match="has no slice 'nope'"):
            repo("nope")


STRINGS = (
    "import chitragupta.alpha as a\n"
    "from chitragupta import gamma, alpha, delta, beta\n"
    "from . import alpha as rel\n"
    "from pathlib import Path\n\n"
    "REPO_ROOT = Path(__file__).resolve().parent.parent\n"
    'A = "chitragupta.alpha.X"\n'
    'E = f"chitragupta.alpha.{A}"\n'
    'F = "see chitragupta.alpha.X"\n'
    'B = REPO_ROOT / "chitragupta" / "alpha.py"\n'
    'C = "see chitragupta/beta/x and chitragupta.figure"\n'
    'D = "python -m chitragupta.alpha"\n'
    'run(["-m", "chitragupta.alpha"])\n'
)


NESTED = """
[slices.nest]
moves = [
    ["chitragupta/beta", "chitragupta/core/beta"],
    ["chitragupta/alpha.py", "chitragupta/core/beta/alpha.py"],
    ["tests/test_alpha.py", "tests/core/test_alpha.py"],
]
"""


class TestVerify:
    def test_only_hand_edits_new_files_and_unrelated_deletions_are_reported(self, repo, capsys):
        root = repo.root
        _write(root, {"chitragupta/strings.py": STRINGS, "chitragupta/gone.py": "X = 1\n"})
        _git(root, "add", "-A")
        _git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        mapping = root.parent / "core_move.toml"
        mapping.write_text(mapping.read_text(encoding="utf-8") + NESTED, encoding="utf-8")
        assert repo("nest") == 0
        _write(root, {"chitragupta/uses.py": "from chitragupta.core.beta import alpha\n"})
        _write(root, {"chitragupta/new.py": "Y = 2\n"})
        _git(root, "rm", "-q", "chitragupta/gone.py")
        capsys.readouterr()
        assert core_move.main(["nest", "--verify", "HEAD"], root=root, mapping=mapping) == 0
        assert capsys.readouterr().out == (
            "core_move nest --verify HEAD: 4 equal, 1 differ, 3 added, 1 deleted\n"
            "  differ chitragupta/uses.py\n"
            "  added chitragupta/core/__init__.py\n"
            "  added chitragupta/new.py\n"
            "  added tests/core/__init__.py\n"
            "  deleted chitragupta/gone.py\n"
        )

    def test_a_string_the_script_would_rename_is_equal_only_once_renamed(self):
        assert core_move.canonical('A = "chitragupta.alpha"\n', PLAN) == core_move.canonical(
            'A = "chitragupta.core.alpha"\n'
        )
        assert core_move.canonical('A = "chitragupta.alpha"\n', PLAN) != core_move.canonical(
            'A = "chitragupta.alpha"\n'
        )


class TestFormat:
    def test_only_python_files_are_formatted(self, monkeypatch, tmp_path):
        calls = []
        monkeypatch.setattr(core_move.subprocess, "run", lambda argv, **kw: calls.append(argv))
        core_move.format_python(tmp_path, ["b.py", "a.md", "a.py"])
        core_move.format_python(tmp_path, ["a.md"])
        assert calls == [[sys.executable, "-m", "ruff", "format", "--quiet", "a.py", "b.py"]]


class TestTheRealMapping:
    def test_every_s1_move_has_landed(self):
        moves, plan, skip, shims = core_move.load_slice("s1")
        assert len(moves) == 3
        assert [old for old, _ in moves if (REPO_ROOT / old).exists() and old not in shims] == []
        assert [new for _, new in moves if not (REPO_ROOT / new).exists()] == []
        assert shims == {"chitragupta/corpus.py", "chitragupta/sync.py"}
        assert plan.modules["chitragupta.corpus"] == "chitragupta.cli.corpus"
        assert plan.modules["chitragupta.sync"] == "chitragupta.cli.corpus.sync"
        assert plan.modules["chitragupta.core.corpus.ledger_cli"] == "chitragupta.cli.corpus.ledger"
        assert "chitragupta.install" in plan.entry_points
        assert "chitragupta.__main__" in plan.entry_points
        assert "plans/" in skip
        assert "docs/examples/sample-project/content/" in skip
