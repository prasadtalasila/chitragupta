"""A Codex session's running total: its root thread's last token_count event and those of every
subagent thread whose rollout names it.
"""

from collections.abc import Iterable, Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.tokens._usage import Reading, Usage, family, json_lines, text

_COUNTS = ("fresh", "cache_read", "cache_write", "output", "reasoning")


class Meta(NamedTuple):
    id: str
    root: str | None
    parent: str | None


class _Scan(NamedTuple):
    usage: Usage
    model: str | None
    effort: str | None


class _Tree(NamedTuple):
    parents: dict[str, str]
    spent: dict[str, Usage]
    whole: bool


def meta(rollout: Path) -> Meta | None:
    """The first `session_meta` row only: a child's second one is copied from its parent."""
    for row in json_lines(rollout):
        if row.get("type") == "session_meta":
            payload = row.get("payload")
            found = payload if isinstance(payload, dict) else {}
            name = text(found.get("id"))
            root, parent = text(found.get("session_id")), text(found.get("parent_thread_id"))
            return Meta(name, root, parent) if name else None
    return None


def _day(folder: Path) -> date | None:
    try:
        return date.fromisoformat("-".join(folder.parts[-3:]))
    except ValueError:
        return None


def sessions(rollout: Path) -> Path:
    """The folder above `YYYY/MM/DD`, or the rollout's own when it is in no such folder."""
    return rollout.parents[3] if _day(rollout.parent) else rollout.parent


def _rollouts(rollout: Path) -> Iterator[Path]:
    """No day folder from before the day before the rollout's own is opened: the hook has 10 s."""
    began = _day(rollout.parent)
    folders = [rollout.parent]
    if began is not None:
        earliest = began - timedelta(days=1)
        days = sorted(sessions(rollout).glob("*/*/*"))
        folders = [day for day in days if (_day(day) or date.min) >= earliest]
    for folder in folders:
        yield from sorted(folder.glob("rollout-*.jsonl"))


def _scan(rollout: Path) -> _Scan:
    if not rollout.is_file():
        raise FileNotFoundError(rollout)
    total: dict = {}
    model = effort = None
    for row in json_lines(rollout):
        payload = row.get("payload")
        if not isinstance(payload, dict):
            continue
        if row.get("type") == "turn_context" and payload.get("model"):
            model, effort = payload["model"], text(payload.get("effort"))
        info = payload.get("info")
        if payload.get("type") == "token_count" and isinstance(info, dict):
            found = info.get("total_token_usage")
            if isinstance(found, dict):
                total = found
    cached = int(total.get("cached_input_tokens") or 0)
    usage = Usage(
        fresh=int(total.get("input_tokens") or 0) - cached,
        cache_read=cached,
        cache_write=int(total.get("cache_write_input_tokens") or 0),
        output=int(total.get("output_tokens") or 0),
        reasoning=int(total.get("reasoning_output_tokens") or 0),
        cost_usd=None,
    )
    return _Scan(usage, model, effort)


def _tree(rollout: Path, root: str) -> _Tree:
    """`whole` is False when a thread's spend may be missing: a rollout that could not be read or
    names no thread, one naming a thread another holds (a damaged child's copied parent row), one
    of this tree that names no session, or a launcher with no rollout."""
    parents: dict[str, str] = {}
    spent: dict[str, Usage] = {}
    sessionless: set[str | None] = set()
    whole = True
    for path in _rollouts(rollout):
        if path == rollout:
            continue
        try:
            found = meta(path)
            if found is None or found.id in (root, *parents):
                whole = False
                continue
            if found.root != root:
                sessionless |= {found.parent} if found.root is None else set()
                continue
            parents[found.id] = found.parent or ""
            spent[found.id] = _scan(path).usage
        except (OSError, ValueError, TypeError):
            whole = False
    known = {root, *parents}
    whole = whole and set(parents.values()) <= {"", *known} and not sessionless & known
    return _Tree(parents, spent, whole)


def _sum(parts: Iterable[Usage]) -> Usage:
    held = list(parts)
    return Usage(**{name: sum(part[name] or 0 for part in held) for name in _COUNTS}, cost_usd=None)


def reading(rollout: Path, thread: str | None = None) -> Reading:
    """`thread` is the subagent running the command. Count rather than drop: when it could not be
    read, or any thread's launcher is unknown, the line is the whole session's."""
    main = _scan(rollout)
    known = meta(rollout)
    if known is None or known.root != known.id:
        return Reading(*main, subagents=False)
    tree = _tree(rollout, known.id)
    usage = _sum([main.usage, *tree.spent.values()])
    agent = own = None
    if thread in tree.spent and family(known.id, tree.parents) >= set(tree.parents):
        agent = thread
        own = _sum(tree.spent[name] for name in family(thread, tree.parents) & set(tree.spent))
    return Reading(usage, main.model, main.effort, agent, own, tree.whole)
