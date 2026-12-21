"""`chitragupta install os-deps|enrich|images`: one command per optional
feature, reaching `scripts/install_full_pipeline.sh` where a `pip
install` cannot do the step itself, without a second install path
(DEVELOPER-AGENTS.md).

`python-deps`, `dev-deps` and `all` are refused by name: they are
repo-shaped (`uv sync` on a checkout's lock), and running something
else under their name would be worse. `gpu-torch` is refused by name
too: `enrich` and `images` run it as their last step. `os-deps` is
Debian/Ubuntu and bash only, and says so. `enrich` and `images` are
`pip install` of this package's own extra pinned to the running
version, then the script's `gpu-torch` stage, which targets the running
interpreter via `CHITRAGUPTA_PYTHON`; a `CHITRAGUPTA_PIP` beside it
named nothing on Windows (#985).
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
# Not imported from chitragupta.core.config, as in init.py: config raises
# without a config.toml.
SOURCE_ROOT = PACKAGE_ROOT.parent
SCRIPT = SOURCE_ROOT / "scripts" / "install_full_pipeline.sh"

EXTRAS = ("enrich", "images")

# Each refused stage, with the command named in its refusal.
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
    "images": "uv sync --inexact --extra images",
}

PYTORCH_URL = "https://pytorch.org/get-started/locally/"


class InstallRefused(Refusal):
    """A stage that cannot run here; no child was started."""


class InstallStarting(TypedDict):
    kind: Literal["install_starting"]
    stage: str
    command: list[str]


class InstallPayload(TypedDict):
    stage: str
    commands: list[list[str]]
    returncode: int


def remedy(stage: str) -> str:
    """The command a message should tell its reader to run, quoted.

    One spelling for both project shapes (#1022): an `init` project has
    no `scripts/`.
    """
    if stage not in STAGES or stage in REFUSED:
        raise ValueError(f"{stage!r} is not a stage chitragupta install runs")
    return f"`chitragupta install {stage}`"


def enrich_remedy() -> str:
    """How to get the enrich stack, for whichever project shape the
    reader is in. The one install `remedy` cannot spell alone: `install
    enrich` refuses in a checkout (see `_extra_command`), where the
    install script is the command, and a `chitragupta init` project has
    no `scripts/`."""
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
    """`pip install 'chitragupta-cli[<extra>]=='<what is running>`.

    Pinned, because an unpinned install of the same package may upgrade
    it mid-command. Refused outside an installed distribution, where
    `CHECKOUT_EXTRA` names the equivalent.
    """
    try:
        version = importlib.metadata.version("chitragupta-cli")
    except importlib.metadata.PackageNotFoundError:
        raise InstallRefused(
            f"{extra} needs chitragupta-cli installed as a package. In a git "
            f"checkout the equivalent is: {CHECKOUT_EXTRA[extra]}"
        ) from None
    # Square brackets are a glob in zsh, so cli/install.py shlex-quotes the
    # echo. argv stays unquoted: pip gets it directly.
    return [sys.executable, "-m", "pip", "install", f"chitragupta-cli[{extra}]=={version}"]


def _gpu_steps() -> list[list[str]]:
    bash = programs.resolve_program("bash")
    if not bash:
        events.note(
            "Skipped matching torch to the GPU driver: that step needs bash. "
            f"If torch cannot see your GPU, reinstall it from {PYTORCH_URL}"
        )
        return []
    return [[bash, str(SCRIPT), "gpu-torch"]]


def plan_install(stage: str) -> list[list[str]]:
    """Each step's argv, in order. Raises `InstallRefused` before any
    child starts."""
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
        return [_os_deps_command()]
    return [_extra_command(stage), *_gpu_steps()]


def build_install(stage: str, *, on_event: OnEvent = ignore) -> InstallPayload:
    """Each step's `install_starting` is emitted before it starts, and the
    first step to fail ends the run. A child inherits this process's
    streams: its output is never captured."""
    guard.refuse_always("install")
    commands: list[list[str]] = []
    returncode = 0
    with events.sink(on_event):
        steps = plan_install(stage)
        for command in steps:
            step = "gpu-torch" if command[-1] == "gpu-torch" else stage
            events.emit(InstallStarting(kind="install_starting", stage=step, command=command))
            commands.append(command)
            returncode = _run(step, command)
            if returncode:
                break
    return InstallPayload(stage=stage, commands=commands, returncode=returncode)


def _run(step: str, command: list[str]) -> int:
    if step != "gpu-torch":
        return subprocess.run(command, check=False).returncode
    # Not .resolve(): a venv's bin/python is a symlink out of the venv (#369).
    env = {**os.environ, "CHITRAGUPTA_PYTHON": sys.executable}
    return subprocess.run(command, check=False, env=env).returncode


def install_verdict(payload: InstallPayload) -> int:
    return payload["returncode"]
