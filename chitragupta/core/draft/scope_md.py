"""The one reader and writer of a dossier's `scope.md`. Beside `dossier/`, not in it: `style/` and
`render_output/` read it too, and importing a module of that package runs the package's `__init__`.
"""

import re
from collections.abc import Callable, Collection
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import overlay
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier_files import SCOPE_MD, DossierError, dossier_dir
from chitragupta.core.failures import decoded
from chitragupta.core.journal import write_unchanged
from chitragupta.core.markup._prose_lines import fence
from chitragupta.core.markup.structure import COMMENT
from chitragupta.core.refusals import Conflict
from chitragupta.core.wording import ending_of

# After a lone `\r` too, where `read_text` ends a line and a text of the raw bytes does not.
_LINE_START = r"(?:^|(?<=\r))"
_SECTION = re.compile(rf"{_LINE_START}## ", re.MULTILINE)
_GLOSSARY = re.compile(r"^## Glossary[ \t]*$", re.MULTILINE)
_FIELD = re.compile(r"^-[ \t]+(?P<key>[a-z_.]+):[ \t]*(?P<value>.*?)[ \t]*$")
_ITEM = re.compile(r"^[ \t]+[-*+][ \t]+(?P<item>.*?)[ \t]*$")

# Never `\s`, which would take the value from the next line.
_GAP = r"[^\S\r\n]"
# Where `str.splitlines` ends a line.
_BREAK = "\\n\\r\\v\\f\\x1c-\\x1e\\x85\\u2028\\u2029"


def _indented_too(key: str) -> re.Pattern[str]:
    return re.compile(
        rf"(?:\A|(?<=[{_BREAK}]))[^\S{_BREAK}]*(?P<bullet>- {key}:(?P<value>[^{_BREAK}]*))"
    )


def _at_margin(bullet: str) -> re.Pattern[str]:
    return re.compile(rf"{_LINE_START}(?P<bullet>{bullet}(?P<value>[^\r\n]*))", re.MULTILINE)


# The bullet each key is read from: the first that matches. They differ in the space they allow.
_READ = {
    "genre": _indented_too("genre"),
    "language": _indented_too("language"),
    "style": _indented_too("style"),
    "draft": _indented_too("draft"),
    "stage": _at_margin(r"-[ \t]*stage:"),
    "collection": _at_margin("- collection:"),
    "corpus": re.compile(
        rf"^(?P<bullet>-{_GAP}*corpus:{_GAP}*(?P<value>\d+{_GAP}+citekeys?,{_GAP}*digest{_GAP}*"
        r"`?[0-9a-f]+`?))",
        re.MULTILINE,
    ),
    "draft digest": _at_margin(rf"-{_GAP}*draft digest:"),
    "figure-conventions": _at_margin("- figure-conventions:"),
}

# The bullet a change of each key replaces.
_CHANGED = {
    "language": _at_margin("- language:"),
    "style": _at_margin("- style:"),
    "figure-conventions": _READ["figure-conventions"],
    "stage": _READ["stage"],
    "draft digest": _READ["draft digest"],
}

_CORPUS = re.compile(r"(\d+)\s+citekeys?,\s*digest\s*`?([0-9a-f]+)`?")
_DIGEST = re.compile(r"`([0-9a-f]{12})`")


def header_end(text: str) -> int:
    """Where the header bullets end: a `- key:` bullet under a `##` section is the author's."""
    found = _SECTION.search(text)
    return found.start() if found else len(text)


def _end_for(text: str, key: str) -> int:
    # The one key read below the header too: `stamp` adds its line at the end of an older file, so
    # drafts hold their only baseline there.
    return len(text) if key == "draft digest" else header_end(text)


def value_in(text: str, key: str) -> str | None:
    """`""` for an empty bullet, None for no bullet."""
    found = _READ[key].search(text, 0, _end_for(text, key))
    return found.group("value").strip() if found else None


def in_header(text: str, line: str) -> str:
    """`line` as the last of the header."""
    end, ending = header_end(text), ending_of(text)
    head, rest = text[:end].rstrip(), text[end:]
    return "".join([head, ending * 2 if head else "", line, ending, ending if rest else "", rest])


