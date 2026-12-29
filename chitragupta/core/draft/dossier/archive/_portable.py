"""Names of a backup's files that some system could not write as they are."""

import re
import sys
import unicodedata
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.printable import printable

_WINDOWS = sys.platform == "win32"
_WHOLE = "Refusing the whole archive."
_WAY_OUT = "Unpack the archive elsewhere, rename the file, then pack it again."
_REFUSED = re.compile(r'[<>:"|?*\\]')
_RESERVED = re.compile(r"(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(COM|LPT)[0-9¹²³]) *(\..*)?", re.I)


def has_control(name: str) -> bool:
    return any(unicodedata.category(char) == "Cc" for char in name)


def unfit(name: str, windows: bool) -> str | None:
    """Why no file may come from a backup with this name, or None. A control character is refused
    everywhere: many commands print a file's name as it is, and it would drive the terminal. Any
    other name is judged by the system that writes it: a backslash is an ordinary letter elsewhere
    than on Windows.
    """
    if has_control(name):
        return "has a control character in its name"
    if windows and any(
        part.endswith((".", " ")) or _REFUSED.search(part) or _RESERVED.fullmatch(part)
        for part in name.split("/")
        if part != "."  # Not a name: the file is written without it.
    ):
        return "is not a name a file can have on Windows"
    return None


def quoted(name: str) -> str:
    return f"'{printable(name)}'"


def refuse_unfit(name: str) -> None:
    # Windows takes a backslash for a separator too.
    parts = re.split(r"[/\\]", name) if _WINDOWS else name.split("/")
    if not parts[0] or ".." in parts:
        raise DossierError(f"{quoted(name)} escapes the extraction directory. {_WHOLE}")
    if why := unfit(name, _WINDOWS):
        raise DossierError(f"{quoted(name)} {why}. {_WHOLE} {_WAY_OUT}")


def ignores_case(folder: Path | None = None) -> bool:
    """Whether the disk that holds content/ takes `a.md` and `A.md` for one file."""
    start = config.CONTENT_DIR if folder is None else folder
    for path in (start, *start.parents):
        other = path.with_name(path.name.swapcase()) if path.name else path
        if path.exists() and other != path:
            return other.exists() and other.samefile(path)
    return _WINDOWS


def refuse_twins(name: str, other: str) -> None:
    raise DossierError(
        f"{quoted(other)} and {quoted(name)} differ only in letter case, so this disk can hold "
        f"only one of them. {_WHOLE}"
    )
