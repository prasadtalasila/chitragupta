import contextlib
import io
import json
import os
import re
import sys

import pytest

from chitragupta.__main__ import main
from tests.conftest import run_python

TITLES = {"Options", "Arguments", "Commands"}
CHOICE_HEADING = re.compile(r"\{[\w-]+(,[\w-]+)+\}")
EXTRAS = (
    "torch torchvision sentence_transformers chromadb bertopic docling adapters scipy "
    "networkx pypdfium2 diffusers transformers accelerate fastapi uvicorn starlette"
).split()


def _help(path: list[str]) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.suppress(SystemExit):
        main([*path, "--help"])
    return out.getvalue()


def _commands(text: str) -> list[str]:
    names = []
    listing = False
    for line in text.splitlines():
        if line == "Commands:":
            listing = True
        elif listing and not line.strip():
            break
        elif listing and re.match(r"^  \S", line):
            names.append(line.split()[0])
    return names


def _walk(path: list[str]) -> list[list[str]]:
    found = [path]
    for name in _commands(_help(path)):
        found.extend(_walk([*path, name]))
    return found


def _tree() -> list[list[str]]:
    return _walk([])


TREE = _tree()
IDS = [" ".join(path) or "(root)" for path in TREE]


@pytest.fixture(scope="module")
def bare(tmp_path_factory):
    folder = tmp_path_factory.mktemp("no-project")
    return folder, {
        "CONFIG_PATH": str(folder / "config.toml"),
        "CHITRAGUPTA_PROJECT": str(folder),
        "COLUMNS": "80",
    }


def test_the_walk_found_the_whole_tree():
    assert len(TREE) >= 98
    assert ["draft", "dossier", "init"] in TREE
    assert ["review", "verbatim", "scan"] in TREE
    assert ["corpus", "sync"] in TREE


@pytest.mark.parametrize("path", TREE, ids=IDS)
def test_help_works_without_a_config_and_reads_like_click(path, bare):
    folder, env = bare
    result = run_python("-m", "chitragupta", *path, "--help", cwd=folder, env={**os.environ, **env})
    assert result.returncode == 0, result.stderr
    assert "Traceback" not in result.stderr
    text = result.stdout
    assert text.startswith("Usage: ")
    titles = set(re.findall(r"^([A-Z][a-z]+):$", text, re.MULTILINE))
    assert titles <= TITLES
    assert not CHOICE_HEADING.search(text)
    assert "  -h, --help" in text
    assert "Show this message and exit." in text
    for line in text.splitlines():
        assert not re.search(r"\w-$", line), line


@pytest.mark.parametrize(
    "module", ["corpus", "draft", "review", "enrich", "doctor", "install", "figure", "init"]
)
def test_the_module_form_prints_help_without_a_config(module, bare):
    folder, env = bare
    result = run_python(
        "-m", f"chitragupta.{module}", "--help", cwd=folder, env={**os.environ, **env}
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("Usage: ")


def test_the_gate_module_form_prints_help_without_a_config(bare):
    folder, env = bare
    result = run_python(
        "-m", "chitragupta.draft", "gate", "--help", cwd=folder, env={**os.environ, **env}
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("Usage: python -m chitragupta.draft gate")


@pytest.mark.parametrize(
    "path",
    [path for path in TREE if path != ["enrich"]],  # its front end still swaps sys.argv
    ids=" ".join,
)
def test_help_run_as_the_console_script_names_only_the_console_script(path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["/usr/bin/chitragupta", *path, "--help"])
    text = _help(path)
    assert text.startswith(" ".join(["Usage: chitragupta", *path]) + " ")
    assert "python -m chitragupta" not in text


def test_a_gate_whose_later_argument_is_named_help_still_fails_closed_without_a_config(bare):
    folder, env = bare
    (folder / "x.md").write_text("Text.\n", encoding="utf-8")
    result = run_python(
        "-m", "chitragupta.draft", "gate", "x.md", "--help", cwd=folder, env={**os.environ, **env}
    )
    assert result.returncode == 3
    assert "cp config.toml.example config.toml" in result.stderr
    assert "OK" not in result.stdout


def test_a_run_without_help_still_needs_the_config(bare):
    folder, env = bare
    result = run_python(
        "-m", "chitragupta", "corpus", "ledger", cwd=folder, env={**os.environ, **env}
    )
    assert result.returncode == 2
    assert "cp config.toml.example config.toml" in result.stderr


def test_help_needs_none_of_the_optional_extras(bare):
    folder, env = bare
    program = (
        "import contextlib, io, json, sys\n"
        f"for name in {EXTRAS!r}:\n    sys.modules[name] = None\n"
        "from chitragupta.__main__ import main\n"
        "failed = []\n"
        "for path in json.loads(sys.argv[1]):\n"
        "    with contextlib.redirect_stdout(io.StringIO()):\n"
        "        try:\n"
        "            main([*path, '--help'])\n"
        "        except SystemExit as exc:\n"
        "            if exc.code:\n"
        "                failed.append(path)\n"
        "print(json.dumps(failed))\n"
    )
    result = run_python(
        "-c", program, json.dumps(TREE), "--help", cwd=folder, env={**os.environ, **env}
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []


@pytest.mark.parametrize("path", TREE, ids=IDS)
def test_no_help_names_an_issue_number(path):
    assert not re.search(r"\(#\d+\)", _help(path))


@pytest.mark.parametrize("path", TREE, ids=IDS)
def test_no_help_calls_a_books_unit_a_section(path):
    assert "section's `{#id}`" not in _help(path)
    assert "one section's generation" not in _help(path).lower()
