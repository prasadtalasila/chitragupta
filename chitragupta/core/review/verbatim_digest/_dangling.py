"""Whether each run of a verbatim digest stands on its own: a copied run pointing at something the
digest lacks is a pointer to nothing.

Cross-references and openers are read in copied runs only: the drafter's own "Section 2" or "This"
usually points within the digest, which nothing here can tell apart. Reference markers are read
everywhere. Advisory, never a gate.
"""

import re

from chitragupta.core.review.verbatim_digest._runs import Run

_XREF = re.compile(
    r"\b(?P<kind>Fig(?:ure)?s?\.?|[Ee]qs?\.|Equations?|Sects?\.|Sections?|Chap(?:ter)?s?\.?"
    r"|Ch\.|Tables?|Algorithms?|Listings?|Appendix|Theorems?|Lemmas?|Corollar(?:y|ies)"
    r"|Propositions?|Definitions?)"
    r"\s*(?P<paren>\()?(?P<number>[A-Z]?\d+(?:\.\d+)*|[IVXLC]+\b|[A-Z]\b)(?(paren)\))"
)
_MARKER = re.compile(r"\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]")
_ANAPHORS = frozenset(
    {
        "accordingly",
        "also",
        "consequently",
        "finally",
        "furthermore",
        "hence",
        "here",
        "however",
        "it",
        "moreover",
        "such",
        "then",
        "therefore",
        "these",
        "they",
        "this",
        "those",
        "thus",
        "where",
        "which",
    }
)
_FIRST_WORD = re.compile(r"[A-Za-z]+")


def _shown(kind: str, number: str, run: Run, shown: frozenset[tuple[str, str]]) -> bool:
    return kind.startswith("Fig") and any((key, number) in shown for key in run.citekeys)


def _references(run: Run, shown: frozenset[tuple[str, str]]) -> list[tuple[int, str, dict]]:
    found = []
    for line, sentence in zip(run.lines, run.sentences, strict=True):
        for match in _XREF.finditer(sentence):
            if not run.own and not _shown(match["kind"], match["number"], run, shown):
                found.append((line, sentence, {"kind": "cross-reference", "match": match[0]}))
        found += [
            (line, sentence, {"kind": "reference-marker", "match": match[0]})
            for match in _MARKER.finditer(sentence)
        ]
    return found


def _opener(run: Run) -> list[tuple[int, str, dict]]:
    if run.own or not run.citekeys or set(run.citekeys) <= set(run.follows or ()):
        return []
    if run.follows is None and run.after_math:
        return []
    word = _FIRST_WORD.match(run.sentences[0].lstrip(" ([\"'"))
    if word is None or word[0].lower() not in _ANAPHORS:
        return []
    return [(run.lines[0], run.sentences[0], {"kind": "opener", "match": word[0]})]


def dangling(run: Run, shown: frozenset[tuple[str, str]]) -> list[tuple[int, str, dict]]:
    return _opener(run) + _references(run, shown)
