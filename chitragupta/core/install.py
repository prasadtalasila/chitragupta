"""`chitragupta install os-deps|gpu-torch`: reach the two
`scripts/install_full_pipeline.sh` stages a `pip install` cannot do
itself, without a second install path (DEVELOPER-AGENTS.md).

`python-deps`, `dev-deps` and `all` are refused by name: they are
repo-shaped (`uv sync` on a checkout's lock), and running something
else under their name would be worse. `os-deps` is Debian/Ubuntu and
bash only, and says so. `enrich` is `pip install` of this package's own
extra pinned to the running version (`docker/Dockerfile.claude` ships
without the torch-heavy extra). `gpu-torch` targets the running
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

# Never spelled inline; see _enrich_command.
EXTRA = "enrich"

# Each refused stage, with the pip equivalent named in its refusal.
REFUSED = {
    "python-deps": "chitragupta install enrich",
    "dev-deps": "pip install 'chitragupta-cli[dev]'",
    "all": "'chitragupta install enrich', plus 'chitragupta install "
    "os-deps' separately -- 'all' means something different here",
}

STAGES = ("os-deps", "gpu-torch", "enrich", *REFUSED)


# The checkout's route to the enrich stack, where `install enrich` refuses.
CHECKOUT_ENRICH = "bash scripts/install_full_pipeline.sh python-deps"


class InstallRefused(Refusal):
    """A stage that cannot run here; no child was started."""


class InstallPlan(TypedDict):
    stage: str
    command: list[str]


class InstallStarting(InstallPlan):
    kind: Literal["install_starting"]


class InstallPayload(InstallPlan):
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
    enrich` refuses in a checkout (see `_enrich_command`), where the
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


def _enrich_command() -> list[str]:
    """`pip install 'chitragupta-cli[enrich]=='<what is running>`.

    Pinned, because an unpinned install of the same package may upgrade
    it mid-command. Refused outside an installed distribution, where the
    install script's `python-deps` stage is the equivalent.
    """
    try:
        version = importlib.metadata.version("chitragupta-cli")
    except importlib.metadata.PackageNotFoundError:
        raise InstallRefused(
            "enrich needs chitragupta-cli installed as a package. In a git "
            f"checkout the equivalent is: {CHECKOUT_ENRICH}"
        ) from None
    # Square brackets are a glob in zsh, so cli/install.py shlex-quotes the
    # echo. argv stays unquoted: pip gets it directly.
    return [sys.executable, "-m", "pip", "install", f"chitragupta-cli[{EXTRA}]=={version}"]


def _gpu_torch_command() -> list[str]:
    bash = programs.resolve_program("bash")
    if not bash:
        raise InstallRefused(
            "gpu-torch needs bash. Reinstall by hand from https://pytorch.org/get-started/locally/."
        )
    return [bash, str(SCRIPT), "gpu-torch"]


def plan_install(stage: str) -> list[str]:
    """The child's argv. Raises `InstallRefused` before any child starts."""
    if stage in REFUSED:
        raise InstallRefused(
            f"'{stage}' is not reachable from an installed package -- "
            f"the pip equivalent is: {REFUSED[stage]}"
        )
    if stage == "os-deps":
        return _os_deps_command()
    if stage == "enrich":
        return _enrich_command()
    return _gpu_torch_command()


def build_install(stage: str, *, on_event: OnEvent = ignore) -> InstallPayload:
    """`install_starting` is emitted before the child starts. The child
    inherits this process's streams: its output is never captured."""
    guard.refuse_always("install")
    command = plan_install(stage)
    with events.sink(on_event):
        events.emit(InstallStarting(kind="install_starting", stage=stage, command=command))
    if stage != "gpu-torch":
        returncode = subprocess.run(command, check=False).returncode
    else:
        # Not .resolve(): a venv's bin/python is a symlink out of the venv (#369).
        env = {**os.environ, "CHITRAGUPTA_PYTHON": sys.executable}
        returncode = subprocess.run(command, check=False, env=env).returncode
    return InstallPayload(stage=stage, command=command, returncode=returncode)


def install_verdict(payload: InstallPayload) -> int:
    return payload["returncode"]
