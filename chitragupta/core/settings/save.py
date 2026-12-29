"""The one write of `config.toml`."""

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
    write_atomically(current.path.resolve(), file.render(review.found))
    changed = [change.name for change in review.changes]
    security_log.write(root, {"event": "config_saved", "changed": changed})
    return review
