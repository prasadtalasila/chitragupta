import importlib
from types import ModuleType

# Hooks scaffolded by an older version import these from the top level,
# and session_start_hook re-raises the ImportError. Kept for good.
_MOVED = {
    "hook_launchers": "chitragupta.core.hook_launchers",
    "launcher_configs": "chitragupta.core.launcher_configs",
}


def __getattr__(name: str) -> ModuleType:
    if name in _MOVED:
        return importlib.import_module(_MOVED[name])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
