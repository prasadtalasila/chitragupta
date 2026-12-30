from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import SKELETON
from tests._ledger_items import add_item

SYNC = "sample_dt_sync_2023"
OVERVIEW = "sample_dt_overview_2024"
INTEROP = "sample_std_interop_2021"
KEYS = (SYNC, OVERVIEW, INTEROP)

SURVEY = f"""# Twin standards

## Why Twins Need Standards

**Point:** Interoperability has levels, and each fails in its own way.
A field guide lists them [@{INTEROP}].

**Point:** A shadow is not a twin.
The taxonomy separates the two [@{OVERVIEW}].

**Figure idea:** The levels as a ladder.

## Keeping State

**Point:** Staleness is a budget.
A strategy sets it from the decision [@{SYNC}].
"""


def dossier_with(name: str, genre: str, keys=KEYS) -> Path:
    draft = config.DRAFTS_DIR / name
    draft.parent.mkdir(parents=True, exist_ok=True)
    dossier.init(draft, genre)
    evidence = dossier.dossier_dir(draft) / "evidence.md"
    evidence.write_text("".join(f"## `{key}`\n\nclaim: x\n\n" for key in keys), encoding="utf-8")
    for key in KEYS:
        add_item(key)
    return draft


def skeleton(text: str = SURVEY, name: str = "topic/survey.md", genre: str = "survey") -> Path:
    draft = dossier_with(name, genre)
    draft.write_text(text, encoding="utf-8")
    return draft


def set_line(draft: Path, stage: str) -> None:
    scope = dossier.dossier_dir(draft) / "scope.md"
    text = scope.read_text(encoding="utf-8")
    scope.write_text(text.replace("- draft:", f"- stage: {stage}\n- draft:", 1), encoding="utf-8")


def baselined(text: str = SURVEY, **where) -> Path:
    draft = skeleton(text, **where)
    set_line(draft, "skeleton")
    take(draft, trigger=SKELETON, label="skeleton", with_dossier=True)
    return draft


def edit(draft: Path, old: str, new: str) -> None:
    text = draft.read_text(encoding="utf-8")
    assert old in text
    draft.write_text(text.replace(old, new, 1), encoding="utf-8")
