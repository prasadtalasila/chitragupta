"""Names of a backup's files that some system could not write as they are."""

import re
import sys
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.printable import printable

_WINDOWS = sys.platform == "win32"
_WHOLE = "Refusing the whole archive."
_WAY_OUT = "Unpack the archive elsewhere, rename the file, then pack it again."
_REFUSED = re.compile(r'[<>:"|?*\\\x00-\x1f\x7f-\x9f]')
_RESERVED = re.compile(r"(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(COM|LPT)[0-9¹²³]) *(\..*)?", re.I)


def unfit(name: str, windows: bool) -> str | None:
    """Why no file may have this name, or None. A name is judged by the system that writes it:
    elsewhere than on Windows a backslash or a control character is an ordinary one.
    """
    if "\0" in name:
        return "is not a file name"
    if windows and any(
        part.endswith((".", " ")) or _REFUSED.search(part) or _RESERVED.fullmatch(part)
        for part in name.split("/")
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
        out = f" {_WAY_OUT}" if _WINDOWS else ""
        raise DossierError(f"{quoted(name)} {why}. {_WHOLE}{out}")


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
