import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, fake

BASH = shutil.which("bash")
SCRIPT = REPO_ROOT / ".claude" / "skills" / "demo-recorder" / "scripts" / "install_tools.sh"

pytestmark = pytest.mark.skipif(
    BASH is None or sys.platform == "win32", reason="a bash script for Ubuntu"
)

TOOLS = ("asciinema", "ffmpeg", "agg", "svg-term")


def everything(tmp_path, asciinema="asciinema 2.4.0"):
    bin_dir, home = tmp_path / "bin", tmp_path / "home"
    for d in (bin_dir, home):
        d.mkdir(parents=True)
    for name in ("ffmpeg", "agg", "svg-term", "node", "npm"):
        fake(bin_dir, name, "exit 0")
    fake(bin_dir, "asciinema", f'echo "{asciinema}"')
    return bin_dir, home


def check(path, home, **env):
    return subprocess.run(
        [BASH, str(SCRIPT), "--check"],
        env={"PATH": str(path), "HOME": str(home), **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_everything_present_passes_and_names_each_tool(tmp_path):
    bin_dir, home = everything(tmp_path)
    result = check(bin_dir, home)
    assert result.returncode == 0, result.stdout + result.stderr
    for name in (*TOOLS, "node/npm"):
        assert f"{name}: " in result.stdout, name
    assert "missing" not in result.stdout


def test_nothing_present_names_every_tool_and_installs_nothing(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "home").mkdir()
    result = check(tmp_path / "bin", tmp_path / "home")
    assert result.returncode == 1
    for name in (*TOOLS, "node/npm"):
        assert f"{name}: missing" in result.stdout, name
    assert list((tmp_path / "home").iterdir()) == []


def test_asciinema_3_is_not_enough(tmp_path):
    bin_dir, home = everything(tmp_path, asciinema="asciinema 3.0.0")
    result = check(bin_dir, home)
    assert result.returncode == 1
    assert "asciinema: missing, or not 2.x (asciinema 3.0.0)" in result.stdout
