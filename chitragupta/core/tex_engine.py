"""How this codebase starts a TeX engine on draft text: the draft may not make TeX read a file
outside it.

kpathsea's `openin_any=p` alone does not work (it refuses luaotfload's own absolute reads), so the
fence is the LuaTeX callback `assets/latex/chitragupta-read-fence.lua`, with `openin_any=r`
underneath it.
"""

import os

from chitragupta.core import config

READ_FENCE = config.shipped("assets", "latex", "chitragupta-read-fence.lua")

# TeX wraps its log at `max_print_line`, breaking a one-line `\typeout` parse.
_MAX_PRINT_LINE = "1000"


def engine_opts() -> list[str]:
    """No shell escape at all, and the read fence."""
    return ["-no-shell-escape", f"--lua={READ_FENCE}"]


def engine_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """The read rules come last, so neither the host nor a caller can loosen them."""
    return {
        **os.environ,
        **(extra or {}),
        "max_print_line": _MAX_PRINT_LINE,
        "openin_any": "r",
    }
