"""How a retention report reads: its JSON payload and its Markdown."""

from bisect import bisect_right
from collections import Counter
from pathlib import Path

from chitragupta.core import review
from chitragupta.core.draft.dossier._versions import AGENT_RUN, Snapshot
from chitragupta.core.review._retention_attribute import Attributed, State
from chitragupta.core.review._retention_words import headings

COUNTED = (
    "Words count as an agent run's only when a checkpoint shows that run wrote them; "
    "everything else counts as yours, including agent edits made outside a skill "
    "and corpus-reviser runs, which take no start checkpoint."
)
NO_RUNS = (
    "No agent-run checkpoints yet. A skill takes them when it opens and when it "
    "closes with `draft tokens mark`, and the webapp takes them at each agent turn."
)


def doer(snap: Snapshot) -> str:
    return snap.skill or f"webapp turn ({snap.harness or 'unknown harness'})"


def percent(kept: int, written: int) -> int:
    return round(kept * 100 / written) if written else 0


def section_order(live: State, written: dict) -> list[str]:
    now = [title for _, title in headings(live.text, live.is_tex)]
    gone = [origin.section for origin in written if origin.section not in now]
    return list(dict.fromkeys([*now, *gone]))


def _rows(attributed: Attributed, live: State, skills: dict[str, str]) -> list:
    kept = Counter(label for label in attributed.labels if label is not None)
    order = {title: i for i, title in enumerate(section_order(live, attributed.written))}
    origins = sorted(attributed.written, key=lambda o: (order[o.section], o.run))
    return [
        {
            "section": origin.section,
            "run": origin.run,
            "skill": skills[origin.run],
            "written": attributed.written[origin],
            "kept": kept[origin],
            "percent": percent(kept[origin], attributed.written[origin]),
        }
        for origin in origins
    ]


def _total(rows: list) -> dict:
    written = sum(row["written"] for row in rows)
    kept = sum(row["kept"] for row in rows)
    return {"written": written, "kept": kept, "percent": percent(kept, written)}


def _tint(attributed: Attributed, live: State) -> list:
    starts = [0] + [i + 1 for i, char in enumerate(live.text) if char == "\n"]
    ranges: list[dict] = []
    for word, label in zip(live.words, attributed.labels, strict=True):
        if label is None:
            continue
        line = bisect_right(starts, word.start)
        start, end = word.start - starts[line - 1], word.end - starts[line - 1]
        last = ranges[-1] if ranges else None
        if last and (last["line"], last["run"]) == (line, label.run):
            last["end"], last["text"] = end, live.text[starts[line - 1] + last["start"] : word.end]
        else:
            ranges.append(
                {"line": line, "start": start, "end": end, "run": label.run, "text": word.text}
            )
    return ranges


def payload(path: Path, command: str, attributed, live: State, versions: list[Snapshot]) -> dict:
    ends = [snap for snap in versions if snap.trigger == AGENT_RUN and snap.phase == "end"]
    skills = {snap.ref: doer(snap) for snap in ends}
    rows = _rows(attributed, live, skills)
    return {
        **review.envelope(path, "retention", command),
        "rows": rows,
        "total": _total(rows),
        "runs": [
            {"run": snap.ref, "skill": skills[snap.ref], "taken_at": snap.taken_at}
            for snap in ends
            if any(row["run"] == snap.ref for row in rows)
        ],
        "tint": _tint(attributed, live),
        "counted": COUNTED,
    }


def table(report) -> list[str]:
    head = f"{'section':<32} {'run':>4} {'agent words':>11} {'kept':>6} {'kept %':>6}  written by"
    lines = [head]
    for row in report["rows"]:
        lines.append(
            f"{row['section'][:32]:<32} {row['run']:>4} {row['written']:>11} {row['kept']:>6} "
            f"{row['percent']:>5}%  {row['skill']}"
        )
    total = report["total"]
    lines.append(
        f"{'total':<32} {'':>4} {total['written']:>11} {total['kept']:>6} {total['percent']:>5}%"
    )
    return lines


def render_markdown(report, command: str) -> str:
    lines = review.header(Path(report["draft"]), "retention", command)
    if not report["rows"]:
        return "\n".join([*lines, NO_RUNS, ""])
    lines += ["```text", *table(report), "```", "", report["counted"], ""]
    return "\n".join(lines)
