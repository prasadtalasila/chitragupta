"""A Claude Code session's running total, subagent transcripts included."""

from pathlib import Path

from chitragupta.core.tokens._usage import Reading, Usage, json_lines

_FIELDS = (
    ("fresh", "input_tokens"),
    ("cache_read", "cache_read_input_tokens"),
    ("cache_write", "cache_creation_input_tokens"),
    ("output", "output_tokens"),
)


def _last_per_message(path: Path, last: dict, model: list) -> None:
    for row in json_lines(path):
        message = row.get("message")
        if row.get("type") != "assistant" or not isinstance(message, dict):
            continue
        usage = message.get("usage")
        key = message.get("id") or row.get("requestId")
        if isinstance(usage, dict) and key:
            last[key] = usage
            model[:] = [message.get("model")]


def reading(transcript: Path) -> Reading:
    if not transcript.is_file():
        raise FileNotFoundError(transcript)
    last: dict = {}
    model: list = [None]
    _last_per_message(transcript, last, model)
    for sub in sorted((transcript.with_suffix("") / "subagents").glob("*.jsonl")):
        _last_per_message(sub, last, [None])
    totals = {name: 0 for name, _ in _FIELDS}
    for usage in last.values():
        for name, field in _FIELDS:
            totals[name] += int(usage.get(field) or 0)
    return Reading(
        Usage(**totals, reasoning=None, cost_usd=None),
        model[0],
    )
