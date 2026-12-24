"""The bound on a style choice's words, which reach a skill and an agent's prompt."""

import re
from typing import Any

LONGEST = 200
# Every character `str.splitlines` breaks on, and every control character. The webapp gives this to
# pydantic, so it keeps to what Rust's regex reads as well.
PATTERN = r"^[^\x00-\x1f\x7f-\x9f  ]*$"
_WHOLE = re.compile(PATTERN)


def is_one_line(text: Any, least: int = 1) -> bool:
    return (
        isinstance(text, str)
        and least <= len(text) <= LONGEST
        and _WHOLE.fullmatch(text) is not None
    )
