"""A Codex session's running total, from its last token_count event."""

from pathlib import Path

from chitragupta.core.tokens._usage import Reading, Usage, json_lines, text


def reading(rollout: Path) -> Reading:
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
    return Reading(
        Usage(
            fresh=int(total.get("input_tokens") or 0) - cached,
            cache_read=cached,
            cache_write=int(total.get("cache_write_input_tokens") or 0),
            output=int(total.get("output_tokens") or 0),
            reasoning=int(total.get("reasoning_output_tokens") or 0),
            cost_usd=None,
        ),
        model,
        effort,
    )
