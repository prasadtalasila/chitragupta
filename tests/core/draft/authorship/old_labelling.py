import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from chitragupta.core.markup.code_regions import blank_latex_verbatim
from chitragupta.core.markup._markdown_inert import blank

BEFORE_FIRST_HEADING = "(before the first heading)"

_MD_NOT_PROSE = re.compile(
    r"https?://\S+|\$\$.*?\$\$|\$[^$\n]+\$|\[[^\]\n]*@[^\]\n]*\]|(?<![\w@])@[\w:.-]+|<!--.*?-->",
    re.DOTALL,
)
_TEX_NOT_PROSE = re.compile(
    r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath)(\*?)\}.*?\\end\{\1\2\}"
    r"|(?<!\\)%[^\n]*|\$\$.*?\$\$|\$[^$\n]+\$|\\\[.*?\\\]|\\\(.*?\\\)"
    r"|\\(?:cite\w*|ref|eqref|label|input|include|begin|end)\*?(?:\[[^\]]*\])*\{[^}]*\}"
    r"|\\[A-Za-z]+\*?",
    re.DOTALL,
)
_WORD = re.compile(r"[^\W_](?:[\w'’-]*[^\W_])?")
_MD_HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t#]*$", re.MULTILINE)
_TEX_HEADING = re.compile(r"\\(?:chapter|section|subsection|subsubsection)\*?\{([^}]*)\}")


@dataclass(frozen=True)
class Word:
    text: str
    start: int
    end: int


def _blanked(pattern: re.Pattern, text: str) -> str:
    return pattern.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), text)


def prose_of(text: str, is_tex: bool) -> str:
    if is_tex:
        return _blanked(_TEX_NOT_PROSE, blank_latex_verbatim(text))
    return _blanked(_MD_NOT_PROSE, blank(text))


def words(text: str, is_tex: bool) -> list[Word]:
    return [
        Word(match.group(), match.start(), match.end())
        for match in _WORD.finditer(prose_of(text, is_tex))
    ]


def headings(text: str, is_tex: bool) -> list[tuple[int, str]]:
    found = _TEX_HEADING.finditer(text) if is_tex else _MD_HEADING.finditer(blank(text))
    source = _TEX_HEADING if is_tex else _MD_HEADING
    return [
        (match.start(), " ".join(source.match(text, match.start()).group(1).split()))
        for match in found
    ]


def section_at(marks: list[tuple[int, str]], offset: int) -> str:
    found = BEFORE_FIRST_HEADING
    for start, title in marks:
        if start > offset:
            break
        found = title
    return found


PERSON = None


@dataclass(frozen=True)
class Origin:
    run: str
    section: str


@dataclass
class State:
    text: str
    fingerprint: str
    step: str | None
    is_tex: bool
    words: list[Word] = field(init=False)

    def __post_init__(self) -> None:
        self.words = words(self.text, self.is_tex)


@dataclass
class Attributed:
    labels: list[Origin | None]
    written: dict[Origin, int]


def _inserted(state: State, positions: range, step: str) -> list[Origin]:
    marks = headings(state.text, state.is_tex)
    return [Origin(step, section_at(marks, state.words[i].start)) for i in positions]


def _next(old: State, labels: list, new: State, written: dict[Origin, int]) -> list:
    matcher = SequenceMatcher(
        None, [w.text for w in old.words], [w.text for w in new.words], autojunk=False
    )
    out: list[Origin | None] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            out += labels[i1:i2]
        elif new.step is PERSON:
            out += [PERSON] * (j2 - j1)
        else:
            made = _inserted(new, range(j1, j2), new.step)
            for origin in made:
                written[origin] = written.get(origin, 0) + 1
            out += made
    return out


def attribute(states: list[State]) -> Attributed:
    seen: dict[str, list] = {}
    labels: list[Origin | None] = []
    written: dict[Origin, int] = {}
    previous = State("", "", PERSON, False)
    for state in states:
        restored = state.step is PERSON and state.fingerprint != previous.fingerprint
        if restored and state.fingerprint in seen:
            labels = list(seen[state.fingerprint])
        else:
            labels = _next(previous, labels, state, written)
        seen[state.fingerprint] = labels
        previous = state
    return Attributed(labels, written)
