import hashlib
import re
import shutil
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT

BASH = shutil.which("bash")
SCRIPT = (REPO_ROOT / "scripts" / "install_full_pipeline.sh").read_text(encoding="utf-8")
NVMRC = (REPO_ROOT / "frontend" / ".nvmrc").read_text(encoding="utf-8").strip()

pytestmark = pytest.mark.skipif(
    BASH is None or sys.platform == "win32",
    reason="runs the POSIX install script's functions in bash",
)

FAKE_NVM = """\
nvm() {
    echo "$*" >> "$NVM_DIR/nvm-calls"
    if [ "$1" = use ] && [ -d "$NVM_DIR/node-bin" ]; then PATH="$NVM_DIR/node-bin:$PATH"; fi
}
"""

FAKE_INSTALLER = """\
echo "PROFILE=$PROFILE" > "$NVM_DIR/installer-ran"
cat > "$NVM_DIR/nvm.sh" <<'NVM'
{nvm}NVM
"""


def _function(name: str) -> str:
    return re.search(rf"{name}\(\) \{{.*?\n\}}\n", SCRIPT, re.S).group(0)


def _pin(name: str) -> str:
    return re.search(rf'^{name}="([^"]+)"$', SCRIPT, re.M).group(1)


def _stub(bin_dir, name: str, body: str) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)


class Host:
    def __init__(self, tmp_path, system="Linux"):
        self.tmp = tmp_path
        self.nvm_dir = tmp_path / "nvm"
        self.repo = tmp_path / "repo"
        (self.repo / "frontend").mkdir(parents=True)
        shutil.copy(REPO_ROOT / "frontend" / ".nvmrc", self.repo / "frontend" / ".nvmrc")
        _stub(tmp_path / "bin", "uname", f"echo {system}")
        self.installer = tmp_path / "served-install.sh"
        self.installer.write_text(FAKE_INSTALLER.format(nvm=FAKE_NVM), encoding="utf-8")
        self.sha = hashlib.sha256(self.installer.read_bytes()).hexdigest()
        _stub(
            tmp_path / "bin", "curl", f'echo "$4" >> "{tmp_path}/urls"; cp "{self.installer}" "$3"'
        )

    def nvm_present(self):
        self.nvm_dir.mkdir()
        (self.nvm_dir / "nvm.sh").write_text(FAKE_NVM, encoding="utf-8")

    def npm_after_nvm_use(self, directory="node-bin"):
        _stub(self.nvm_dir / directory, "npm", f'echo "$PWD: $*" >> "{self.tmp}/npm-calls"')

    def run(self, *, sha=None, nvm_sh_sha=None):
        fake_nvm_sha = hashlib.sha256(FAKE_NVM.encode()).hexdigest()
        snippet = (
            f'NVM_VERSION="{_pin("NVM_VERSION")}"\n'
            f'NVM_INSTALL_SHA256="{sha or self.sha}"\n'
            f'NVM_SH_SHA256="{nvm_sh_sha or fake_nvm_sha}"\n'
            + _function("sha256_of")
            + _function("install_nvm")
            + _function("install_frontend_deps")
            + "install_frontend_deps"
        )
        env = {
            "PATH": f"{self.tmp / 'bin'}:/usr/bin:/bin",
            "HOME": str(self.tmp),
            "NVM_DIR": str(self.nvm_dir),
            "PROFILE": "/dev/null",
            "REPO_ROOT": str(self.repo),
        }
        return subprocess.run(
            [BASH, "-c", snippet], env=env, capture_output=True, text=True, check=False
        )

    def nvm_calls(self):
        path = self.nvm_dir / "nvm-calls"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def npm_calls(self):
        path = self.tmp / "npm-calls"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


class TestThePins:
    def test_nvm_is_pinned_to_a_release_and_its_installer_to_a_checksum(self):
        assert re.fullmatch(r"\d+\.\d+\.\d+", _pin("NVM_VERSION"))
        assert re.fullmatch(r"[0-9a-f]{64}", _pin("NVM_INSTALL_SHA256"))
        assert re.fullmatch(r"[0-9a-f]{64}", _pin("NVM_SH_SHA256"))

    def test_the_node_tarball_is_gone(self):
        for name in ("NODE_VERSION", "NODE_SHA256_X64", "NODE_SHA256_ARM64", "NODE_PREFIX"):
            assert name not in SCRIPT


