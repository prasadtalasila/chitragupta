"""Whether any passage is copied into a verbatim digest twice: copied spans compared with each
other, by sentence, within one citekey. `MIN_CHARS` (not tuned) keeps a stock sentence like "Thus."
from matching. The finding counts in no fraction: the text is still the source's.
"""

from chitragupta.core import sentences
from chitragupta.core.review.verbatim_digest._model import Finding, Span
from chitragupta.core.draft._flat_text import flatten

MIN_CHARS = 40


def _sentences(span: Span) -> list[str]:
    return [span.text[a:b] for a, b in sentences.spans(span.text)]


def repeats(spans: list[Span]) -> list[Finding]:
    first: dict[tuple[str, str], tuple[int, int]] = {}
    found = []
    for index, span in enumerate(spans):
        for sentence in _sentences(span):
            flat = flatten(sentence)
            if len(flat) < MIN_CHARS:
                continue
            for citekey in span.citekeys:
                seen = first.setdefault((citekey, flat), (index, span.line))
                if seen[0] != index:
                    detail = {"first_line": seen[1]}
                    found.append(
                        Finding("repeated-text", span.line, sentence, span.citekeys, detail)
                    )
                    break
    return found
