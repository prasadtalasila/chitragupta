"""How long the last filed `review support` run on a draft took. Kept in its own file, a name
`review files` does not list, since the support report itself must stay byte-identical across runs.
"""

import json
from pathlib import Path

from chitragupta.core import review
from chitragupta.core.review._paths import report_dir


def run_path(draft: Path) -> Path:
    return report_dir(draft) / f"{Path(draft).stem}.support.run.json"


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