class TestNodeComesFromNvm:
    @pytest.mark.parametrize("system", ["Linux", "Darwin"])
    def test_an_installed_nvm_is_used_without_a_download(self, tmp_path, system):
        host = Host(tmp_path, system)
        host.nvm_present()
        host.npm_after_nvm_use()
        result = host.run()
        assert result.returncode == 0, result.stderr
        assert not (tmp_path / "urls").exists()
        assert host.nvm_calls() == [f"install {NVMRC}", f"alias default {NVMRC}", f"use {NVMRC}"]

    def test_an_nvm_sh_that_is_not_the_pinned_one_is_never_sourced(self, tmp_path):
        host = Host(tmp_path)
        host.npm_after_nvm_use()
        result = host.run(nvm_sh_sha="0" * 64)
        assert result.returncode == 1
        assert "nvm.sh checksum mismatch" in result.stderr
        assert (host.nvm_dir / "installer-ran").exists()
        assert host.nvm_calls() == []
        assert host.npm_calls() == []

    def test_the_major_is_the_one_nvmrc_names(self, tmp_path):
        host = Host(tmp_path)
        host.nvm_present()
        host.npm_after_nvm_use()
        (host.repo / "frontend" / ".nvmrc").write_text("31\n", encoding="utf-8")
        assert host.run().returncode == 0
        assert host.nvm_calls()[0] == "install 31"

    def test_a_missing_nvm_is_fetched_from_the_pin_verified_and_installed(self, tmp_path):
        host = Host(tmp_path)
        host.npm_after_nvm_use()
        result = host.run()
        assert result.returncode == 0, result.stderr
        assert (tmp_path / "urls").read_text(encoding="utf-8").splitlines() == [
            f"https://raw.githubusercontent.com/nvm-sh/nvm/v{_pin('NVM_VERSION')}/install.sh"
        ]
        assert (host.nvm_dir / "installer-ran").read_text(encoding="utf-8") == (
            "PROFILE=/dev/null\n"
        )
        assert host.nvm_calls() == [f"install {NVMRC}", f"alias default {NVMRC}", f"use {NVMRC}"]

    def test_a_checksum_mismatch_runs_nothing(self, tmp_path):
        host = Host(tmp_path)
        result = host.run(sha="0" * 64)
        assert result.returncode == 1
        assert "checksum mismatch" in result.stderr
        assert not (host.nvm_dir / "installer-ran").exists()
        assert host.nvm_calls() == []
        assert host.npm_calls() == []

    def test_a_failed_download_fails_the_stage(self, tmp_path):
        host = Host(tmp_path)
        _stub(tmp_path / "bin", "curl", "exit 22")
        result = host.run()
        assert result.returncode == 1
        assert "could not download" in result.stderr
        assert host.nvm_calls() == []

    def test_a_failing_nvm_fails_the_stage(self, tmp_path):
        host = Host(tmp_path)
        host.nvm_present()
        host.npm_after_nvm_use()
        (host.nvm_dir / "nvm.sh").write_text("nvm() { return 3; }\n", encoding="utf-8")
        assert host.run().returncode != 0
        assert host.npm_calls() == []

    def test_a_host_nvm_does_not_run_on_is_told_the_major_and_skipped(self, tmp_path):
        host = Host(tmp_path, "MINGW64_NT-10.0")
        _stub(tmp_path / "bin", "npm", f'echo "$PWD: $*" >> "{tmp_path}/npm-calls"')
        result = host.run()
        assert result.returncode == 0
        assert "MINGW64_NT-10.0" in result.stderr
        assert f"Node {NVMRC}" in result.stderr
        assert not (tmp_path / "urls").exists()
        assert host.npm_calls() == [f"{host.repo}: --prefix frontend ci --ignore-scripts"]
        assert "nvm.sh" not in result.stdout


class TestTheNodePackagesAreInstalled:
    def test_only_the_frontend_manifest_is_installed_with_nvms_node_and_the_shell_is_named(
        self, tmp_path
    ):
        host = Host(tmp_path)
        host.nvm_present()
        host.npm_after_nvm_use()
        result = host.run()
        assert result.returncode == 0, result.stderr
        assert host.npm_calls() == [f"{host.repo}: --prefix frontend ci --ignore-scripts"]
        assert "open a new shell" in result.stdout
        assert f'source "{host.nvm_dir}/nvm.sh"' in result.stdout

    def test_a_failing_npm_fails_the_stage(self, tmp_path):
        host = Host(tmp_path)
        host.nvm_present()
        _stub(host.nvm_dir / "node-bin", "npm", "exit 7")
        assert host.run().returncode != 0

    def test_without_npm_after_nvm_the_stage_says_so_and_fails(self, tmp_path):
        host = Host(tmp_path)
        host.nvm_present()
        result = host.run()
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
