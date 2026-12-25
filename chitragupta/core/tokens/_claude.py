"""A Claude Code session's running total, subagent transcripts included, and the one subagent, if
any, that is running the shell command naming a draft.
"""

import json
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.tokens._usage import Reading, Usage, json_lines, text

_FIELDS = (
    ("fresh", "input_tokens"),
    ("cache_read", "cache_read_input_tokens"),
    ("cache_write", "cache_creation_input_tokens"),
    ("output", "output_tokens"),
)
SHELLS = ("Bash", "PowerShell")


class _Scan(NamedTuple):
    last: dict
    model: str | None
    effort: str | None
    calling: bool


def _size(path: Path) -> int:
    return path.stat().st_size


def _parts(message: dict) -> list[dict]:
    content = message.get("content")
    return [part for part in content if isinstance(part, dict)] if isinstance(content, list) else []


def _calls(message: dict, needle: str) -> set[str]:
    found = set()
    for part in _parts(message):
        given = part.get("input")
        command = given.get("command") if isinstance(given, dict) else None
        shell = part.get("type") == "tool_use" and part.get("name") in SHELLS
        if shell and isinstance(command, str) and needle in command:
            found.add(str(part.get("id")))
    return found


def _answers(message: dict) -> set[str]:
    return {
        str(part.get("tool_use_id"))
        for part in _parts(message)
        if part.get("type") == "tool_result"
    }


def _scan(path: Path, needle: str | None) -> _Scan:
    last: dict = {}
    model = effort = None
    asked: set[str] = set()
    answered: set[str] = set()
    for row in json_lines(path):
        message = row.get("message")
        if not isinstance(message, dict):
            continue
        answered |= _answers(message)
        if row.get("type") != "assistant":
            continue
        if needle:
            asked |= _calls(message, needle)
        usage = message.get("usage")
        key = message.get("id") or row.get("requestId")
        if isinstance(usage, dict) and key:
            last[key] = usage
            name = message.get("model")
            if name and name != "<synthetic>":
                model, effort = name, text(row.get("effort"))
    return _Scan(last, model, effort, bool(asked - answered))


def _totals(last: dict) -> Usage:
    totals = {name: 0 for name, _ in _FIELDS}
    for usage in last.values():
        for name, field in _FIELDS:
            totals[name] += int(usage.get(field) or 0)
    return Usage(**totals, reasoning=None, cost_usd=None)


def _agent(name: str) -> str:
    return name.removeprefix("agent-")


def _parents(folder: Path) -> dict[str, str] | None:
    """None when any subagent's record cannot be read: its nesting is then unknown."""
    found = {}
    for meta in sorted(folder.rglob("*.meta.json")):
        try:
            record = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        parent = record.get("parentAgentId") if isinstance(record, dict) else 0
        if parent is not None and not isinstance(parent, str):
            return None
        if parent:
            found[_agent(meta.name.removesuffix(".meta.json"))] = parent
    return found


def _family(root: str, parents: dict[str, str]) -> set[str]:
    family = {root}
    while more := {name for name, parent in parents.items() if parent in family} - family:
        family |= more
    return family


def _caller(main: _Scan, subs: dict, folder: Path) -> tuple[str | None, Usage | None]:
    """Never a guess: no single calling subagent, or one whose transcript moved, is session-wide."""
    calling = [name for name, (_, _, scan) in subs.items() if scan.calling]
    if main.calling or len(calling) != 1:
        return None, None
    (name,) = calling
    path, size, _ = subs[name]
    parents = _parents(folder)
    if parents is None or _size(path) != size:
        return None, None
    last: dict = {}
    for member in sorted(_family(name, parents) & set(subs)):
        last.update(subs[member][2].last)
    return name, _totals(last)


def reading(transcript: Path, needle: str | None = None) -> Reading:
    if not transcript.is_file():
        raise FileNotFoundError(transcript)
    main = _scan(transcript, needle)
    folder = transcript.with_suffix("") / "subagents"
    subs = {
        _agent(path.stem): (path, _size(path), _scan(path, needle))
        for path in sorted(folder.rglob("*.jsonl"))
    }
    last = dict(main.last)
    for _, _, scan in subs.values():
        last.update(scan.last)
    agent, own = _caller(main, subs, folder)
    return Reading(_totals(last), main.model, main.effort, agent, own)
