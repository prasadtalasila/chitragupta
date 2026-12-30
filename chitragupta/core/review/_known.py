"""What the reader of a draft knows of its words: the draft's own list, and in a book those of the
chapters before it in the outline. Every surface asks here; nothing of it is stored.
"""

from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier.known_words import cleaned, known_words, word_key
from chitragupta.core.review._reader_checks import ReaderFinding
from chitragupta.core.review._taught import UNREADABLE, Before, passed_over


class KnownWord(TypedDict):
    term: str
    # "other": marked where it means something else than the reader knows it to.
    sense: Literal["other"] | None
    # What the reader met it in; none for a word a person wrote without one.
    sentences: list[str]
    # The chapter whose list holds it, and that chapter's draft. The title is null in no book.
    title: str | None
    draft: str


class Known(NamedTuple):
    # By each word's key, in its usual sense. In `earlier`, the first chapter that marked it.
    own: dict[str, KnownWord]
    earlier: dict[str, KnownWord]
    # The sentences of this draft where each word is known in another sense.
    other: dict[str, list[str]]
    # All of them, in the outline's order.
    words: list[KnownWord]
    notes: list[str]

    def here(self, finding: ReaderFinding) -> bool:
        """Another sense is known only by its own sentence."""
        key = word_key(finding["term"] or "")
        if finding["sense"] is None:
            return key in self.own
        return cleaned(finding["place"]) in self.other.get(key, [])

    def since(self, finding: ReaderFinding) -> KnownWord | None:
        if finding["sense"] is not None:
            return None
        return self.earlier.get(word_key(finding["term"] or ""))


def _listed(path: Path, title: str | None, card: str, notes: list[str]) -> list[KnownWord]:
    draft = draft_relpath(path)
    try:
        found = known_words(path, card)
    except UNREADABLE as exc:
        notes.append(passed_over(title or draft, exc))
        return []
    notes += [
        f"{title or draft}: line {line} of its scope.md is not read as a word its reader knows."
        for line in found.unread
    ]
    return [
        KnownWord(
            term=word.term,
            sense="other" if word.other else None,
            sentences=list(word.sentences),
            title=title,
            draft=draft,
        )
        for word in found.words
    ]


def known(draft: Path, card: str, before: Before, alone: bool) -> Known:
    """`alone`: as if the draft stood by itself."""
    notes: list[str] = []
    chapters = [] if alone else before.chapters
    earlier = [word for each in chapters for word in _listed(each.path, each.title, card, notes)]
    own = _listed(draft, None if alone else before.title, card, notes)
    return Known(
        {word_key(word["term"]): word for word in own if not word["sense"]},
        {word_key(word["term"]): word for word in reversed(earlier) if not word["sense"]},
        {word_key(word["term"]): word["sentences"] for word in own if word["sense"]},
        [*earlier, *own],
        notes,
    )
