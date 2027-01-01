"""Named files of the author's beside the shipped samples of one kind. An author's file hides the
sample of its name, and a sample is never changed.
"""

import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import config, events
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.failures import decoded
from chitragupta.core.printable import printable
from chitragupta.core.refusals import Conflict, NotFound, OutsideProject, UsageRefused
from chitragupta.core.text_digest import file_digest

# Windows takes `con.md` for a device, and a project may be opened there later.
NAME = re.compile(r"(?!(?:con|prn|aux|nul|(?:com|lpt)\d)\Z)[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_NAME = 40
NOT_UTF8 = "is not UTF-8 text; save it as UTF-8."


class Held(NamedTuple):
    name: str
    sample: bool
    path: Path
    text: str
    lossy: bool = False


class Written(NamedTuple):
    name: str
    path: str
    expect: str


@dataclass(frozen=True)
class Store:
    """`noun` and `verb` name the kind in a refusal: "card" and "profile card". The folders are
    asked for each time, since a test or a reload moves them.
    """

    noun: str
    verb: str
    suffix: str
    folder: Callable[[], Path]
    samples: Callable[[], Path]
    # A name no file may have, and why.
    reserved: Mapping[str, str] = field(default_factory=dict)
    # Files of another kind that stand in the folder, so their absence from a list says nothing.
    others: frozenset[str] = frozenset()

    @property
    def one(self) -> str:
        return f"{'an' if self.noun[0] in 'aeiou' else 'a'} {self.noun}"

    def can_name(self, stem: str) -> bool:
        return (
            stem not in self.reserved and len(stem) <= MAX_NAME and NAME.fullmatch(stem) is not None
        )

    def named(self, name: str) -> str:
        if name in self.reserved:
            raise UsageRefused(f"{self.reserved[name]} Choose another name.")
        if not self.can_name(name):
            shown = printable(name[: MAX_NAME + 1])
            raise UsageRefused(
                f"`{shown}` cannot name {self.one}: use lower-case letters, digits and single "
                f"hyphens, at most {MAX_NAME} characters, and no name Windows keeps for itself, "
                "such as `con`."
            )
        return name

    def stands(self, name: str) -> bool:
        folders = (self.folder(), self.samples())
        return any(os.path.lexists(each / f"{name}{self.suffix}") for each in folders)

    def _real(self, path: Path) -> Path:
        if path.is_symlink() or not config.resolves_inside(path, config.CONTENT_DIR):
            raise OutsideProject(
                f"{path} is a symlink or lies outside the content folder; {self.one} is read "
                "and written only as a real file there."
            )
        return path

    def _own_path(self, name: str) -> Path:
        return self.folder() / f"{name}{self.suffix}"

    def held(self, name: str) -> Held:
        self.named(name)
        mine = self._own_path(name)
        if os.path.lexists(mine):
            return _read(self._real(mine), name, False)
        sample = self.samples() / f"{name}{self.suffix}"
        if sample.is_file():
            return _read(sample, name, True)
        raise NotFound(f"There is no {self.noun} named `{name}`.")

    def exact(self, found: Held) -> Held:
        if found.lossy:
            raise UsageRefused(
                f"The {self.noun} `{found.name}` {NOT_UTF8} Its text here has replacement "
                "characters, so nothing is copied or changed from it."
            )
        return found

    def _files(self, folder: Path) -> list[Path]:
        # A name that starts with a dot is a tool's own file, such as an editor's lock.
        return [
            path
            for path in sorted(folder.glob(f"*{self.suffix}"))
            if (path.is_file() or path.is_symlink())
            and not path.name.startswith(".")
            and path.name not in self.others
        ]

    def names(self) -> list[str]:
        """A file whose name cannot be used is said and left out."""
        for path in self._files(self.folder()):
            try:
                self.named(path.stem)
            except UsageRefused as refused:
                events.note(f"{printable(path.name)} is not listed: {refused}")
        return self.listed()

    def listed(self) -> list[str]:
        stems = {
            path.stem for folder in (self.folder(), self.samples()) for path in self._files(folder)
        }
        return sorted(stem for stem in stems if self.can_name(stem))

    def hides_sample(self, found: Held) -> bool:
        return not found.sample and (self.samples() / f"{found.name}{self.suffix}").is_file()

    def own(self, name: str) -> Held:
        found = self.held(name)
        if found.sample:
            raise UsageRefused(
                f"`{name}` is a sample and is never changed; copy it first: "
                f"`{self.verb} copy {name} <new-name>`."
            )
        return found

    def put(self, name: str, text: str) -> Written:
        path = self._real(self._own_path(name))
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(path, text.encode("utf-8"))
        return Written(name, str(path), file_digest(path))

    def free(self, name: str) -> str:
        try:
            self.held(self.named(name))
        except NotFound:
            return name
        raise Conflict(f"`{name}` is already the name of {self.one}. Choose another name.")

    def copy(self, name: str, new_name: str) -> Written:
        source = self.exact(self.held(name))
        return self.put(self.free(new_name), source.text)

    def delete(self, name: str) -> Written:
        path = self._real(self._own_path(self.own(name).name))
        expect = file_digest(path)
        path.unlink()
        return Written(name, str(path), expect)

    def may_save(self, name: str, text: str, expect: str | None) -> None:
        """Refuses a text that would go over a sample, or over a file changed since it was read."""
        self.named(name)
        found = self._over(name, expect)
        if found is not None and found.lossy and "\ufffd" in text:
            raise UsageRefused(
                f"The {self.noun} `{name}` {NOT_UTF8} The text still holds replacement "
                "characters, which would destroy what the file holds: put the lost characters "
                "back, then save."
            )

    def _over(self, name: str, expect: str | None) -> Held | None:
        try:
            found = self.held(name)
        except NotFound:
            found = None
        if found is not None and found.sample:
            self.own(name)
        if found is None and expect is not None:
            raise Conflict(
                f"There is no {self.noun} `{name}` to save over; it was moved or deleted."
            )
        if found is not None and expect is None:
            raise Conflict(f"`{name}` is already the name of {self.one}. Choose another name.")
        if found is not None and file_digest(found.path) != expect:
            raise Conflict(
                f"The {self.noun} `{name}` changed since it was opened, so nothing was saved "
                "over it."
            )
        return found


def _read(path: Path, name: str, sample: bool) -> Held:
    raw = path.read_bytes()
    try:
        return Held(name, sample, path, decoded(raw, path))
    except UnicodeDecodeError:
        return Held(name, sample, path, raw.decode("utf-8", errors="replace"), True)