def with_line(text: str, key: str, line: str, place: Callable[[str, str], str]) -> str:
    """The key's bullet replaced by `line`, or `line` put where `place` puts it; where the key's
    reader would not find it there, the bullet it does read is replaced, or the header gets it.
    """
    changed = _CHANGED[key].search(text, 0, _end_for(text, key))
    if changed:
        written = text[: changed.start()] + line + text[changed.end() :]
    else:
        written = place(text, line)
    if value_in(written, key) == line.partition(":")[2].strip():
        return written
    read = _READ[key].search(text, 0, _end_for(text, key))
    if read:
        return text[: read.start("bullet")] + line + text[read.end("bullet") :]
    return in_header(text, line)


class Held(NamedTuple):
    """One read of the file. `text` keeps its line ends, which `read_text` and `write_text` would
    change, and `raw` is what a save compares with the file.
    """

    path: Path
    raw: bytes
    text: str

    def lf(self) -> str:
        return self.text.replace("\r\n", "\n")

    def save(self, what: str, text: str) -> bytes:
        """The bytes written."""
        raw = text.encode("utf-8")
        write_unchanged(what, self.path, self.raw, raw)
        return raw

    def save_lf(self, what: str, text: str) -> None:
        self.save(what, text.replace("\n", ending_of(self.text)))


def hold(dossier: Path, raw: bytes | None = None) -> Held:
    """`raw`: the bytes a caller read earlier, so an edit since then is refused."""
    path = dossier / SCOPE_MD
    held = path.read_bytes() if raw is None else raw
    return Held(path, held, decoded(held, path))


def put_back(dossier: Path, raw: bytes, written: bytes) -> None:
    """After a failure, `raw` again in place of what the same command wrote; what someone saved
    since is kept. Raises nothing, or it would hide the error that undid the command.
    """
    path = dossier / SCOPE_MD
    with suppress(OSError):
        if path.read_bytes() == written:
            write_atomically(path, raw)


def text_of(dossier: Path) -> str:
    """Empty for no file."""
    path = dossier / SCOPE_MD
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def recorded(dossier: Path, key: str) -> str | None:
    """None for no file, no line or no value."""
    return value_in(text_of(dossier), key) or None


def recorded_genre(dossier: Path) -> str | None:
    return recorded(dossier, "genre")


def recorded_style(dossier: Path) -> str | None:
    return recorded(dossier, "style")


def recorded_collection(dossier: Path) -> str:
    """Empty for none or the whole corpus."""
    value = recorded(dossier, "collection") or ""
    return "" if value.startswith("(") else value


def recorded_corpus(dossier: Path) -> tuple[int, str] | None:
    """(citekey count, digest) as recorded at draft time. None in a hand-written dossier without
    the line, which just loses the drift check.
    """
    found = _CORPUS.match(recorded(dossier, "corpus") or "")
    return (int(found.group(1)), found.group(2)) if found else None


def recorded_draft_digest(dossier: Path) -> str | None:
    """None when there is no baseline; any other shape of value is none, never an error."""
    found = _DIGEST.search(recorded(dossier, "draft digest") or "")
    return found.group(1) if found else None


def language_of(draft: Path) -> str | None:
    """None covers no dossier, no `language:` line, and `init`'s "not settled" placeholder: each
    means nobody chose a dialect. A tag no rule exists for is returned too.
    """
    try:
        value = recorded(dossier_dir(draft), "language") or ""
    except DossierError:
        return None  # a draft outside content/ has no dossier path to compute
    # Matched by prefix, as the placeholder contains real tags and "not" itself passes for a
    # BCP-47 subtag.
    if not value or value.lower().startswith("not settled"):
        return None
    return value.split()[0]


def require_own_dossier(draft: Path) -> None:
    """`a.md` and `a.tex` in one folder map to one dossier; its `- draft:` line names the file it is
    of, compared by name alone as review reports are. A dossier naming none is anyone's.
    """
    target = dossier_dir(draft)
    named = recorded(target, "draft")
    owner = re.split(r"[\\/]", named)[-1] if named else None
    if owner is not None and owner != Path(draft).name:
        raise Conflict(
            f"{target} is the dossier of {owner}, and {Path(draft).name} would share it: a "
            "dossier is named by the draft's stem alone. Nothing was written. Rename one of the "
            "two drafts to give each its own dossier."
        )


