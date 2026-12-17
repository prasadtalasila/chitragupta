"""Doctor's line about the project, which no other check reads."""

import importlib
from pathlib import Path

from chitragupta.core import security_log
from chitragupta.core.config_load import NoProjectError


def check(root: Path) -> list[str]:
    """The approval log's line, or the one line that says there is no
    project; `config` raises at import when there is none."""
    try:
        importlib.import_module("chitragupta.core.config")
    except NoProjectError as exc:
        return [f"[project] no project yet: {exc.fix}"]
    return [security_log.doctor_line(root)]
