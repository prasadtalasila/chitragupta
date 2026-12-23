"""Smith-Waterman local alignment over a sentence-similarity matrix: the I/O-free, stdlib-only half
of the embedding tier. `overlap_embed.py` decides what to compare.
"""

from dataclasses import dataclass

# Module constants, not config: policy, not a per-host choice. Each was measured (bench/RESULTS.md,
# embedding tier).

# Subtracted from every cosine so the alignment is local. Not a sameness threshold: it sits just
# above the band unrelated sentences in one field score.
TAU = 0.62

# Low on purpose: splicing or splitting sentences is the normal paraphrase.
GAP_PENALTY = 0.25

# Structural, not editorial: it only stops the traceback. Anything above zero would be a policy
# knob by the back door.
MIN_ALIGNMENT_SCORE = 0.0

# One section may lean on one paper in two places; the cap stops a pathological pair filling a
# report.
MAX_ALIGNMENTS_PER_PAIR = 3


@dataclass(frozen=True)
class Alignment:
    """Half-open sentence-index ranges on each side, and which draft sentences were *matched* rather
    than absorbed by a gap.
    """

    draft_start: int
    draft_end: int
    source_start: int
    source_end: int
    score: float
    matched: tuple[int, ...] = ()


# The zero cell every local alignment terminates on.
_STOP = (0, 0)
_DIAGONAL = (1, 1)
_UP = (1, 0)
_LEFT = (0, 1)


def _fill(scores: list[list[float]], gap_penalty: float) -> tuple[list[list[float]], dict]:
    """`scores[i][j]` is already `cosine - TAU`."""
    rows, columns = len(scores), len(scores[0])
    table = [[0.0] * (columns + 1) for _ in range(rows + 1)]
    pointers = {}
    for i in range(1, rows + 1):
        for j in range(1, columns + 1):
            candidates = (
                (table[i - 1][j - 1] + scores[i - 1][j - 1], _DIAGONAL),
                (table[i - 1][j] - gap_penalty, _UP),
                (table[i][j - 1] - gap_penalty, _LEFT),
                (0.0, _STOP),
            )
            best, direction = max(candidates)
            table[i][j] = best
            pointers[(i, j)] = direction
    return table, pointers


def _trace(table: list[list[float]], pointers: dict, cell: tuple[int, int]) -> Alignment:
    """The zero cell is not part of the alignment, which makes the ranges half-open. Row and column
    0 also stop the walk: they carry no pointer.
    """
    i, j = cell
    matched = []
    while i and j and pointers[(i, j)] != _STOP:
        di, dj = pointers[(i, j)]
        if (di, dj) == _DIAGONAL:
            matched.append(i - 1)
        i, j = i - di, j - dj
    return Alignment(
        draft_start=i,
        draft_end=cell[0],
        source_start=j,
        source_end=cell[1],
        score=table[cell[0]][cell[1]],
        matched=tuple(reversed(matched)),
    )


def _max_cell(table: list[list[float]], used_rows: set[int]) -> tuple[int, int] | None:
    """`None` when nothing positive is left. Rows, not cells, so `MAX_ALIGNMENTS_PER_PAIR` means
    separate places in the section, not tracebacks off one peak.
    """
    best = None
    best_score = 0.0
    for i in range(1, len(table)):
        if i in used_rows:
            continue
        row = table[i]
        for j in range(1, len(row)):
            if row[j] > best_score:
                best, best_score = (i, j), row[j]
    return best


def align(
    scores: list[list[float]],
    gap_penalty: float = GAP_PENALTY,
    minimum_score: float = MIN_ALIGNMENT_SCORE,
    limit: int = MAX_ALIGNMENTS_PER_PAIR,
) -> list[Alignment]:
    """Strongest first, no two sharing a draft sentence. An empty matrix returns nothing."""
    if not scores or not scores[0]:
        return []
    table, pointers = _fill(scores, gap_penalty)
    found = []
    used_rows: set[int] = set()
    while len(found) < limit:
        cell = _max_cell(table, used_rows)
        if cell is None:
            break
        alignment = _trace(table, pointers, cell)
        if alignment.score < minimum_score:
            break
        # A traceback that runs into claimed rows is dropped, but its rows are retired anyway,
        # which guarantees the loop terminates.
        used_rows |= set(range(alignment.draft_start + 1, alignment.draft_end + 1))
        if not _overlaps(alignment, found):
            found.append(alignment)
    return found


def _overlaps(alignment: Alignment, found: list[Alignment]) -> bool:
    return any(
        alignment.draft_start < other.draft_end and other.draft_start < alignment.draft_end
        for other in found
    )
