"""`dossier status --steps`'s text: the checklist the webapp's rail draws."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier._status_entries import StepsEntry

STAGE_MARKS = {"done": "[x]", "current": "[>]", "pending": "[ ]", "not_used": "[-]"}
FILLED_MARK = "[/]"
FILLED_SUFFIX = ", filled in, not run yet"
TASK_MARKS = {
    "done": "[x]",
    "pending": "[ ]",
    "not_used": "[-]",
    "unrecorded": "[~]",
    "unknown": "[?]",
}


def steps_lines(entry: StepsEntry) -> Iterator[Line]:
    yield out(f"Steps: {entry['draft'] or entry['dossier']} ({entry['genre']})\n")
    if entry["reason"]:
        yield out(f"{entry['reason']}\n")
    if entry["stage"]:
        yield out(f"Stage: {entry['stage']}\n")
    if entry["next"]:
        yield out(f"Next: {entry['next']['said']}\n")
    for number, stage in enumerate(entry["stages"], start=1):
        state = stage["state"].replace("_", " ")
        mark = STAGE_MARKS[stage["state"]]
        if stage["filled"] and stage["state"] != "done":
            mark, state = FILLED_MARK, f"{state}{FILLED_SUFFIX}"
        yield out(f"{mark} {number}. {stage['label']}, {state}\n")
        for task in stage["tasks"]:
            yield out(f"    {TASK_MARKS[task['state']]} {task['label']} -- {task['evidence']}\n")
            if task["commands"]:
                yield out(f"        runs: {', '.join(task['commands'])}\n")
