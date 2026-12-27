"""Names of a backup's files that some system could not write as they are."""

import re
import sys
import unicodedata
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier import DossierError

_WINDOWS = sys.platform == "win32"
_WHOLE = "Refusing the whole archive."
_RESERVED = re.compile(r"(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(COM|LPT)[0-9¹²³]) *(\..*)?", re.I)


def unfit(name: str, windows: bool) -> str | None:
    """Why no file may have this name, or None. `windows`: also what Windows alone refuses, or
    would write to a device or under another name.
    """
    if "\\" in name or any(unicodedata.category(char) == "Cc" for char in name):
        return "has a backslash or a control character in it"
    if windows and any(
        part.endswith((".", " ")) or re.search(r'[<>:"|?*]', part) or _RESERVED.fullmatch(part)
        for part in name.split("/")
    ):
        return "is not a name a file can have on Windows"
    return None


def refuse_unfit(name: str) -> None:
    if why := unfit(name, _WINDOWS):
        raise DossierError(f"{name!r} {why}. {_WHOLE}")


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
        f"{other!r} and {name!r} differ only in letter case, so this disk can hold only one of "
        f"them. {_WHOLE}"
    )
