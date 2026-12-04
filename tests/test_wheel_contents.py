import shutil
import subprocess
import tarfile
import zipfile

import pytest

from tests.conftest import REPO_ROOT

STUBS = {
    "assets/webapp/app/index.html": "<!doctype html>",
    "assets/webapp/app/assets/x.js": "export {};",
    "frontend/src/main.ts": "export {};",
    "frontend/node_modules/vue/index.js": "export {};",
    "chitragupta/__init__.py": "",
}

COPIED = ["pyproject.toml", ".gitignore", "README.md", "LICENSE", "THIRD-PARTY-NOTICES.md"]

TOPIC_APP = ["assets/webapp/index.html", "assets/webapp/app.js", "assets/webapp/vendor/"]

LICENCE_FILES = [
    "LICENSE",
    "THIRD-PARTY-NOTICES.md",
    *sorted(f"licenses/{p.name}" for p in (REPO_ROOT / "licenses").glob("*")),
]


def _git(source, *args):
    subprocess.run(["git", *args], cwd=source, check=True, capture_output=True)


def _isolated_source(source):
    tracked = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "assets", "licenses"],
        capture_output=True,
        check=True,
    ).stdout.decode()
    for rel in [p for p in tracked.split("\0") if p] + COPIED:
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, source / rel)
    for rel, text in STUBS.items():
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        (source / rel).write_text(text, encoding="utf-8")
    _git(source, "init", "-q")


def _names(dist):
    with zipfile.ZipFile(next(dist.glob("*.whl"))) as wheel:
        wheel_names = wheel.namelist()
        metadata = wheel.read(next(n for n in wheel_names if n.endswith(".dist-info/METADATA")))
    with tarfile.open(next(dist.glob("*.tar.gz"))) as sdist:
        sdist_names = [name.split("/", 1)[1] for name in sdist.getnames() if "/" in name]
    return {"wheel": wheel_names, "sdist": sdist_names, "metadata": metadata.decode()}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    source = tmp_path_factory.mktemp("source")
    dist = tmp_path_factory.mktemp("dist")
    _isolated_source(source)
    ignored = subprocess.run(
        ["git", "check-ignore", "assets/webapp/app/index.html"], cwd=source, check=False
    )
    assert ignored.returncode == 0
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("`uv` is not on PATH; this test needs it to run `uv build`")
    result = subprocess.run(
        [uv, "build", "--out-dir", str(dist), str(source)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return _names(dist)


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_the_built_webapp_is_inside(built, kind):
    names = built[kind]
    assert "assets/webapp/app/index.html" in names
    assert "assets/webapp/app/assets/x.js" in names


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_the_frontend_source_and_node_modules_are_not_inside(built, kind):
    names = built[kind]
    assert not [n for n in names if n.startswith("frontend/") or "node_modules" in n]


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_the_topic_app_is_still_inside(built, kind):
    names = built[kind]
    for path in TOPIC_APP:
        assert any(n.startswith(path) for n in names), path


def test_the_wheel_carries_the_licence_and_the_notices_as_licence_files(built):
    marker = ".dist-info/licenses/"
    found = {n.split(marker, 1)[1] for n in built["wheel"] if marker in n}
    assert set(LICENCE_FILES) - found == set()


def test_the_sdist_carries_the_licence_and_the_notices(built):
    assert set(LICENCE_FILES) - set(built["sdist"]) == set()


def test_the_metadata_declares_the_licence_as_an_spdx_expression(built):
    lines = built["metadata"].splitlines()
    assert "License-Expression: MIT" in lines
    assert [line for line in lines if line.startswith(("License:", "Classifier: License ::"))] == []
    assert {f"License-File: {f}" for f in LICENCE_FILES} - set(lines) == set()


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_every_schema_and_parameter_spec_is_inside(built, kind):
    schemas = sorted(
        path.relative_to(REPO_ROOT).as_posix()
        for suffix in ("*.schema.json", "*.params.json")
        for path in (REPO_ROOT / "assets" / "schemas").rglob(suffix)
    )
    assert "assets/schemas/corpus/ledger.schema.json" in schemas
    assert "assets/schemas/refusal.schema.json" in schemas
    assert "assets/schemas/draft/gate.params.json" in schemas
    assert set(schemas) - set(built[kind]) == set()
