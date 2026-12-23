"""The import probe `hook_launchers` runs on each bare Python launcher. Imports no `chitragupta`
module but `programs`, so it works without a `config.toml`.
"""

import inspect
import os
import subprocess
import textwrap
from pathlib import Path, PurePath

from chitragupta.core import programs

# A cold venv on a network filesystem must not be misreported as unable to import.
IMPORT_PROBE_TIMEOUT = 5.0


def is_bare_command(program: str) -> bool:
    """The probe *executes* the program, and the settings file naming it was found by walking cwd's
    ancestors, so a planted file could name its own binary. Only bare names, resolved against PATH,
    are probed. Separators are checked as characters, so a Windows path is caught on POSIX too.
    """
    # On Windows `shutil.which` and `CreateProcess` search cwd first, so `programs` resolves it.
    return not any(sep in program for sep in ("/", "\\", ":"))


def is_python_interpreter(program: str) -> bool:
    """`-c "import chitragupta"` against `bash` or `node` would be a false fault. Matched on the
    basename; anything unrecognised is not probed.
    """
    stem = PurePath(program).name.lower()
    stem = stem[: -len(".exe")] if stem.endswith(".exe") else stem
    return stem.split("-")[0].rstrip("0123456789.") in ("python", "py", "pypy")


def probe_env(settings_path: Path) -> dict | None:
    """Safe-path unless this is a checkout: `-c` puts cwd first on `sys.path`, where a scaffolded
    project may hold a stray `chitragupta/`.
    """
    root = Path(settings_path).resolve().parent.parent
    if Path(__file__).resolve().is_relative_to(root):
        return None
    return {**os.environ, "PYTHONSAFEPATH": "1"}


def import_fault(program: str, env: dict | None = None) -> str | None:
    """An unresolved or unspawnable program is left to `hook_launchers`' PATH check, so nothing is
    reported twice.
    """
    # The absolute path: `CreateProcess` would search cwd again.
    resolved = programs.resolve_program(program)
    if resolved is None:
        return None
    try:
        result = subprocess.run(
            [resolved, "-c", "import chitragupta"],
            capture_output=True,
            timeout=IMPORT_PROBE_TIMEOUT,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return (  # pragma: no cover-windows
            f"`{program}` did not respond within {IMPORT_PROBE_TIMEOUT:.0f}s "
            "probing whether it can import chitragupta -- treated as a fault, "
            "not as clean."
        )
    except OSError:
        return None
    if result.returncode != 0:
        return (  # pragma: no cover-windows
            f"`{program}` cannot import chitragupta, so a hook it launches will "
            "start and then fail silently. Activate the virtualenv chitragupta "
            "is installed into before starting this session."
        )
    return None


MARKER = "chitragupta-probe"


# Also sent as source to each probed launcher, so both sides read the version the same way.
def probed_version() -> str:
    try:
        import importlib.metadata  # pylint: disable=import-outside-toplevel
        import pathlib  # pylint: disable=import-outside-toplevel

        import chitragupta  # pylint: disable=import-outside-toplevel

        project = pathlib.Path(chitragupta.__file__).resolve().parent.parent / "pyproject.toml"
        text = project.read_text(encoding="utf-8") if project.is_file() else ""
        if 'name = "chitragupta-cli"' in text:
            for line in text.splitlines():
                if line.startswith("version = "):
                    return line.split('"')[1]
        return importlib.metadata.version("chitragupta-cli")
    except Exception:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        return "unknown"


VERSION_PROBE = (
    textwrap.dedent(inspect.getsource(probed_version))
    + "import sys\nsys.path.extend(sys.argv[1:])\n"
    + f"print({MARKER!r}, sys.executable, probed_version())\n"
)


# Codex runs a hook through `$SHELL -lc`, whose profile may put another interpreter first on PATH.
# The shell only prints that PATH: the launcher is resolved on its absolute entries here and
# spawned by absolute path, so cwd's `python` is never the one probed. The probe imports as a hook
# does: never from cwd, and with a checkout's root last on sys.path.
def version_faults(program: str, root: Path | None, expected: str) -> list[str]:
    """None when either side is unknown or the probe could not run."""
    resolved = programs.resolve_program(program)
    if expected == "unknown" or resolved is None:
        return []
    env = {**os.environ, "PYTHONSAFEPATH": "1"}
    found = [_version_fault(resolved, env, program, "", expected, root)]
    login = _login_path(env)
    if login is not None:
        in_login = programs.resolve_program(program, login)
        if in_login is not None and in_login != resolved:
            via = f" run through `{PurePath(os.environ['SHELL']).name} -lc`"
            found.append(_version_fault(in_login, env, program, via, expected, root))
    return [fault for fault in found if fault]


def _login_path(env: dict) -> str | None:
    named = os.environ.get("SHELL")
    if not named or os.name == "nt":
        return None
    shell = programs.resolve_program(named)
    if shell is None:
        return None
    return _marked(shell, ["-lc", f'printf "\\n%s %s\\n" {MARKER} "$PATH"'], env) or None


def _marked(launcher: str, args: list[str], env: dict) -> str | None:
    try:
        result = subprocess.run(
            [launcher, *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=IMPORT_PROBE_TIMEOUT,
            check=False,
            env=env,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    if result.returncode != 0:
        return None
    marked = [
        line[len(MARKER) + 1 :]
        for line in (result.stdout or "").splitlines()
        if line.startswith(f"{MARKER} ")
    ]
    return marked[-1] if marked else None


def _version_fault(
    launcher: str, env: dict, program: str, via: str, expected: str, root: Path | None
) -> str | None:
    extra = [] if root is None else [str(root)]
    printed = _marked(launcher, ["-c", VERSION_PROBE, *extra], env)
    if printed is None:
        return None
    interpreter, _, got = printed.rpartition(" ")
    if got in ("", "unknown", expected):
        return None
    return (
        f"`{program}`{via} imports chitragupta {got} ({interpreter}); this project "
        f"runs {expected}. Hooks it launches run the old package and may do nothing."
    )
