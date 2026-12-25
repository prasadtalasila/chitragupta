"""Doctor's line about the project, which no other check reads."""

import importlib
from pathlib import Path

from chitragupta.core import security_log
from chitragupta.core.config_load import ConfigError, NoProjectError


def check(root: Path) -> list[str]:
    """`config` raises at import when there is no project, which is reported in one line."""
    try:
        importlib.import_module("chitragupta.core.config")
    except NoProjectError as exc:
        return [f"[project] no project yet: {exc.fix}"]
    except ConfigError as exc:
        return [f"[project] the settings cannot be used: {exc}"]
    return [security_log.doctor_line(root)]
