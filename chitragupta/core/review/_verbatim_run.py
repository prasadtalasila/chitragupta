"""When the last filed full `review verbatim scan` ran and how long it took. Kept beside the reports
as `<stem>.verbatim.run.json`, a name `review files` does not list.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from chitragupta.core import review
from chitragupta.core.review._paths import report_dir


def run_path(draft: Path) -> Path:
    return report_dir(draft) / f"{Path(draft).stem}.verbatim.run.json"


def record(draft: Path, seconds: float) -> None:
    path = run_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    kept = {"at": at, "seconds": round(seconds, 1), "draft": Path(draft).name}
    path.write_text(json.dumps(kept) + "\n", encoding="utf-8")


def last(draft: Path) -> tuple[str | None, float | None]:
    """Nothing for another file of the stem's run: both share this record's name."""
    try:
        kept = json.loads(run_path(draft).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, None
    if not isinstance(kept, dict) or not review.filed_for(draft, kept):
        return None, None
    at, seconds = kept.get("at"), kept.get("seconds")
    if not isinstance(at, str) or not isinstance(seconds, (int, float)) or seconds < 0:
        return None, None
    return at, float(seconds)
