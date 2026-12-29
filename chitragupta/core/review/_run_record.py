"""How long the last filed run of an aid on a draft took. Kept beside the reports as
`<stem>.<aid>.run.json`, a name `review files` does not list, since a report itself must stay
byte-identical across runs.
"""

import json
from pathlib import Path

from chitragupta.core import review
from chitragupta.core.review._paths import report_dir


def run_path(draft: Path, aid: str) -> Path:
    return report_dir(draft) / f"{Path(draft).stem}.{aid}.run.json"


def record(draft: Path, aid: str, seconds: float, **first: str) -> None:
    path = run_path(draft, aid)
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = {**first, "seconds": round(seconds, 1), "draft": Path(draft).name}
    path.write_text(json.dumps(kept) + "\n", encoding="utf-8")


def read(draft: Path, aid: str) -> dict:
    """Empty for another file of the stem's run: both share this record's name."""
    try:
        kept = json.loads(run_path(draft, aid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) and review.filed_for(draft, kept) else {}


def last_seconds(draft: Path, aid: str) -> float | None:
    seconds = read(draft, aid).get("seconds")
    return float(seconds) if isinstance(seconds, (int, float)) and seconds >= 0 else None
