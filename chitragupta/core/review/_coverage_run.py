"""How long the last filed `review coverage` run on a draft took. Kept beside the reports as
`<stem>.coverage.run.json`, a name `review files` does not list.
"""

import json
from pathlib import Path

from chitragupta.core import review
from chitragupta.core.review._paths import report_dir


def run_path(draft: Path) -> Path:
    return report_dir(draft) / f"{Path(draft).stem}.coverage.run.json"


def record(draft: Path, seconds: float) -> None:
    path = run_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = {"seconds": round(seconds, 1), "draft": Path(draft).name}
    path.write_text(json.dumps(kept) + "\n", encoding="utf-8")


def last_seconds(draft: Path) -> float | None:
    """None for another file of the stem's run: both share this record's name."""
    try:
        kept = json.loads(run_path(draft).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(kept, dict) or not review.filed_for(draft, kept):
        return None
    seconds = kept.get("seconds")
    return float(seconds) if isinstance(seconds, (int, float)) and seconds >= 0 else None
