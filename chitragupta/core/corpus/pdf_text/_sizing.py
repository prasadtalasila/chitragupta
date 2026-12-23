"""How many docling workers to run: CPU arithmetic only, no process or
GPU state.
"""

import os

from chitragupta.core import config

# Logical CPUs one docling worker is *charged*: the `workers = "auto"` divisor and the clamp for an
# explicit request. Conservative on purpose: see bench/PARALLELISM-PLAN.md for what must be
# measured before moving it.
_CPUS_PER_DOCLING_WORKER = 4

# Docling's own default num_threads: separate from the divisor above, so changing that doesn't move
# the cap.
_DOCLING_DEFAULT_THREADS = 4


def allowed_cpus() -> int:
    """`os.sched_getaffinity(0)` honours containers, `taskset` and batch schedulers; it is
    Linux-only, hence the getattr. A cgroup CPU *quota* is not seen; an explicit [parser].workers is
    the answer there.
    """
    getaffinity = getattr(os, "sched_getaffinity", None)
    if getaffinity is not None:
        return len(getaffinity(0))
    return os.cpu_count() or 1


def worker_ceiling(docling: bool) -> int:
    """`docling` names whether *this* pool runs Docling workers, not what `config.PARSER` says
    (#502). Independent of the document count, so prestart_pool can ask before the bibliography is
    read.
    """
    cpus = allowed_cpus()
    if docling:
        return max(1, cpus // _CPUS_PER_DOCLING_WORKER)
    # A pdftotext is a short single-threaded subprocess: no docling budget.
    return cpus


def resolve_workers(n_docs: int, docling: bool) -> tuple[int, str | None]:
    """The smallest of what was asked for, what the machine sustains, and the document count,
    floored at 1. A request above the ceiling is clamped *and reported*.
    """
    cpus = allowed_cpus()
    ceiling = worker_ceiling(docling)

    requested = config.PARSER_WORKERS
    wanted = ceiling if requested == "auto" else requested
    workers = max(1, min(wanted, ceiling, n_docs or 1))

    complaint = None
    if requested != "auto" and requested > ceiling:
        complaint = (
            f"  WARNING [parser].workers={requested} exceeds what this host can "
            f"sustain ({cpus} CPUs available to this process"
            + (f", ~{_CPUS_PER_DOCLING_WORKER} per docling worker" if docling else "")
            + f") -- using {workers}."
        )
    return workers, complaint


def docling_threads(workers: int) -> int:
    """Divided down so that workers x threads still fits the machine, and capped at Docling's
    default, so a single-worker run is unchanged.
    """
    return max(1, min(_DOCLING_DEFAULT_THREADS, allowed_cpus() // max(workers, 1)))
