"""The author card: what a profile asks for in one genre, as the text a drafting agent reads. Plain
code, so the same profile and genre always give the same card.
"""

import textwrap
from collections.abc import Iterable

from chitragupta.core.profile import catalogue as entries
from chitragupta.core.profile._author_profile import SECTIONS, AuthorProfile, Order, Prefers
from chitragupta.core.profile.catalogue import Catalogue, Strain, Technique
from chitragupta.core.refusals import UsageRefused

WIDTH = 80
WORDS = {
    "survey": "survey",
    "thesis-chapter": "thesis chapter",
    "textbook-chapter": "textbook chapter",
    "tutorial": "tutorial",
    "deep-research": "deep-research report",
}
# These fix how the text opens and ends, whatever the shape between.
FRAMED = frozenset({"survey", "thesis-chapter", "deep-research"})
OPENING = "The genre's four opening moves"
ENDING = "An answer to the opening's problem, and a concrete next question"
# What those two already do.
FRAME = frozenset({"CA2", "TH5", "CA10"})
CHECKS = "Each check is for you, before you finish a section. Do not write it in the text."
INVENTED = "An invented case must be plainly invented, and no evidence rests on it."


def listed(words: Iterable[str]) -> str:
    *most, last = words
    return f"{', '.join(most)} and {last}" if most else last


def _fill(text: str, indent: str = "") -> str:
    return textwrap.fill(
        text, WIDTH, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False
    )


def _bullets(lines: Iterable[str]) -> str:
    return "\n".join(_fill(f"- {line}", "  ") for line in lines)


def _small(text: str) -> str:
    return text[:1].lower() + text[1:]


def _ended(text: str) -> str:
    return text if text.endswith((".", "!", "?")) else f"{text}."


