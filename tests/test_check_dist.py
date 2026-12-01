import io
import tarfile
import zipfile

import pytest

from scripts import check_dist
from tests.conftest import REPO_ROOT

PAGE = "# Page\n\nSee [the CLI](CLI.md#flags) and ![demo](images/demo.gif).\n"
GOOD = {
    "README.md": "[docs](docs/CLI.md)\n",
    "docs/CLI.md": PAGE,
    "docs/images/demo.gif": "GIF89a",
    "chitragupta/__init__.py": "",
}


def _dist(tmp_path, wheel=GOOD, sdist=("chitragupta/__init__.py", "pyproject.toml")):
    with zipfile.ZipFile(tmp_path / "chitragupta_cli-1.0.0-py3-none-any.whl", "w") as zf:
        for name, text in wheel.items():
            zf.writestr(name, text)
    with tarfile.open(tmp_path / "chitragupta_cli-1.0.0.tar.gz", "w:gz") as tf:
        for name in sdist:
            info = tarfile.TarInfo(f"chitragupta_cli-1.0.0/{name}")
            info.size = 1
            tf.addfile(info, io.BytesIO(b"x"))
    return tmp_path


def _wheel_with(page):
    return {**GOOD, "docs/CLI.md": page}


def test_a_clean_dist_passes(tmp_path, capsys):
    assert check_dist.main([str(_dist(tmp_path))]) == 0
    assert "ok" in capsys.readouterr().out


def test_an_sdist_carrying_docs_fails(tmp_path, capsys):
    dist = _dist(tmp_path, sdist=("pyproject.toml", "docs/CLI.md", "docs/images/demo.gif"))
    assert check_dist.main([str(dist)]) == 1
    out = capsys.readouterr().out
    assert "sdist carries docs/ (2 files)" in out


def test_a_link_to_a_file_only_the_checkout_holds_fails(tmp_path, capsys):
    dist = _dist(tmp_path, wheel=_wheel_with("Read the [licence](../LICENSE).\n"))
    assert check_dist.main([str(dist)]) == 1
    assert "docs/CLI.md links to ../LICENSE" in capsys.readouterr().out


@pytest.mark.parametrize(
    "page,ref",
    [
        ('<img src="images/gone.png" alt="x">\n', "images/gone.png"),
        ('<a href="GONE.md">x</a>\n', "GONE.md"),
        ('<img srcset="images/demo.gif 1x, images/dark.png 2x">\n', "images/dark.png"),
        ("[ref]: missing/page.md\n", "missing/page.md"),
        ('[t](<spaced name.md> "title")\n', "spaced name.md"),
        ("[t](has%20space.md)\n", "has%20space.md"),
        ("[t](/absolute.md)\n", "/absolute.md"),
    ],
)
def test_every_reference_form_is_resolved(tmp_path, capsys, page, ref):
    assert check_dist.main([str(_dist(tmp_path, wheel=_wheel_with(page)))]) == 1
    assert f"docs/CLI.md links to {ref}" in capsys.readouterr().out


@pytest.mark.parametrize(
    "page",
    [
        "[site](https://example.org/x.md) [mail](mailto:a@b.c) [top](#top) [cdn](//cdn/x.js)\n",
        "```bash\n[not](a-link.md)\n```\n",
        "~~~\n<img src='nope.png'>\n~~~\n",
        "Use `[x](inline-code.md)` as written.\n",
        "[the folder](images/) and [itself](CLI.md) and [here](./images/demo.gif?raw=1)\n",
        '<img srcset="">\n',
    ],
)
def test_what_is_not_a_packaged_reference_is_ignored(tmp_path, page):
    assert check_dist.main([str(_dist(tmp_path, wheel=_wheel_with(page)))]) == 0


def test_only_the_docs_and_the_top_level_pages_are_scanned(tmp_path):
    wheel = {**GOOD, ".claude/skills/x/SKILL.md": "[out](../../../nowhere.md)\n"}
    assert check_dist.main([str(_dist(tmp_path, wheel=wheel))]) == 0


@pytest.mark.parametrize("kind", ["WHEEL", "SDIST"])
def test_a_file_over_its_budget_fails(tmp_path, capsys, monkeypatch, kind):
    monkeypatch.setitem(check_dist.BUDGETS, kind.lower(), 10)
    assert check_dist.main([str(_dist(tmp_path))]) == 1
    assert f"{kind.lower()} is " in capsys.readouterr().out


@pytest.mark.parametrize("workflow", ["ci.yml", "release.yml"])
def test_both_workflows_run_it_on_what_they_built(workflow):
    text = (REPO_ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    assert "run: uv build --sdist --wheel\n" in text
    assert "run: python3 scripts/check_dist.py dist\n" in text
