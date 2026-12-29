"""Where a draft's code regions are, found in time linear in its length.

Linear on purpose: lazy DOTALL regexes went quadratic on unclosed openers and pushed the citation
gate hook past its timeout, and a killed hook blocks nothing. The results must match those regexes
exactly; `tests/core/markup/test_code_regions.py` keeps them as oracles.
"""

import bisect
import re

# Shared so gate blanking and typesetting agree.
_ENVS = r"(verbatim|lstlisting|minted)"
_BEGIN_RE = re.compile(rf"\\begin\{{{_ENVS}\*?\}}")
# The gate's closer may sit anywhere; typesetting's must start a line.
_END_RE = re.compile(rf"\\end\{{{_ENVS}\*?\}}")
_LINE_END_RE = re.compile(rf"^[ \t]*\\end\{{{_ENVS}\*?\}}", re.MULTILINE)


def _closers(pattern: "re.Pattern", text: str) -> dict:
    found: dict = {}
    for match in pattern.finditer(text):
        starts, ends = found.setdefault(match.group(1), ([], []))
        starts.append(match.start())
        ends.append(match.end())
    return found


def _next_closer(closers: dict, env: str, after: int) -> "tuple[int, int] | None":
    starts, ends = closers.get(env, ((), ()))
    index = bisect.bisect_left(starts, after)
    return (starts[index], ends[index]) if index < len(starts) else None


def _pairs(text: str, closers: dict) -> list:
    """Each `(begin match, (closer start, closer end))`, left to right. A begin inside a found pair
    is consumed by it, and one with no closer after it is skipped, as a regex search does.
    """
    pairs = []
    resume = 0
    for begin in _BEGIN_RE.finditer(text):
        if begin.start() < resume:
            continue
        closer = _next_closer(closers, begin.group(1), begin.end())
        if closer is not None:
            pairs.append((begin, closer))
            resume = closer[1]
    return pairs


def latex_verbatim_spans(text: str) -> "list[tuple[int, int]]":
    pairs = _pairs(text, _closers(_END_RE, text))
    return [(begin.start(), end) for begin, (_, end) in pairs]


def blank_latex_verbatim(text: str) -> str:
    """Blanked to spaces with newlines kept, so no offset moves. A citation sharing a line with the
    closer stays visible to the gate.
    """
    out = []
    last = 0
    for start, end in latex_verbatim_spans(text):
        out.append(text[last:start])
        out.append(re.sub(r"[^\n]", " ", text[start:end]))
        last = end
    out.append(text[last:])
    return "".join(out)


def latex_verbatim_bodies(text: str) -> "list[tuple[int, str]]":
    """`(first line number, body)` of each environment, delimiter lines excluded."""
    line_starts = [0] + [match.end() for match in re.finditer("\n", text)]
    bodies = []
    for begin, (close_start, _) in _pairs(text, _closers(_LINE_END_RE, text)):
        line = bisect.bisect_right(line_starts, begin.start())
        bodies.append((line + 1, text[line_starts[line] : close_start]))
    return bodies


def _fence(line: str) -> "tuple[str, int] | None":
    body = line.lstrip(" \t")
    char = body[:1]
    if char not in ("`", "~"):
        return None
    run = len(body) - len(body.lstrip(char))
    return (char, run) if run >= 3 else None


def _closes(mark: "tuple[str, int] | None", char: str, length: int) -> bool:
    return mark is not None and mark[0] == char and mark[1] >= length


def _longest_after(marks: list) -> dict:
    longest = {"`": [0] * (len(marks) + 1), "~": [0] * (len(marks) + 1)}
    for index in range(len(marks) - 1, -1, -1):
        for runs in longest.values():
            runs[index] = runs[index + 1]
        mark = marks[index]
        if mark is not None and mark[1] > longest[mark[0]][index]:
            longest[mark[0]][index] = mark[1]
    return longest


def fenced_bodies(text: str) -> "list[tuple[int, str]]":
    """`(first line number, body)` of each fenced block, delimiters excluded.
    A fence closes at the first later line opening with at least as many of the same character. An
    opener counts as the longest run some later line can close, and the last line cannot open a
    fence: both match the regex this replaced.
    """
    lines = text.split("\n")
    marks = [_fence(line) for line in lines]
    longest = _longest_after(marks)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line) + 1)
    bodies = []
    index = 0
    while index < len(lines) - 1:
        mark = marks[index]
        length = min(mark[1], longest[mark[0]][index + 1]) if mark else 0
        if length < 3:
            index += 1
            continue
        close = index + 1
        while not _closes(marks[close], mark[0], length):
            close += 1
        bodies.append((index + 2, text[offsets[index + 1] : offsets[close]]))
        index = close + 1
    return bodies
