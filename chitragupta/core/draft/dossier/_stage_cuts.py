"""The cuts of a skeleton in `steering.md`, where every later session reads them as never to be
written again.
"""

import re
from collections.abc import Collection, Mapping
from datetime import date
from pathlib import Path

from chitragupta.core._journal_steps import read_held, unchanged, write_draft_file
from chitragupta.core.draft.dossier_files import STEERING_MD
from chitragupta.core.draft.dossier._create import _STEERING_TEMPLATE
from chitragupta.core.draft.dossier._points_command import PointEntry, PointsReport
from chitragupta.core.draft.dossier._points_compare import normal
from chitragupta.core.draft.dossier._points_markers import LABELS
from chitragupta.core.failures import decoded

_LABEL_OF = {kind: label for label, kind in LABELS.items()}
_HEADING = "## Cut from the skeleton ({})"
_OURS = re.compile(r"^## Cut from the skeleton \(\d{4}-\d\d-\d\d\)\s*$")
_ANY_HEADING = re.compile(r"^#{1,2}\s")


def _cut_line(entry: PointEntry) -> str:
    """No backtick and no `@`: a citekey in either reads as evidence about the paper, and only a
    point was turned down.
    """
    keys = f" (cited {', '.join(entry['citekeys'])})" if entry["citekeys"] else ""
    where = f" under {entry['section']}" if entry["section"] else ""
    said = f"- {_LABEL_OF[entry['kind']]}{where}: {entry['text']}{keys}"
    return said.replace("`", "").replace("@", "").rstrip()


def _without(lines: list[str], stale: Collection[str]) -> tuple[list[str], list[str]]:
    """The lines but for the stale ones under a heading of ours, and those. A heading that loses its
    last line goes too.
    """
    kept: list[str] = []
    gone: list[str] = []
    ours: int | None = None
    before = 0
    # The last one closes the section before it, and is dropped.
    for line in [*lines, "## "]:
        said = line.rstrip()
        if _ANY_HEADING.match(line):
            left = "".join(kept[ours + 1 :]) if ours is not None else ""
            if ours is not None and len(gone) > before and not left.strip():
                del kept[ours:]
            ours, before = (len(kept) if _OURS.match(said) else None), len(gone)
        if ours is not None and said in stale:
            gone.append(said)
        else:
            kept.append(line)
    return kept[:-1], gone


def record_cuts(
    dossier: Path, report: PointsReport, also: Mapping[Path, bytes | None]
) -> tuple[list[str], list[str]]:
    """The lines added and those taken out. A cut recorded before, by an expansion that was rolled
    back, is not recorded again, and neither is one whose words another point still says. Nothing
    is written when `steering.md`, or a file in `also` the caller writes next, changed since it was
    read.
    """
    steering = dossier / STEERING_MD
    kept = read_held(steering)
    text = _STEERING_TEMPLATE if kept is None else decoded(kept, steering)
    ending = "\r\n" if "\r\n" in text else "\n"
    back = [*report["entries"], *(p["was"] for p in [*report["kept"], *report["moved"]])]
    stale = {_cut_line(entry) for entry in back}
    lines, withdrawn = _without(text.splitlines(keepends=True), stale)
    said = {normal(entry["text"]) for entry in back}
    cut = [_cut_line(one) for one in report["cut"] if normal(one["text"]) not in said]
    held = {line.rstrip() for line in lines}
    fresh = [line for line in dict.fromkeys(cut) if line.rstrip() not in held]
    after = "".join(lines).rstrip() + ending
    if fresh:
        heading = _HEADING.format(date.today().isoformat())
        after += ending.join(["", heading, "", *fresh, ""])
    unchanged({steering: kept, **also})
    if fresh or withdrawn:
        write_draft_file("The stage", steering, after.encode("utf-8"))
    return fresh, withdrawn
