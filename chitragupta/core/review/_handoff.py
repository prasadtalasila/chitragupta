"""The file an agent hands a command in the draft's dossier, since the command policy lets no
citation onto a command line. It is deleted as soon as it is read.
"""

import json
from pathlib import Path

from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.refusals import UsageRefused


def read_draft(draft: Path) -> tuple[bytes, str]:
    """The text has the line ends the editor shows."""
    data = draft.read_bytes()
    try:
        return data, _as_read_text(data)
    except UnicodeDecodeError as exc:
        raise UsageRefused(f"{draft_relpath(draft)} is not UTF-8 text.") from exc


def waiting(draft: Path, name: str) -> bool:
    return (dossier_dir(draft) / name).is_file()


def taken(draft: Path, name: str, limit: int) -> object:
    """The file is gone before anything reads into its content."""
    path = dossier_dir(draft) / name
    try:
        if path.stat().st_size > limit:
            raise UsageRefused(f"{name} is too long: at most {limit} bytes.")
        data = path.read_bytes()
    finally:
        path.unlink()
    try:
        return json.loads(data)
    except (ValueError, RecursionError) as exc:
        raise UsageRefused(f"{name} is not JSON: {exc}") from exc
