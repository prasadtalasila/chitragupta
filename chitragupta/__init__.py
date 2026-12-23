"""Old scaffolded hooks import `hook_launchers`, `launcher_configs` and `tokens` from here, and
session_start_hook re-raises an ImportError, so `__getattr__` keeps those names resolving for good.
"""

import importlib
from types import ModuleType

_MOVED = {
    "hook_launchers": "chitragupta.core.hook_launchers",
    "launcher_configs": "chitragupta.core.launcher_configs",
    "tokens": "chitragupta.core.tokens",
}


def __getattr__(name: str) -> ModuleType:
    if name in _MOVED:
        return importlib.import_module(_MOVED[name])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
