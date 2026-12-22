"""The authorship folder as something several machines hold copies of."""

import json
from pathlib import Path

from chitragupta.core import _file_lock
from chitragupta.core._atomic_write import write_atomically

# Git's built-in union merge keeps both sides' lines; order comes from `prev`.
# What is ignored is one machine's own, and would conflict at every merge.
_GIT_FILES = {
    ".gitattributes": "journal/*.jsonl merge=union\n",
    ".gitignore": "labels.json\nhead.*\nopen.json\n.lock\n",
}
# Never shared: they describe a run and a lock on this machine.
MACHINE_FILES = ("open.json", ".lock")


def write_git_files(folder: Path) -> None:
    for name, text in _GIT_FILES.items():
        if not (folder / name).exists():
            write_atomically(folder / name, text.encode("utf-8"))


def _identified(raw: bytes) -> dict[str, bytes]:
    found: dict[str, bytes] = {}
    for line in raw.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and "id" in entry:
            found.setdefault(str(entry["id"]), line)
    return found


def join_lines(path: Path, incoming: bytes) -> int:
    """Adds the entries of another copy of this journal file that it lacks."""
    with _file_lock.held(path.parent.parent / ".lock"):
        held = path.read_bytes()
        known = _identified(held)
        new = [line for name, line in _identified(incoming).items() if name not in known]
        if new:
            gap = b"" if not held or held.endswith(b"\n") else b"\n"
            write_atomically(path, held + gap + b"\n".join(new) + b"\n")
    return len(new)
