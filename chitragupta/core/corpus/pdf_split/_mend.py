"""Rejoining a paragraph that a cut between two pieces left in two, as docling does when it sees
both pages: `ReadingOrderPredictor.predict_merges` decides, `ReadingOrderModel._merge_elements`
joins. Both take docling's page elements, which a finished document no longer has, so their rules
are restated here.
"""

import re
from typing import Any

# What docling looks past between the two halves.
_BETWEEN = frozenset({"page_header", "page_footer", "table", "picture", "caption", "footnote"})
_RUNS_ON = re.compile(r".+([a-z,\-\u00AD])(\s*)")
_CONTINUES = re.compile(r"(\s*[a-zA-Z\u00C0-\u024F])(.+)")
_TOKEN_BEFORE_HYPHEN = re.compile(r"(\w+)-$")


def _joined_text(before: str, after: str) -> tuple[str, str]:
    """What to keep of `before`, and what to append to it."""
    continuation = after.lstrip()
    token = _TOKEN_BEFORE_HYPHEN.search(before)
    keeps_hyphen = token is not None and (len(token.group(1)) == 1 or continuation[:1].isdigit())
    if before.endswith("\u00ad") or (
        before.endswith("-") and not keeps_hyphen and continuation[:1].islower()
    ):
        return before[:-1], after
    if keeps_hyphen:
        return before, continuation
    return before, f" {after}"


def _merge(host: Any, rest: Any) -> None:
    start = len(host.text) + 1
    for prov in rest.prov:
        prov.charspan = (start, start + len(rest.text))
    kept, added = _joined_text(host.text, rest.text)
    host.orig = host.orig[: len(host.orig) - (len(host.text) - len(kept))] + added
    host.text = kept + added
    host.prov.extend(rest.prov)
    if host.hyperlink != rest.hyperlink:
        host.hyperlink = None


def _label(item: Any) -> str:
    return getattr(item.label, "value", item.label)


def _continues(host: Any, rest: Any) -> bool:
    # The page is the paragraph's first, as in docling: once it has crossed a page, it may take in
    # more than one item of the next.
    return bool(
        _label(host) == _label(rest) == "text"
        and rest.prov[0].page_no != host.prov[0].page_no
        and _RUNS_ON.fullmatch(host.text)
        and _CONTINUES.fullmatch(rest.text)
    )


def mend(document: Any, last_pages: list[int]) -> None:
    """`last_pages`: the last page of every piece but the final one."""
    flow = [
        item
        for item, _level in document.iterate_items()
        if getattr(item, "prov", None) and _label(item) not in _BETWEEN
    ]
    absorbed: list[Any] = []
    for cut in sorted(last_pages):
        after = next((i for i, item in enumerate(flow) if item.prov[0].page_no > cut), 0)
        while 0 < after < len(flow) and _continues(flow[after - 1], flow[after]):
            _merge(flow[after - 1], flow[after])
            absorbed.append(flow.pop(after))
    if absorbed:
        document.delete_items(node_items=absorbed)
