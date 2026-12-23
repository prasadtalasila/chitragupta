"""Choosing and warming the multiprocessing start method before the pool is needed."""

import importlib.util
import multiprocessing

from chitragupta.core import config
from chitragupta.core.corpus.pdf_text._gpu import cuda_is_initialised
from chitragupta.core.corpus.pdf_text._sizing import worker_ceiling

# Imported once in the forkserver and inherited by every worker. Submodules, not "docling", whose
# top level is mostly re-exports.
_PRELOAD_MODULES = (
    "torch",
    "docling.datamodel.base_models",
    "docling.datamodel.pipeline_options",
    "docling.datamodel.accelerator_options",
    "docling.document_converter",
)


def preload_modules() -> list[str]:
    """Minus anything this machine hasn't got installed. Not a guard against a broken installation:
    `find_spec` only locates a module, and probing properly would import torch in the parent.
    """
    available = []
    for name in _PRELOAD_MODULES:
        try:
            if importlib.util.find_spec(name) is not None:
                available.append(name)
        except (ImportError, ValueError):
            # A namespace-package parent, or an unimportable parent.
            pass
    return available


def start_method() -> tuple[str, str | None]:
    """forkserver where available, else spawn. Plain fork is not offered: the parent holds the run
    lock and the ledger as live sqlite connections, which must not cross fork(); a child finalising
    one would roll back the parent's transaction. The CUDA check stays because a caller may
    initialise CUDA before the first pool starts.
    """
    requested = config.PARSER_START_METHOD
    available = multiprocessing.get_all_start_methods()
    wanted = "forkserver" if requested == "auto" else requested

    if wanted == "spawn":
        return "spawn", None
    if wanted not in available:
        # Silent under "auto"; reported when the method was named, or the key reads as honoured
        # when it isn't.
        if requested == "auto":
            return "spawn", None
        return "spawn", (
            f"  NOTE [parser].start_method={requested!r} is not available on this "
            f"platform (only {', '.join(available)}) -- using spawn."
        )
    if cuda_is_initialised():
        return "spawn", (
            "  NOTE CUDA is already initialised in this process, so pool workers "
            "cannot be forked from it -- using spawn instead of "
            f"{wanted!r}, which costs 1-2s of pool startup."
        )
    return wanted, None


def prestart_pool() -> None:
    """Start the forkserver now, so its preload runs while the parent reads the bibliography.
    `ensure_running()` is not public API, but a throwaway Process is worse. Declines when it would
    be pure cost: not docling, [parser].workers = 1, or a machine ceiling of 1.
    """
    if config.PARSER != "docling" or config.PARSER_WORKERS == 1:
        return
    if worker_ceiling(docling=True) <= 1:
        return  # pragma: no cover-windows
    if start_method()[0] != "forkserver":
        return
    # Unreachable on Windows: no forkserver there.
    from multiprocessing import forkserver  # pragma: no cover-windows

    ctx = multiprocessing.get_context("forkserver")  # pragma: no cover-windows
    ctx.set_forkserver_preload(preload_modules())  # pragma: no cover-windows
    try:  # pragma: no cover-windows
        forkserver.ensure_running()
    except Exception:  # noqa: BLE001 -- the pool will start one itself  # pragma: no cover-windows
        pass
