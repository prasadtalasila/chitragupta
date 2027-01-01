"""Corrections for a misspelt word, from SymSpell's frequency list and the project's words. Vale
finds the mistakes; this only offers what Vale and the draft's dialect would then accept.
"""

from functools import cache
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

from chitragupta.core import config
from chitragupta.core.draft.style import check as style_check
from chitragupta.core.draft.style.language import resolve_language
from chitragupta.core.draft.style.spelling import check, words

if TYPE_CHECKING:
    from symspellpy import SymSpell

_FREQUENCIES = "frequency_dictionary_en_82_765.txt"
_DISTANCE = 2
# Tried in Vale, so enough to still fill `limit` after those it would flag.
_TRIED = 30


@cache
def _speller() -> "SymSpell":
    try:
        from symspellpy import SymSpell  # pylint: disable=import-outside-toplevel

        speller = SymSpell(max_dictionary_edit_distance=_DISTANCE)
        speller.load_dictionary(str(resources.files("symspellpy") / _FREQUENCIES), 0, 1)
    except (ImportError, OSError) as exc:
        raise check.SpellingUnavailable(f"symspellpy could not be loaded: {exc}") from exc
    return speller


def _close_known(word: str, draft: Path | None) -> dict[str, int]:
    """`{word as written: distance}` among the project's words."""
    # pylint: disable-next=import-outside-toplevel
    from symspellpy.editdistance import DistanceAlgorithm, EditDistance

    compare = EditDistance(DistanceAlgorithm.DAMERAU_OSA).compare
    found = {}
    for folded, written in words.cased_words(draft).items():
        if abs(len(folded) - len(word)) <= _DISTANCE:
            distance = compare(word, folded, _DISTANCE)
            if distance >= 0:
                found[written] = distance
    return found


def _candidates(word: str, draft: Path | None) -> list[str]:
    """Nearest first; at one distance a project word, then the commonest."""
    # First, so that a package that will not import is reported rather than raised.
    speller = _speller()
    from symspellpy import Verbosity  # pylint: disable=import-outside-toplevel

    listed = speller.lookup(word, Verbosity.ALL, max_edit_distance=_DISTANCE)
    ranked = {found.term: (found.distance, 1, -found.count) for found in listed}
    for written, distance in _close_known(word, draft).items():
        folded = words.fold(written)
        seen = ranked.pop(folded, None)
        ranked[folded if seen else written] = (distance, 0, seen[2] if seen else 0)
    return sorted(ranked, key=ranked.__getitem__)[:_TRIED]


def _accepted(candidates: list[str], draft: Path | None) -> list[str]:
    """Those neither the spelling check nor the dialect rules flag. One paragraph each, so a
    finding's line names its candidate.
    """
    if not candidates:
        return []
    text = "\n\n".join(candidates)
    flagged = {found["Line"] for found in check.findings(text, draft)}
    language = resolve_language(draft)[0] if draft else config.STYLE_LANGUAGE
    if language:
        flagged |= {
            found["Line"]
            for found in style_check.run_vale_text(text, language)
            if found["Check"].startswith("chitragupta.Dialect")
        }
    return [word for index, word in enumerate(candidates) if 2 * index + 1 not in flagged]


def suggest(word: str, draft: Path | None = None, limit: int = 5) -> list[str]:
    """A leading capital and a trailing `'s` of `word` are kept."""
    stem = word[:-2] if word[-2:].lower() in ("'s", "’s") else word
    folded = words.fold(stem)
    found = [each for each in _candidates(folded, draft) if words.fold(each) != folded]
    if stem[:1].isupper():
        found = [each[:1].upper() + each[1:] for each in found]
    return [each + word[len(stem) :] for each in _accepted(found, draft)[:limit]]
