"""Which GPU *this* worker process claimed, and what to do when it runs
out of room on it.
"""

from chitragupta.core import _child_stderr

# None leaves Docling's AUTO resolution alone. Set once per worker at pool startup.
_WORKER_DEVICE = None


def worker_device() -> str | None:
    return _WORKER_DEVICE


def _reset_worker_device() -> None:
    global _WORKER_DEVICE
    _WORKER_DEVICE = None
    # Deferred: _converter imports this module, so top-level is circular.
    from chitragupta.core.corpus.pdf_text._converter import _reset_docling_converter

    _reset_docling_converter()


def init_worker(counter, lock, devices) -> None:
    """Pool initialiser: claim one GPU for this worker, round-robin, since Docling's AUTO resolves
    to `cuda:0` in *every* process. `devices` is usable_devices()'s list, so a full card is never
    handed out. A shared counter under a lock, not PID or position: the executor starts workers
    lazily and does not number them.
    """
    global _WORKER_DEVICE
    devices = list(devices)
    if not devices:
        _WORKER_DEVICE = None
        return
    with lock:
        index = counter.value
        counter.value += 1
    _WORKER_DEVICE = f"cuda:{devices[index % len(devices)]}"


def is_cuda_oom(exc: BaseException) -> bool:
    """Matched on the message: a driver refusal arrives as a bare `RuntimeError`, not only as
    `torch.OutOfMemoryError`.
    """
    text = str(exc)
    return "CUDA out of memory" in text or "CUDA error: out of memory" in text


def _demote_to_cpu() -> None:
    """A worker with no device memory fails documents fast, so the pool feeds it preferentially; the
    CPU makes it merely slower. Changing _WORKER_DEVICE rebuilds the cached converter, whose key
    includes it.
    """
    global _WORKER_DEVICE
    _WORKER_DEVICE = "cpu"
    # Not sync's logger or an event: this runs in a worker process with no route back to the
    # parent's handlers or sink.
    _child_stderr.warn(
        "  WARNING a parse worker ran out of GPU memory -- it has fallen back "
        "to the CPU for the rest of this run, which is slower but finishes. "
        "Another process is most likely holding the card."
    )
