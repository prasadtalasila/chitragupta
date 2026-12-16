"""How long the last filed `review support` run on a draft took, so the
webapp's Run support… can say what to expect. Kept beside the reports as
`<stem>.support.run.json`, a name `review files` does not list, since the
support report itself must stay byte-identical across runs."""

import json
from pathlib import Path

from chitragupta.core.review._paths import report_dir


def run_path(draft: Path) -> Path:
    return report_dir(draft) / f"{Path(draft).stem}.support.run.json"


def record(draft: Path, seconds: float) -> None:
    path = run_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"seconds": round(seconds, 1)}) + "\n", encoding="utf-8")


def last_seconds(draft: Path) -> float | None:
    try:
        seconds = json.loads(run_path(draft).read_text(encoding="utf-8")).get("seconds")
    except (OSError, ValueError, AttributeError):
        return None
    return float(seconds) if isinstance(seconds, (int, float)) and seconds >= 0 else None
