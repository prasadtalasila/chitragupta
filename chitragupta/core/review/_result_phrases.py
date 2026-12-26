"""The turns of phrase the filed-result sentences and notes share, in words a reader who does not
know the aids' insides can follow.
"""

_PAGES = "the paper's text is known only page by page, with no sure reading order"
_HEADINGS = "only the paper's headings could be read"
_PDF = "the paper's PDF could not be read"

# How an aid's own reason opens, and what it means to a reader. One not here is shown as filed.
REASONS = (
    ("no reading-ordered passages", _PAGES),
    ("the source's passages carry no readable text", _PAGES),
    ("the source's only readable passages are section headings", _HEADINGS),
    ("status is ", "the corpus holds no current text of the paper"),
    ("no parsed text with page breaks", "the corpus holds no readable text or PDF of the paper"),
    ("couldn't run pdftotext", _PDF),
    ("the PDF has no extractable text layer", "the paper's PDF holds no text; it may be a scan"),
)


def reason(filed: str) -> str:
    return next((plain for opening, plain in REASONS if filed.startswith(opening)), filed)


def number(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def joined(*sentences: str) -> str:
    return " ".join(each for each in sentences if each)


def was(count: int) -> str:
    return "was" if count == 1 else "were"


def none_of(count: int, noun: str, done: str) -> str:
    if count == 1:
        return f"The only {noun} could not be {done}."
    return f"None of {count} {noun}s could be {done}."


def top(k: int) -> str:
    return "the top result" if k == 1 else f"the top {k} results"
