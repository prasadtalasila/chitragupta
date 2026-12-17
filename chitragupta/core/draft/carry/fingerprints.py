"""The SHA-256 fingerprints a carry plan holds: of each file it read, and
of the plan itself, so an apply can refuse a plan other than the one shown."""

import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING

from chitragupta.core.draft.carry import math_rows, report
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    OUTLINE_MD,
    REJECTED_MD,
    SCOPE_MD,
    dossier_dir,
    draft_relpath,
)

if TYPE_CHECKING:
    from chitragupta.core.draft.carry.plan import CarryPlan

# A `revisions.md` entry's date is the day it is written, so a plan shown
# before midnight and applied after it is still the plan shown.
_DATED = re.compile(r"^## \d{4}-\d{2}-\d{2} -- ", re.MULTILINE)


def digest_of(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest(path: Path) -> str:
    return digest_of(path.read_bytes()) if path.is_file() else ""


def plan_digest(plan: "CarryPlan") -> str:
    """One digest of everything the plan would do, so an apply can refuse
    a plan that is not the one the person was shown."""
    held = {
        "text": plan.text,
        "writes": {draft_relpath(p): digest_of(raw) for p, raw in plan.writes.items()},
        "created": sorted(draft_relpath(path) for path in plan.created),
        "appends": {draft_relpath(p): _DATED.sub("## ", text) for p, text in plan.appends.items()},
        "choices": plan.choices,
        "spec": digest_of(plan.spec_edit[2].encode("utf-8")) if plan.spec_edit else None,
    }
    return hashlib.sha256(json.dumps(held, sort_keys=True).encode("utf-8")).hexdigest()


def expected(plan: "CarryPlan", read: list[Path]) -> None:
    folders = [dossier_dir(plan.source), dossier_dir(plan.target)]
    named = [EVIDENCE_MD, SCOPE_MD, OUTLINE_MD, math_rows.MAPPING_FILENAME]
    judged = [folders[1] / REJECTED_MD, folders[1] / report.PROVENANCE_JSON]
    outline = [plan.spec_edit[0]] if plan.spec_edit else []
    seen = [plan.source, plan.target, *(f / n for f in folders for n in named), *judged, *outline]
    for path in [*seen, *read, *plan.writes, *plan.appends]:
        plan.expect[draft_relpath(path)] = digest(path)
