"""A Claude Code tool call into the `Action` that `decide` judges. Pure;
imports only `core/policy/`."""

from collections.abc import Mapping

from chitragupta.core.policy.actions import Action, Command, Network, ReadFile, Tool, WriteFile

READS = {"Read": "file_path", "NotebookRead": "notebook_path"}
# Grep and Glob always ask: what they reach is set by a pattern, which glob
# syntax can spell past any root, and Grep reads hidden files' contents.
SEARCHES = frozenset({"Glob", "Grep"})
WRITES = {
    "Write": "file_path",
    "Edit": "file_path",
    "MultiEdit": "file_path",
    "NotebookEdit": "notebook_path",
}
NETWORK = {"WebFetch": "url", "WebSearch": "query"}


def as_text(value: object) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)


def action(tool: str, tool_input: Mapping[str, object]) -> Action:
    if tool == "Bash":
        return Command(as_text(tool_input.get("command")))
    if tool in SEARCHES:
        return Tool(tool)
    if tool in READS:
        return ReadFile(as_text(tool_input.get(READS[tool])))
    if tool in WRITES:
        text = as_text(tool_input.get("content")) if tool == "Write" else None
        return WriteFile(as_text(tool_input.get(WRITES[tool])), text)
    if tool in NETWORK:
        return Network(tool)
    return Tool(tool)
