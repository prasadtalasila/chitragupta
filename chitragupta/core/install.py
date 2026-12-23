"""`chitragupta install os-deps|enrich|images`: one command per optional feature.

It reaches `scripts/install_full_pipeline.sh` rather than being a second install path. Repo-shaped
stages are refused by name, never replaced by something else under that name.
"""

import importlib.metadata
import os
import subprocess
import sys
from pathlib import Path
from typing import Literal, TypedDict

import chitragupta
from chitragupta.core import events, programs
from chitragupta.core.events import OnEvent, ignore
from chitragupta.core.policy import guard
from chitragupta.core.refusals import Refusal

PACKAGE_ROOT = Path(chitragupta.__file__).resolve().parent
# Not imported from config, which raises without a config.toml.
SOURCE_ROOT = PACKAGE_ROOT.parent
SCRIPT = SOURCE_ROOT / "scripts" / "install_full_pipeline.sh"

EXTRAS = ("enrich", "images")

REFUSED = {
    "python-deps": "chitragupta install enrich",
    "dev-deps": "pip install 'chitragupta-cli[dev]'",
    "all": "'chitragupta install enrich', plus 'chitragupta install "
    "os-deps' separately -- 'all' means something different here",
    "gpu-torch": "chitragupta install enrich",
}

STAGES = ("os-deps", *EXTRAS, *REFUSED)


# The checkout's route to each extra, where `install <extra>` refuses.
CHECKOUT_ENRICH = "bash scripts/install_full_pipeline.sh python-deps"
CHECKOUT_EXTRA = {
    "enrich": CHECKOUT_ENRICH,
    "images": 'VIRTUAL_ENV="$PWD/.venv-full" uv sync --active --inexact --locked --extra images',
}

PYTORCH_URL = "https://pytorch.org/get-started/locally/"


class InstallRefused(Refusal):
    """No child was started."""


class InstallStarting(TypedDict):
    kind: Literal["install_starting"]
    stage: str
    command: list[str]


class InstallPayload(TypedDict):
    stage: str
    commands: list[list[str]]
    returncode: int


def remedy(stage: str) -> str:
    """One spelling for both project shapes: an `init` project has no `scripts/`."""
    if stage not in STAGES or stage in REFUSED:
        raise ValueError(f"{stage!r} is not a stage chitragupta install runs")
    return f"`chitragupta install {stage}`"


def enrich_remedy() -> str:
    """`install enrich` refuses in a checkout, where the install script is the command; an `init`
    project has no `scripts/`.
    """
    return f"in a git checkout, `{CHECKOUT_ENRICH}`; in an installed project, {remedy('enrich')}"


def _os_deps_command() -> list[str]:
    bash = programs.resolve_program("bash")
    if not (programs.resolve_program("apt-get") and bash):
        raise InstallRefused(
            "os-deps is Debian/Ubuntu and bash only. Install by hand: TeX Live, "
            "Pandoc, poppler-utils, git/curl/unzip, libgl1/libglib2.0, ripgrep (for "
            "OpenCode in the webapp) -- and make "
            "sure the name `python` resolves, which is what the hooks launch."
        )
    return [bash, str(SCRIPT), "os-deps"]


def _extra_command(extra: str) -> list[str]:
    """Pinned, because an unpinned install of the same package may upgrade it mid-command. Refused
    outside an installed distribution.
    """
    try:
        version = importlib.metadata.version("chitragupta-cli")
    except importlib.metadata.PackageNotFoundError:
        raise InstallRefused(
            f"{extra} needs chitragupta-cli installed as a package. In a git "
            f"checkout the equivalent is: {CHECKOUT_EXTRA[extra]}"
        ) from None
    # argv stays unquoted: pip gets it directly. cli/install.py quotes the echo.
    return [sys.executable, "-m", "pip", "install", f"chitragupta-cli[{extra}]=={version}"]


def _first_step(stage: str) -> list[str]:
    """Raises `InstallRefused` before any child starts."""
    if stage == "gpu-torch":
        raise InstallRefused(
            f"'gpu-torch' is now part of {REFUSED[stage]} (and chitragupta install images)"
        )
    if stage in REFUSED:
        raise InstallRefused(
            f"'{stage}' is not reachable from an installed package -- "
            f"the pip equivalent is: {REFUSED[stage]}"
        )
    if stage == "os-deps":
        return _os_deps_command()
    return _extra_command(stage)


def build_install(stage: str, *, on_event: OnEvent = ignore) -> InstallPayload:
    """An extra's GPU step runs only after pip succeeded. A child inherits this process's streams:
    its output is never captured.
    """
    guard.refuse_always("install")
    with events.sink(on_event):
        command = _first_step(stage)
        events.emit(InstallStarting(kind="install_starting", stage=stage, command=command))
        returncode = subprocess.run(command, check=False).returncode
        commands = [command]
        # On Windows, bash is often WSL's launcher, which cannot open this script's Windows path.
        bash = programs.resolve_program("bash")
        gpu_step = stage in EXTRAS and bool(bash) and sys.platform != "win32"
        if stage in EXTRAS and not returncode and not gpu_step:
            events.note(
                "Skipped matching torch to the GPU driver: that step needs bash on "
                f"Linux or macOS. If torch cannot see your GPU, reinstall it from {PYTORCH_URL}"
            )
        if gpu_step and not returncode:
            gpu = [bash, str(SCRIPT), "gpu-torch"]
            events.emit(InstallStarting(kind="install_starting", stage="gpu-torch", command=gpu))
            # Not .resolve(): a venv's bin/python is a symlink out of the venv.
            env = {**os.environ, "CHITRAGUPTA_PYTHON": sys.executable}
            returncode = subprocess.run(gpu, check=False, env=env).returncode
            commands.append(gpu)
    return InstallPayload(stage=stage, commands=commands, returncode=returncode)


def install_verdict(payload: InstallPayload) -> int:
    return payload["returncode"]
