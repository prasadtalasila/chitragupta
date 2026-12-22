"""When the last filed full `review verbatim scan` ran and how long it
took, so the webapp's Run verbatim... can say what to expect and how old
the restatements are. Kept beside the reports as `<stem>.verbatim.run.json`,
a name `review files` does not list."""

import json
from datetime import datetime, timezone
from pathlib import Path

from chitragupta.core.review._paths import report_dir


def run_path(draft: Path) -> Path:
    return report_dir(draft) / f"{Path(draft).stem}.verbatim.run.json"


def record(draft: Path, seconds: float) -> None:
    path = run_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.write_text(json.dumps({"at": at, "seconds": round(seconds, 1)}) + "\n", encoding="utf-8")


def last(draft: Path) -> tuple[str | None, float | None]:
    try:
        kept = json.loads(run_path(draft).read_text(encoding="utf-8"))
        at, seconds = kept.get("at"), kept.get("seconds")
    except (OSError, ValueError, AttributeError):
        return None, None
    if not isinstance(at, str) or not isinstance(seconds, (int, float)) or seconds < 0:
        return None, None
    return at, float(seconds)
