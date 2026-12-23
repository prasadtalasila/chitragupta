"""Giving up on a worker pool that has gone silent, for `sync`'s pool and
the enrichment layer's.
"""

from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, wait

from chitragupta.core import config
from chitragupta.core.corpus.pdf_text._interrupt import terminate_workers


def stall_reason() -> str:
    return (
        "gave up waiting: no document finished within "
        f"{config.PARSER_STALL_TIMEOUT}s ([parser].stall_timeout)"
    )


def as_they_land(
    futures,
    executor,
    stalled,
    warn: Callable[[str], None],
    top_up: Callable[[], list[Future]] = list,
) -> Iterator[Future]:
    """Gives up if the whole pool goes silent for config.PARSER_STALL_TIMEOUT.
    `wait(FIRST_COMPLETED)`, not `as_completed(timeout=)`, which measures total time. Workers are
    terminated on the way out, or they would write parses for documents already reported failed and
    hold GPU memory. The unfinished are retried next run. `top_up` is asked for more work after each
    landing has been handled.
    """
    # A warning at half the budget, then the kill: biggest-first scheduling makes a long first gap
    # normal on a slow host, and an unwarned kill would repeat every run.
    pending = set(futures)
    half = config.PARSER_STALL_TIMEOUT / 2 if config.PARSER_STALL_TIMEOUT else None
    warned = False
    while pending:
        done, pending = wait(pending, timeout=half, return_when=FIRST_COMPLETED)
        if not done and not warned and half is not None:
            warned = True
            warn(
                f"WARNING no completions in {half:.0f}s; giving up at "
                f"{config.PARSER_STALL_TIMEOUT:.0f}s ([parser].stall_timeout). "
                f"{len(pending)} document(s) still running -- if this host is "
                "simply slow (CPU-only, OCR on, large scans), raise or disable "
                "that setting rather than letting the run be abandoned."
            )
            continue
        if done:
            warned = False
        if not done:
            stalled.append(True)
            # terminate_workers before shutdown, which nulls executor._processes even with
            # wait=False: the wedged worker would then hang the atexit join (#698). cancel_futures
            # stops the thread pool's queue, which terminate_workers cannot reach.
            terminate_workers(executor)
            executor.shutdown(wait=False, cancel_futures=True)
            warn(
                f"WARNING no document finished in {config.PARSER_STALL_TIMEOUT}s "
                f"([parser].stall_timeout) -- giving up on the {len(pending)} still "
                "outstanding. They are reported as failures below and retried on "
                "the next run."
            )
            return
        for future in done:
            yield future
            pending.update(top_up())
