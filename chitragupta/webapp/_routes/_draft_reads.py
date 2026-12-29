"""The one handler of a GET that takes a draft and lists files, which no CLI leaf prints."""

from collections.abc import Callable
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from chitragupta.webapp import _executor
from chitragupta.webapp._paths import refused


async def answered(request: Request, build: Callable[[str], Any], draft: str) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, build, draft))
