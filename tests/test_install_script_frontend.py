import hashlib
import re
import shutil
import subprocess
import sys
import tarfile

import pytest

from tests.conftest import REPO_ROOT

BASH = shutil.which("bash")
SCRIPT = (REPO_ROOT / "scripts" / "install_full_pipeline.sh").read_text(encoding="utf-8")
NVMRC = (REPO_ROOT / "frontend" / ".nvmrc").read_text(encoding="utf-8").strip()

pytestmark = pytest.mark.skipif(
    BASH is None or sys.platform == "win32",
    reason="runs the POSIX install script's functions in bash",
)


def _function(name: str) -> str:
    return re.search(rf"{name}\(\) \{{.*?\n\}}\n", SCRIPT, re.S).group(0)


def _pin(name: str) -> str:
    return re.search(rf'^{name}="([^"]+)"$', SCRIPT, re.M).group(1)


def _stub(bin_dir, name: str, body: str) -> None:
    bin_dir.mkdir(exist_ok=True)
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)


def _node_archive(tmp_path, version: str) -> tuple[str, str]:
    top = tmp_path / "pack" / f"node-v{version}-linux-x64"
    for part in ("bin", "include", "lib", "share"):
        (top / part).mkdir(parents=True)
    (top / "README.md").write_text("not installed\n", encoding="utf-8")
    _stub(top / "bin", "node", f"echo v{version}")
    archive = tmp_path / "node.tar.xz"
    with tarfile.open(archive, "w:xz") as tar:
        tar.add(top, arcname=top.name)
    return str(archive), hashlib.sha256(archive.read_bytes()).hexdigest()


class TestNodeIsInstalled:
    VERSION = _pin("NODE_VERSION")

    def _run(self, tmp_path, *, sha: str = "0" * 64, extra: str = ""):
        prefix = tmp_path / "prefix"
        prefix.mkdir(exist_ok=True)
        snippet = (
            f'NODE_VERSION="{self.VERSION}"\nNODE_SHA256_X64="{sha}"\nNODE_SHA256_ARM64="{sha}"\n'
            + _function("sudo_if_needed")
            + _function("install_node")
            + extra
            + "install_node"
        )
        env = {"PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin", "NODE_PREFIX": str(prefix)}
        return subprocess.run(
            [BASH, "-c", snippet], env=env, capture_output=True, text=True, check=False
        )

    def _linux_x64(self, tmp_path):
        _stub(tmp_path / "bin", "uname", 'case "$1" in -m) echo x86_64 ;; *) echo Linux ;; esac')

    def test_the_pin_is_the_major_version_nvmrc_names(self):
        assert self.VERSION.split(".")[0] == NVMRC

    def test_a_node_of_the_pinned_major_is_left_alone(self, tmp_path):
        _stub(tmp_path / "bin", "node", f"echo v{NVMRC}.0.1")
        _stub(tmp_path / "bin", "curl", "exit 99")
        result = self._run(tmp_path)
        assert result.returncode == 0
        assert f"node already installed: v{NVMRC}.0.1" in result.stdout

    def test_a_verified_archive_is_unpacked_into_the_prefix(self, tmp_path):
        archive, sha = _node_archive(tmp_path, self.VERSION)
        self._linux_x64(tmp_path)
        _stub(tmp_path / "bin", "curl", f'echo "$4" > "{tmp_path}/url"; cp "{archive}" "$3"')
        result = self._run(tmp_path, sha=sha)
        assert result.returncode == 0, result.stderr
        assert f"node installed: v{self.VERSION}" in result.stdout
        assert (tmp_path / "prefix" / "bin" / "node").exists()
        assert not (tmp_path / "prefix" / "README.md").exists()
        url = (tmp_path / "url").read_text(encoding="utf-8").strip()
        assert url == (
            f"https://nodejs.org/dist/v{self.VERSION}/node-v{self.VERSION}-linux-x64.tar.xz"
        )

    def test_an_older_node_on_path_is_replaced_and_the_path_order_is_named(self, tmp_path):
        archive, sha = _node_archive(tmp_path, self.VERSION)
        self._linux_x64(tmp_path)
        _stub(tmp_path / "bin", "node", "echo v20.1.0")
        _stub(tmp_path / "bin", "curl", f'cp "{archive}" "$3"')
        result = self._run(tmp_path, sha=sha)
        assert result.returncode == 0
        assert (tmp_path / "prefix" / "bin" / "node").exists()
        assert f"{tmp_path / 'prefix' / 'bin'} ahead of" in result.stderr

    def test_a_checksum_mismatch_refuses_and_unpacks_nothing(self, tmp_path):
        archive, _ = _node_archive(tmp_path, self.VERSION)
        self._linux_x64(tmp_path)
        _stub(tmp_path / "bin", "curl", f'cp "{archive}" "$3"')
        result = self._run(tmp_path, sha="0" * 64)
        assert result.returncode == 1
        assert "checksum mismatch" in result.stderr
        assert not (tmp_path / "prefix" / "bin").exists()

    def test_a_failed_download_warns_and_does_not_fail_the_stage(self, tmp_path):
        self._linux_x64(tmp_path)
        _stub(tmp_path / "bin", "curl", "exit 22")
        result = self._run(tmp_path)
        assert result.returncode == 0
        assert "could not download" in result.stderr

    def test_a_host_that_is_not_linux_is_told_and_skipped(self, tmp_path):
        _stub(tmp_path / "bin", "uname", "echo Darwin")
        _stub(tmp_path / "bin", "curl", "exit 99")
        result = self._run(tmp_path)
        assert result.returncode == 0
        assert "Darwin" in result.stderr

    def test_an_unwritable_prefix_without_root_or_sudo_is_told_and_skipped(self, tmp_path):
        archive, sha = _node_archive(tmp_path, self.VERSION)
        self._linux_x64(tmp_path)
        _stub(tmp_path / "bin", "curl", f'cp "{archive}" "$3"')
        _stub(tmp_path / "bin", "id", "echo 1000")
        (tmp_path / "prefix").mkdir()
        (tmp_path / "prefix").chmod(0o555)
        hide_sudo = 'command() { if [ "$2" = sudo ]; then return 1; fi; builtin command "$@"; }\n'
        try:
            result = self._run(tmp_path, sha=sha, extra=hide_sudo)
        finally:
            (tmp_path / "prefix").chmod(0o755)
        assert result.returncode == 0
        assert "NODE_PREFIX" in result.stderr
        assert not (tmp_path / "prefix" / "bin").exists()


