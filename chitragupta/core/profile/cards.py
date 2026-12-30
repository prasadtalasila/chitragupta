"""The author's reader cards beside the shipped samples: list, show, check, copy, edit, delete."""

import os
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core import config, events, results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.envelope import Envelope
from chitragupta.core.failures import decoded
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.printable import printable
from chitragupta.core.profile._card import Card, Problem, parse
from chitragupta.core.refusals import Conflict, NotFound, OutsideProject, UsageRefused
from chitragupta.core.text_digest import file_digest

# Windows takes `con.md` for a device, and a project may be opened there later.
NAME = re.compile(r"(?!(?:con|prn|aux|nul|(?:com|lpt)\d)\Z)[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_NAME = 40
# The reader a draft's own `scope.md` describes, which no card may be taken for.
DRAFT_READER = "draft-reader"
OWN_TITLE = "This draft's reader"
NOT_UTF8 = "is not UTF-8 text; save it as UTF-8."


class Held(NamedTuple):
    name: str
    sample: bool
    path: Path
    text: str
    lossy: bool = False


class CardRow(TypedDict):
    name: str
    title: str
    reader: str
    sample: bool
    hides_sample: bool
    problems: int


class ProblemRow(TypedDict):
    line: int
    text: str


class CardListPayload(Envelope, results.Noted):
    cards: list[CardRow]


class CardShowPayload(Envelope, results.Noted):
    row: CardRow
    text: str
    path: str
    expect: str


class CardCheckPayload(Envelope, results.Noted):
    name: str
    problems: list[ProblemRow]


class CardWritten(Envelope, results.Noted):
    name: str
    path: str
    expect: str


def named(name: str) -> str:
    if name == DRAFT_READER:
        raise UsageRefused(
            f"`{DRAFT_READER}` stands for the reader a draft's own scope.md describes, so no card "
            "has that name. Choose another name."
        )
    if not _can_name(name):
        shown = printable(name[: MAX_NAME + 1])
        raise UsageRefused(
            f"`{shown}` cannot name a card: use lower-case letters, digits and single hyphens, "
            f"at most {MAX_NAME} characters, and no name Windows keeps for itself, such as `con`."
        )
    return name


def reader_named(name: str) -> str:
    """Whom a draft may be read as: a card, or the draft's own reader."""
    return name if name == DRAFT_READER else named(name)


def may_be_read_as(name: str) -> bool:
    """Whether `reader_named` takes it; a card that is gone counts too."""
    return name == DRAFT_READER or _can_name(name)


def stands(name: str) -> bool:
    """Whether there is such a reader now; `name` is one `may_be_read_as` takes."""
    folders = (config.READER_CARDS_DIR, config.SAMPLE_CARDS_DIR)
    return name == DRAFT_READER or any(os.path.lexists(each / f"{name}.md") for each in folders)


def _real(path: Path) -> Path:
    if path.is_symlink() or not config.resolves_inside(path, config.CONTENT_DIR):
        raise OutsideProject(
            f"{path} is a symlink or lies outside the content folder; a card is read and "
            "written only as a real file there."
        )
    return path


def _place(name: str) -> Path:
    return _real(config.READER_CARDS_DIR / f"{name}.md")


def _read(path: Path, name: str, sample: bool) -> Held:
    raw = path.read_bytes()
    try:
        return Held(name, sample, path, decoded(raw, path))
    except UnicodeDecodeError:
        return Held(name, sample, path, raw.decode("utf-8", errors="replace"), True)


def held(name: str) -> Held:
    named(name)
    own = config.READER_CARDS_DIR / f"{name}.md"
    if os.path.lexists(own):
        return _read(_real(own), name, False)
    sample = config.SAMPLE_CARDS_DIR / f"{name}.md"
    if sample.is_file():
        return _read(sample, name, True)
    raise NotFound(f"There is no card named `{name}`.")


def _said(problems: Sequence[Problem]) -> str:
    return "; ".join(f"line {each.line}: {each.text}" for each in problems)


def _problems(found: Held) -> tuple[Card, list[Problem]]:
    card, problems = parse(found.text)
    if found.lossy:
        problems = sorted([*problems, Problem(1, NOT_UTF8)])
    return card, problems


def exact(found: Held) -> Held:
    if found.lossy:
        raise UsageRefused(
            f"The card `{found.name}` {NOT_UTF8} Its text here has replacement characters, "
            "so nothing is copied or changed from it."
        )
    return found


def usable(name: str) -> tuple[Held, Card]:
    found = held(name)
    card, problems = _problems(found)
    if problems:
        raise UsageRefused(
            f"The card `{name}` has {len(problems)} problem(s) and cannot be used: "
            f"{_said(problems)}. Mend it, then run `profile card check {name}`."
        )
    return found, card


def _files(folder: Path) -> list[Path]:
    # A name that starts with a dot is a tool's own file, such as an editor's lock.
    return [
        path
        for path in sorted(folder.glob("*.md"))
        if (path.is_file() or path.is_symlink()) and not path.name.startswith(".")
    ]


def _can_name(stem: str) -> bool:
    return stem != DRAFT_READER and len(stem) <= MAX_NAME and NAME.fullmatch(stem) is not None


def _names(folder: Path) -> set[str]:
    return {path.stem for path in _files(folder) if _can_name(path.stem)}


def _note_misnamed() -> None:
    for path in _files(config.READER_CARDS_DIR):
        try:
            named(path.stem)
        except UsageRefused as refused:
            events.note(f"{printable(path.name)} is not listed: {refused}")


def _row(found: Held) -> CardRow:
    card, problems = _problems(found)
    hides = not found.sample and (config.SAMPLE_CARDS_DIR / f"{found.name}.md").is_file()
    return CardRow(
        name=found.name,
        title=card.title or found.name,
        reader=card.reader,
        sample=found.sample,
        hides_sample=hides,
        problems=len(problems),
    )


def _listed(name: str) -> CardRow | None:
    try:
        return _row(held(name))
    except OutsideProject as refused:
        events.note(f"{name}: {refused}")
        return None


def _rows() -> list[CardRow]:
    names = sorted(_names(config.READER_CARDS_DIR) | _names(config.SAMPLE_CARDS_DIR))
    return [row for name in names if (row := _listed(name))]


@results.command(Invocation("profile card list"))
def build_card_list() -> CardListPayload:
    _note_misnamed()
    return CardListPayload(cards=_rows())


def labels() -> dict[str, str]:
    """Each reader's title, and its name too while another has that title, as a copy and its sample
    do at first. The webapp's `labelOf` says the same.
    """
    titles = {DRAFT_READER: OWN_TITLE, **{row["name"]: row["title"] for row in _rows()}}
    held_by = Counter(titles.values())
    return {
        name: f"{title} ({name})" if held_by[title] > 1 else title for name, title in titles.items()
    }


@results.command(Invocation("profile card show", Positional("name")))
def build_card_show(name: str) -> CardShowPayload:
    found = held(name)
    return CardShowPayload(
        row=_row(found), text=found.text, path=str(found.path), expect=file_digest(found.path)
    )


def card_check_verdict(payload: Mapping[str, object]) -> int:
    return int(bool(payload["problems"]))


@results.command(Invocation("profile card check", Positional("name")))
def build_card_check(name: str) -> CardCheckPayload:
    problems = _problems(held(name))[1]
    return CardCheckPayload(
        name=name, problems=[ProblemRow(line=each.line, text=each.text) for each in problems]
    )


def own(name: str) -> Held:
    found = held(name)
    if found.sample:
        raise UsageRefused(
            f"`{name}` is a sample and is never changed; copy it first: "
            f"`profile card copy {name} <new-name>`."
        )
    return found


def _put(name: str, text: str) -> CardWritten:
    path = _place(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, text.encode("utf-8"))
    return CardWritten(name=name, path=str(path), expect=file_digest(path))


def free(name: str) -> str:
    try:
        held(named(name))
    except NotFound:
        return name
    raise Conflict(f"`{name}` is already the name of a card. Choose another name.")


@results.command(Invocation("profile card copy", Positional("name"), Positional("new_name")))
def build_card_copy(name: str, new_name: str) -> CardWritten:
    source = exact(held(name))
    return _put(free(new_name), source.text)


@results.command(Invocation("profile card delete", Positional("name")))
def build_card_delete(name: str) -> CardWritten:
    path = _place(own(name).name)
    expect = file_digest(path)
    path.unlink()
    return CardWritten(name=name, path=str(path), expect=expect)


def _current(name: str, expect: str | None) -> Held | None:
    try:
        found = held(name)
    except NotFound:
        found = None
    if found is not None and found.sample:
        own(name)
    if found is None and expect is not None:
        raise Conflict(f"There is no card `{name}` to save over; it was moved or deleted.")
    if found is not None and expect is None:
        raise Conflict(f"`{name}` is already the name of a card. Choose another name.")
    if found is not None and file_digest(found.path) != expect:
        raise Conflict(
            f"The card `{name}` changed since it was opened, so nothing was saved over it."
        )
    return found


def save(name: str, text: str, expect: str | None) -> CardWritten:
    named(name)
    found = _current(name, expect)
    if found is not None and found.lossy and "\ufffd" in text:
        raise UsageRefused(
            f"The card `{name}` {NOT_UTF8} The text still holds replacement characters, "
            "which would destroy what the file holds: put the lost characters back, then save."
        )
    problems = parse(text)[1]
    if problems:
        raise UsageRefused(f"The card `{name}` has problems and was not saved: {_said(problems)}.")
    return _put(name, text)