class _Card:
    def __init__(self, profile: AuthorProfile, genre: str, catalogue: Catalogue) -> None:
        self.profile, self.genre, self.catalogue = profile, genre, catalogue
        self.order = profile.shapes.get(genre, Order("", ()))
        self.preferred = {self._technique(each.id).id: each for each in profile.prefers}
        self.chapter, self.sections = self._orders()
        steps = [key for each in (self.chapter, *self.sections) for key in each if key != SECTIONS]
        self.ordered = frozenset(steps)
        self.chosen = [self._technique(key) for key in dict.fromkeys([*self.preferred, *steps])]

    def _technique(self, key: str) -> Technique:
        found = entries.technique(self.catalogue, key)
        assert found is not None, f"{key} was not checked against the catalogue"
        return found

    def _orders(self) -> tuple[list[str], list[list[str]]]:
        """The steps of the chapter and of each section. A shape inside the chapter's is one of its
        sections.
        """
        order, shapes = self.order, self.catalogue.shapes
        chapter = shapes[order.chapter].steps if order.chapter else order.chapter_order
        self.shapes = list(dict.fromkeys([*order.sections, *(s for s in chapter if s in shapes)]))
        own = [order.section_order] if order.section_order else []
        sections = [*(shapes[each].steps for each in self.shapes), *own]
        return self._steps(chapter), [self._steps(each) for each in sections]

    def _steps(self, keys: Iterable[str]) -> list[str]:
        inner = {SECTIONS, *self.catalogue.shapes}
        return [SECTIONS if key in inner else self._technique(key).id for key in keys]

    def _names(self, steps: Iterable[str]) -> list[str]:
        return [
            "Its sections" if key == SECTIONS else self._technique(key).name + self._beside(key)
            for key in steps
        ]

    def _beside(self, key: str) -> str:
        """The profile's note on a step. A core choice has its note in its own part."""
        each = self.preferred.get(key)
        return f" ({_small(each.note.rstrip('.'))})" if each and each.note and not each.core else ""

    def opening(self) -> str:
        said = "It says how to arrange and explain. Never name its method in the text"
        if words := [f'"{each}"' for each in self.profile.never_say]:
            labels = "are not running labels" if len(words) > 1 else "is not a running label"
            said += f": {listed(words)} {labels}"
        return (
            "The writing standards and the genre come first, then the reader, then this card. "
            f"{said}, and the reader is not told how the text is built."
        )

    def chapter_order(self) -> str:
        names = self._names(self.chapter) or ["Keep the genre's own order"]
        if self.genre in FRAMED:
            names = [OPENING, *names, ENDING]
        return _fill(f"{' > '.join(names)}.")

    def section_order(self) -> str:
        said = [_fill(f"{' > '.join(self._names(steps))}.") for steps in self.sections]
        if len(said) > 1:
            shapes = self.catalogue.shapes
            whens = [_fill(f"Use it when {shapes[each].when}.") for each in self.shapes]
            said = [f"{order}\n{when}" for order, when in zip(said, whens, strict=True)]
        return "\n\n".join(said)

    def _choices(self, core: bool) -> list[tuple[Technique, Prefers]]:
        pairs = [(self._technique(key), each) for key, each in self.preferred.items()]
        return [(found, each) for found, each in pairs if each.core is core]

    def core(self) -> str:
        lines = [
            f"{each.where.capitalize()}: {_small(_ended(found.does))} "
            f"{_ended(each.note) + ' ' if each.note else ''}Check: {_small(_ended(found.check))}"
            for found, each in self._choices(True)
        ]
        return f"{_fill(CHECKS)}\n\n{_bullets(lines)}" if lines else ""

    def others(self) -> str:
        """A step that the order already names is left out."""
        return _bullets(
            f"{_ended(found.does)}{' ' + _ended(each.note) if each.note else ''}"
            for found, each in self._choices(False)
            if found.id not in self.ordered
        )

    def avoid(self) -> str:
        return _bullets(
            f"{_ended(self._technique(each.id).name)}{' ' + _ended(each.note) if each.note else ''}"
            for each in self.profile.avoids
        )

    def required(self) -> str:
        named = {each.id for each in self.chosen} | (FRAME if self.genre in FRAMED else set())
        return _bullets(
            _ended(each.name)
            for each in self.catalogue.techniques.values()
            if each.fit[self.genre] == "must" and each.id not in named
        )

    def _strained(self, each: Technique, strain: Strain) -> str:
        when = f", if {strain.when}" if strain.when else ""
        rule = self.catalogue.rules.get(strain.rule, f"{strain.rule} of the writing standards")
        return f"{each.name}{when}. The standard: {_ended(rule)}"

    def care(self) -> str:
        return _bullets(
            self._strained(each, strain) for each in self.chosen for strain in each.strains
        )

    def ask(self) -> str:
        said = _bullets(
            f"{each.name}: {each.needs}."
            for each in self.chosen
            if each.needs in ("true material", "standing")
        )
        fiction = any(each.needs == "open fiction allowed" for each in self.chosen)
        return "\n\n".join(filter(None, [said, _fill(INVENTED) if fiction else ""]))


def card(profile: AuthorProfile, genre: str, catalogue: Catalogue) -> str:
    """`profile` has passed its check against `catalogue`."""
    if genre not in profile.genres:
        raise UsageRefused(
            f'The profile "{profile.title}" does not suit a {WORDS.get(genre, genre)}. '
            f"It suits a {listed(WORDS[each] for each in profile.genres)}."
        )
    made = _Card(profile, genre, catalogue)
    parts = {
        "Chapter order": made.chapter_order(),
        "Order inside a section": made.section_order(),
        "Core": made.core(),
        "Use one only where the passage needs it": made.others(),
        "Avoid": made.avoid(),
        "Required by the genre": made.required(),
        "Take care": made.care(),
        "Ask the author, never invent": made.ask(),
    }
    head = f"# Author card: {profile.title} ({WORDS[genre]})\n\n{_fill(made.opening())}\n"
    return head + "".join(f"\n## {title}\n\n{said}\n" for title, said in parts.items() if said)