class TestTheNodePackagesAreInstalled:
    def _run(self, tmp_path):
        snippet = (
            "install_node() { echo node-checked; }\n"
            + _function("install_frontend_deps")
            + "install_frontend_deps"
        )
        env = {"PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin", "REPO_ROOT": str(tmp_path)}
        return subprocess.run(
            [BASH, "-c", snippet], env=env, capture_output=True, text=True, check=False
        )

    def test_both_manifests_are_installed_from_their_lock_files_without_scripts(self, tmp_path):
        _stub(tmp_path / "bin", "npm", f'echo "$PWD: $*" >> "{tmp_path}/npm-calls"')
        result = self._run(tmp_path)
        assert result.returncode == 0
        assert "node-checked" in result.stdout
        assert (tmp_path / "npm-calls").read_text(encoding="utf-8").splitlines() == [
            f"{tmp_path}: ci --ignore-scripts",
            f"{tmp_path}: --prefix frontend ci --ignore-scripts",
        ]

    def test_a_failing_npm_fails_the_stage(self, tmp_path):
        _stub(tmp_path / "bin", "npm", "exit 7")
        assert self._run(tmp_path).returncode != 0

    def test_without_npm_the_stage_says_so_and_fails(self, tmp_path):
        (tmp_path / "bin").mkdir()
        result = self._run(tmp_path)
        assert result.returncode == 1
        assert "npm" in result.stderr


class TestTheStageIsReachable:
    def test_the_dispatcher_runs_it_and_names_it_when_a_stage_is_unknown(self):
        assert "        frontend-deps) install_frontend_deps ;;" in SCRIPT
        expected = re.search(r'"Expected one of: ([^"]+)"', SCRIPT).group(1)
        assert "frontend-deps" in expected.split(", ")

    def test_dev_deps_does_not_run_it(self):
        start = SCRIPT.index("install_dev_deps() {")
        assert "install_frontend_deps" not in SCRIPT[start : SCRIPT.index("\n}\n", start)]