def fields(text: str) -> dict[str, tuple[str, list[str]]]:
    """Each header bullet's value and its indented items; the last bullet of a key wins. Unlike
    `value_in` it leaves comments out, so a `##` or a bullet in one does not count.
    """
    found: dict[str, tuple[str, list[str]]] = {}
    current: list[str] | None = None
    for line in COMMENT.sub("", text).splitlines():
        if line.startswith("## "):
            break
        field, item = _FIELD.match(line), _ITEM.match(line)
        if field:
            current = []
            found[field.group("key")] = (field.group("value"), current)
        elif item and current is not None:
            current.append(item.group("item"))
        elif line.strip():
            current = None
    return found


def uncommented(text: str) -> str:
    return COMMENT.sub("", text).strip()


class Section(NamedTuple):
    # Every row of the file without its line end; one inside a comment or a code block is blank.
    seen: list[str]
    # Its heading's row, and the row after its last.
    first: int
    end: int


# On each row that only goes on with a comment, while the comments are taken out.
_GOES_ON = "\0"


def described_rows(text: str) -> list[str | None]:
    """Each row without its line end and its comments; None for one a comment above goes on over."""
    text = COMMENT.sub(lambda m: f"\n{_GOES_ON}" * m.group(0).count("\n"), text)
    rows = [row.removesuffix("\r") for row in text.split("\n")]
    return [None if row == _GOES_ON else row.replace(_GOES_ON, "") for row in rows]


def _fenced(given: list[str]) -> tuple[list[str], int | None]:
    """The rows, blank in a code block, and the row where one opens that is not closed."""
    rows, mark, opened = [], None, 0
    for number, line in enumerate(given):
        was, mark = mark, fence(mark, line)
        if was is None:
            opened = number
        rows.append(line if was is None and mark is None else "")
    return rows, opened if mark else None


def _given(text: str) -> list[str]:
    return [(row or "").rstrip() for row in described_rows(text.removeprefix("\ufeff"))]


def _seen(text: str) -> tuple[list[str], int | None]:
    """A code block that is not closed ends at the next `## ` heading, so that it hides no section
    but its own. The first such block's row is given too.
    """
    given, seen, first = _given(text), [], None
    while True:
        rows, opened = _fenced(given[len(seen) :])
        if opened is None:
            return seen + rows, first
        opened += len(seen)
        first = opened if first is None else first
        after = (row for row in range(opened, len(given)) if given[row].startswith("## "))
        seen += rows[: next(after, len(given)) - len(seen)]


def left_open(text: str, heading: str) -> int | None:
    """The line, from 1, of a code block that is not closed and opens above the end of `heading`'s
    section, where Markdown would hide the heading or what is written under it.
    """
    opened, found = _seen(text)[1], section_rows(text, heading)
    if opened is None or f"## {heading}" not in _given(text):
        return None
    return opened + 1 if found is None or opened < found.end else None


def section_rows(text: str, heading: str) -> Section | None:
    seen = _seen(text)[0]
    first = next((row for row, line in enumerate(seen) if line == f"## {heading}"), None)
    if first is None:
        return None
    after = (row for row in range(first + 1, len(seen)) if seen[row].startswith("## "))
    return Section(seen, first, next(after, len(seen)))


def section_text(text: str, heading: str, without: Collection[int] = ()) -> str:
    """`""` when it is missing or unfilled. `without`: rows of the file to leave out."""
    found = section_rows(text, heading)
    if found is None:
        return ""
    rows = described_rows(text)
    kept = (rows[row] for row in range(found.first + 1, found.end) if row not in without)
    return "\n".join(row for row in kept if row is not None).strip()


def glossary_section(text: str) -> tuple[int, str] | None:
    """HTML comments are blanked, not removed, so line numbers stay the file's own."""
    text = COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    heading = _GLOSSARY.search(text)
    if not heading:
        return None
    end = _SECTION.search(text, heading.end())
    first_line = text.count("\n", 0, heading.end()) + 1
    return first_line, text[heading.end() + 1 : end.start() if end else len(text)]


def glossary_of(dossier: Path) -> tuple[int, str] | None:
    """As a planned write would leave it, for a check that runs before the write."""
    path = dossier / SCOPE_MD
    return glossary_section(overlay.read(path)) if overlay.is_file(path) else None


def is_digest_line(line: str) -> bool:
    """`dossier stamp` may append its line inside `## Glossary`: metadata, not a term."""
    return _READ["draft digest"].match(line) is not None
