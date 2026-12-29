"""The one write of `config.toml`."""

import stat
from pathlib import Path

from chitragupta.core import security_log
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import checks, file


def save(root: Path, edits: dict[str, str], stamp: str) -> checks.Review:
    current = file.read(root)
    if current.stamp != stamp:
        raise Refusal(f"{current.path} changed since it was read; read it again, then save")
    review = checks.review(root, current, edits)
    if review.errors:
        raise Refusal("not saved: " + "; ".join(review.errors.values()))
    # Resolved, so a linked config.toml stays a link.
    target = current.path.resolve()
    mode = stat.S_IMODE(target.stat().st_mode) if target.is_file() else None
    write_atomically(target, file.render(review.found))
    if mode is not None:
        target.chmod(mode)
    changed = [change.name for change in review.changes]
    security_log.write(root, {"event": "config_saved", "changed": changed})
    return review
