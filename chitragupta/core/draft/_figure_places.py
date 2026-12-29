"""Where each of a paper's figures belongs among its passages."""

import html
import re
from collections import defaultdict

from chitragupta.core.corpus.passages import Passage

_IMAGE = re.compile(r"!\[Image\]\((.+)\)\s*$")
_MARKER = re.compile(r"^\s*(?:#+|[-*]|\d+\.)\s+")
_NOT_LETTERS = re.compile(r"[\W_]+")
_KEY_CHARS = 80
_REACH = 30


def _key(text: str) -> str:
    return _NOT_LETTERS.sub("", html.unescape(text))[:_KEY_CHARS]


def _page_end(passages: list[Passage], page: int | None) -> int:
    if page is None:
        return len(passages)
    held = [
        index
        for index, passage in enumerate(passages)
        if passage.label != "table" and passage.page is not None and passage.page <= page
    ]
    return held[-1] + 1 if held else 0


def places(records: list[dict], markdown: str, passages: list[Passage]) -> list[int]:
    """For each record, the index of the passage it is shown before; `len(passages)` is after the
    last. Text counts only on the figure's own page: running heads and repeated phrases otherwise
    place a figure pages away.
    """
    lines = [line for line in markdown.splitlines() if line.strip()]
    marked = {found[1]: at for at, line in enumerate(lines) if (found := _IMAGE.match(line))}
    # A table is skipped: the sidecar lists every table after the text, whatever its page.
    known = defaultdict(list)
    for index, passage in enumerate(passages):
        if passage.text and passage.label != "table":
            known[(passage.page, _key(passage.text))].append(index)

    def on_page(at: int, page: int | None) -> list[int]:
        key = _key(_MARKER.sub("", lines[at])) if 0 <= at < len(lines) else ""
        return known.get((page, key), []) if key else []

    def place(record: dict) -> int:
        page = record.get("page")
        at = marked.get(record.get("image"))
        if at is not None and page is not None:
            for distance in range(1, _REACH + 1):
                if above := on_page(at - distance, page):
                    return above[-1] + 1
                if below := on_page(at + distance, page):
                    return below[0]
        return _page_end(passages, page)

    return [place(record) for record in records]
