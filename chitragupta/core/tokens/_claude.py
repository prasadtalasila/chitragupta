"""A Claude Code session's running total, subagent transcripts included."""

from pathlib import Path

from chitragupta.core.tokens._usage import Reading, Usage, json_lines, text

_FIELDS = (
    ("fresh", "input_tokens"),
    ("cache_read", "cache_read_input_tokens"),
    ("cache_write", "cache_creation_input_tokens"),
    ("output", "output_tokens"),
)


def _last_per_message(path: Path, last: dict) -> tuple[str | None, str | None]:
    model = effort = None
    for row in json_lines(path):
        message = row.get("message")
        if row.get("type") != "assistant" or not isinstance(message, dict):
            continue
        usage = message.get("usage")
        key = message.get("id") or row.get("requestId")
        if isinstance(usage, dict) and key:
            last[key] = usage
            name = message.get("model")
            if name and name != "<synthetic>":
                model, effort = name, text(row.get("effort"))
    return model, effort


def reading(transcript: Path) -> Reading:
    if not transcript.is_file():
        raise FileNotFoundError(transcript)
    last: dict = {}
    model, effort = _last_per_message(transcript, last)
    for sub in sorted((transcript.with_suffix("") / "subagents").rglob("*.jsonl")):
        _last_per_message(sub, last)
    totals = {name: 0 for name, _ in _FIELDS}
    for usage in last.values():
        for name, field in _FIELDS:
            totals[name] += int(usage.get(field) or 0)
    return Reading(
        Usage(**totals, reasoning=None, cost_usd=None),
        model,
        effort,
    )
