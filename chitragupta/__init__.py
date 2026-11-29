"""Hooks scaffolded by an older version import `hook_launchers` and
`launcher_configs` from here, and session_start_hook re-raises the
ImportError, so `__getattr__` resolves those two names lazily to their
`core/` modules. Kept for good.
"""

import importlib
from types import ModuleType

_MOVED = {
    "hook_launchers": "chitragupta.core.hook_launchers",
    "launcher_configs": "chitragupta.core.launcher_configs",
}


def __getattr__(name: str) -> ModuleType:
    if name in _MOVED:
        return importlib.import_module(_MOVED[name])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
