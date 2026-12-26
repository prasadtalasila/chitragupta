"""The digest's sentence, counted by class: a near copy and a sentence with no support are different
findings, and one total would call either the other.
"""

from collections import Counter

from chitragupta.core.review._result_phrases import joined, none_of, number

_NONE = "No sentence was nearly copied, reworded or without support."


def digest(report: dict, rows: list[dict]) -> str:
    total, unchecked = report["words_total"], report["words_unverifiable"]
    if not total:
        return "No prose to check."
    if unchecked == total:
        return none_of(total, "word", "checked")
    own = report["words_own"]
    return joined(
        _not_copied(rows),
        _pointing(rows),
        _marked(own) if own else "",
        f"{number(unchecked, 'word')} could not be checked." if unchecked else "",
    )


def _reworded_only(rows: list[dict]) -> int:
    """A sentence with no support is also filed as not copied; it is counted once, by the first."""
    where = {
        name: Counter(
            (row["line"], str(row["detail"].get("text"))) for row in rows if row["class"] == name
        )
        for name in ("unquoted-text", "unsupported-text")
    }
    return (where["unquoted-text"] - where["unsupported-text"]).total()


def _of(rows: list[dict], name: str) -> int:
    return sum(1 for row in rows if row["class"] == name)


def _not_copied(rows: list[dict]) -> str:
    parts = [
        (_of(rows, "unsupported-text"), "with no support found in a paper"),
        (_of(rows, "copy-mismatch"), "nearly copied"),
        (_reworded_only(rows), "in other words than the paper's"),
    ]
    held = [f"{count} {what}" for count, what in parts if count]
    return f"Sentences not copied word for word: {', '.join(held)}." if held else _NONE


def _pointing(rows: list[dict]) -> str:
    loose, again = _of(rows, "dangling-reference"), _of(rows, "repeated-text")
    points = "points" if loose == 1 else "point"
    repeats = "repeats" if again == 1 else "repeat"
    return joined(
        f"{number(loose, 'phrase')} {points} to something not in the digest." if loose else "",
        f"{number(again, 'sentence')} {repeats} earlier text." if again else "",
    )


def _marked(own: int) -> str:
    return f"{number(own, 'word')} {'is' if own == 1 else 'are'} marked as the author's own."
