import json
import os
import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, run_python

PROBE = """
import json
from pathlib import Path

import chitragupta
from chitragupta import config
from chitragupta.core import hook_launchers, init, install

root = Path(chitragupta.__file__).resolve().parent.parent


def rel(path):
    return None if path is None else Path(path).resolve().relative_to(root).as_posix()


print(json.dumps({
    "root": str(root),
    "shipped": rel(config.shipped("assets", "csl")),
    "beside_the_package": rel(config.discover_project_root(cwd=Path.cwd(), environ={})),
    "project_root": rel(config.PROJECT_ROOT),
    "init_source_root": rel(init.SOURCE_ROOT),
    "install_script": rel(install.SCRIPT),
    "hook_launchers_root": rel(hook_launchers._project_root()),
}))
"""

EXPECTED = {
    "shipped": "assets/csl",
    "beside_the_package": ".",
    "project_root": ".",
    "init_source_root": ".",
    "install_script": "scripts/install_full_pipeline.sh",
    "hook_launchers_root": ".",
}

BUILD = "uv build --wheel"


def _probe(cwd, pythonpath, config_path=None):
    env = {k: v for k, v in os.environ.items() if k not in ("CHITRAGUPTA_PROJECT", "CONFIG_PATH")}
    env["PYTHONPATH"] = str(pythonpath)
    if config_path:
        env["CONFIG_PATH"] = str(config_path)
    result = run_python("-c", PROBE, cwd=cwd, env=env)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _uv(*args):
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail(f"`uv` is not on PATH; this test needs it to run `{BUILD}`")
    result = subprocess.run([uv, *args], capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        pytest.fail(f"`uv {' '.join(args)}` failed; run `{BUILD}` by hand:\n{result.stderr}")


@pytest.fixture(scope="session")
def installed_wheel(tmp_path_factory):
    dist = tmp_path_factory.mktemp("dist")
    target = tmp_path_factory.mktemp("site")
    _uv("build", "--wheel", "--out-dir", str(dist), str(REPO_ROOT))
    wheels = sorted(dist.glob("*.whl"))
    _uv(
        "pip",
        "install",
        "--no-deps",
        "--python",
        sys.executable,
        "--target",
        str(target),
        *map(str, wheels),
    )
    return target


def test_the_paths_resolve_beside_the_package_in_a_checkout(tmp_path):
    found = _probe(tmp_path, REPO_ROOT)
    assert found.pop("root") == str(REPO_ROOT)
    assert found == EXPECTED


def test_the_paths_resolve_beside_the_package_in_an_installed_wheel(installed_wheel, tmp_path):
    shutil.copyfile(REPO_ROOT / "config.toml.example", installed_wheel / "config.toml")
    found = _probe(tmp_path, installed_wheel)
    assert found.pop("root") == str(installed_wheel.resolve())
    assert found == EXPECTED


def test_an_installed_wheel_with_no_project_falls_back_to_beside_the_package(
    installed_wheel, tmp_path
):
    (installed_wheel / "config.toml").unlink(missing_ok=True)
    found = _probe(tmp_path, installed_wheel, REPO_ROOT / "config.toml.example")
    assert found.pop("root") == str(installed_wheel.resolve())
    assert found == {**EXPECTED, "beside_the_package": None}
