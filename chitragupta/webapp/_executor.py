"""The one core executor: every in-process core call runs on its single
thread, in arrival order. Never add a second, and never raise
`max_workers`: core reads assume one caller at a time."""

import asyncio
from collections.abc import AsyncIterator, Callable
from concurrent.futures import Executor, ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Any, TypeVar

from fastapi import FastAPI, Request

THREAD_NAME = "chitragupta-core"

T = TypeVar("T")


def new() -> ThreadPoolExecutor:
    return ThreadPoolExecutor(max_workers=1, thread_name_prefix=THREAD_NAME)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        app.state.core.shutdown(wait=False, cancel_futures=True)


async def submit(core: Executor, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    # Shielded: a caller that leaves gets the call finished and its result dropped.
    return await asyncio.shield(asyncio.wrap_future(core.submit(fn, *args, **kwargs)))


async def call(request: Request, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    return await submit(request.app.state.core, fn, *args, **kwargs)
