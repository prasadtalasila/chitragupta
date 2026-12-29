"""An interpreter for a child that must see the project's settings and nothing else of this one."""

import os
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core.project_root import PACKAGE_ROOT


def run(
    root: Path, argv: tuple[str, ...], env: Mapping[str, str], files: Mapping[str, str]
) -> subprocess.CompletedProcess:
    """`files` are written to the scratch folder it runs in, where `{scratch}` in `env` points."""
    child = dict(env)
    paths = [str(PACKAGE_ROOT.parent), child.get("PYTHONPATH")]
    child["PYTHONPATH"] = os.pathsep.join(path for path in paths if path)
    child["CHITRAGUPTA_PROJECT"] = str(root)
    with tempfile.TemporaryDirectory() as scratch:
        for name, text in files.items():
            (Path(scratch) / name).write_text(text, encoding="utf-8")
        child = {key: value.replace("{scratch}", scratch) for key, value in child.items()}
        # Run from the scratch folder, so nothing in the project can shadow the package.
        return subprocess.run(
            [sys.executable, *argv],
            cwd=scratch,
            env=child,
            capture_output=True,
            text=True,
            check=False,
        )
