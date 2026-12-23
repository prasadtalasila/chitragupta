"""Keeping a Markdown pipe table whole when a retrieval window lands inside one, or a hit returns
part of a row without its header. A block is cleaned line by line: the caller's whitespace collapse
would flatten it.
"""

# A single piped line is prose; a real table has at least a header row and its separator.
_MIN_BLOCK_LINES = 2

# Whole rows drop from the end, never mid-row, so the header goes last.
_TABLE_BLOCK_MAX_CHARS = 4000


def _pipe_blocks(text: str) -> list:
    """Offsets are tracked while walking the lines, not found with `str.find`: a separator row
    repeats verbatim and would match wrongly.
    """
    blocks: list = []
    start = None
    end = 0
    length = 0
    position = 0
    for line in text.split("\n"):
        if line.startswith("|"):
            if start is None:
                start = position
            end = position + len(line)
            length += 1
        else:
            if length >= _MIN_BLOCK_LINES:
                blocks.append((start, end))
            start, length = None, 0
        position += len(line) + 1
    if length >= _MIN_BLOCK_LINES:
        blocks.append((start, end))
    return blocks


def _block_around(begin: int, end: int, blocks: list) -> "tuple | None":
    """Any overlap counts."""
    for block_begin, block_end in blocks:
        if begin < block_end and end > block_begin:
            return (block_begin, block_end)
    return None


def _render_block(block: str, clean) -> str:
    rendered: list = []
    total = 0
    for line in block.split("\n"):
        cleaned = clean(line)
        if total + len(cleaned) + 1 > _TABLE_BLOCK_MAX_CHARS:
            break
        rendered.append(cleaned)
        total += len(cleaned) + 1
    return "\n".join(rendered)


def render_windows(text: str, chosen: list, clean) -> list:
    """De-duplicated after widening, since two windows on one table become the same block, so it can
    return fewer windows than asked for.
    """
    blocks = _pipe_blocks(text) if "|" in text else []
    spans: list = []
    for begin, end in sorted(chosen):
        span = _block_around(begin, end, blocks) or (begin, end)
        if span not in spans:
            spans.append(span)
    return [
        _render_block(text[begin:end], clean) if (begin, end) in blocks else clean(text[begin:end])
        for begin, end in spans
    ]
