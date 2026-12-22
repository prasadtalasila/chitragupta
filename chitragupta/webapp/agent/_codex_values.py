"""What Codex's messages hold, as the webapp's own values. Pure."""

from collections.abc import Mapping

from chitragupta.webapp.agent.adapter import mapping
from chitragupta.webapp.agent.events import ModelOption

OUTPUT_LIMIT = 16 * 1024


def as_text(value: object) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)


def option(model: Mapping) -> ModelOption:
    efforts = model.get("supportedReasoningEfforts")
    named = [as_text(mapping(each).get("reasoningEffort")) for each in efforts or []]
    name = as_text(model.get("model"))
    return {
        "id": name,
        "name": as_text(model.get("displayName")) or name,
        "resolved": None,
        "efforts": [each for each in named if each],
    }


def clipped(text: str) -> tuple[str, bool]:
    data = text.encode("utf-8", "surrogatepass")
    if len(data) <= OUTPUT_LIMIT:
        return text, False
    return data[:OUTPUT_LIMIT].decode("utf-8", "ignore"), True


def changed_paths(changes: list) -> list[str]:
    found: list[str] = []
    for change in changes:
        kind = change.get("kind") or {}
        found += [as_text(change.get("path"))]
        found += [as_text(kind["move_path"])] if kind.get("move_path") else []
    return found
