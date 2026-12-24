"""Is a citekey safe to use as a filename stem? One answer, shared.

A citekey found in a draft is untrusted: `../../secret` must not read outside the content tree. The
rules are POSIX and Windows combined, so a bib that works on Linux cannot fail on Windows.
`citekey_path` is the one place a per-citekey file name is built; `tests/core/test_citekey_path.py`
fails on any other join.
"""

import re
import unicodedata
from pathlib import Path

_CITEKEY_ILLEGAL_RE = re.compile(r'[/\\:*?"<>|\x00-\x1f]')

# Reserved whatever the extension: `CON.txt` is still CON.
_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def citekey_problem(citekey: str) -> str | None:
    """A reason, so the caller can say what to rename; None if it is fine."""
    if not citekey or not citekey.strip():
        return "it is empty"
    if citekey in (".", ".."):
        return "it is a path component with a reserved meaning"
    match = _CITEKEY_ILLEGAL_RE.search(citekey)
    if match:
        char = match.group()
        shown = repr(char) if char.isprintable() else f"a control character (0x{ord(char):02x})"
        return f"it contains {shown}, which cannot appear in a filename"
    # Windows strips a trailing dot or space, so two such citekeys would collide there.
    if citekey != citekey.rstrip(". "):
        return "it ends in a dot or a space, which Windows strips from a filename"
    if citekey.split(".")[0].upper() in _WINDOWS_RESERVED:
        return f"'{citekey.split('.')[0]}' is a reserved device name on Windows"
    # An NFD key looks like its NFC twin, and macOS treats the two as one filename.
    if not unicodedata.is_normalized("NFC", citekey):
        return (
            "it is not Unicode NFC (an accent is stored as a separate character), so it looks "
            "like another key and names the same file as it on macOS"
        )
    return None


class UnsafeCitekey(ValueError):
    pass


def citekey_path(directory: Path, citekey: str, suffix: str) -> Path:
    """Raises `UnsafeCitekey`. An accepted key is one entry directly inside `directory`."""
    problem = citekey_problem(citekey)
    if problem:
        raise UnsafeCitekey(f"citekey {citekey!r} cannot name a file: {problem}")
    return directory / f"{citekey}{suffix}"


_KEY_CHAR = r"[^\s\[\](){},;@'\"`|<>:/\\*?]"


def citekey_pattern(citekey: str) -> "re.Pattern[str]":
    """The literal citekey, bounded by every character a citekey may contain, so a key never matches
    inside a longer one (`.v2`, `+`). Dots after it are sentence punctuation.
    Shared by `sync_residue` and `core/draft/dossier/_renames.py`, so a key one reports is exactly a
    key the other replaces.
    """
    return re.compile(rf"(?<!{_KEY_CHAR}){re.escape(citekey)}(?=\.*(?!{_KEY_CHAR}))")
