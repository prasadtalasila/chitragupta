"""An OpenCode tool call's arguments into the actions `decide_all` judges, shared by the server,
which answers the channel, and the webapp plugin's hook.
"""

import os
import re
import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.policy import homes, line_reader, private, searches
from chitragupta.core.policy.actions import (
    Action,
    Command,
    Layout,
    Network,
    ReadFile,
    Search,
    Tool,
    WriteFile,
)


@dataclass(frozen=True)
class Refused:
    """Refused before `decide`, with the message the model reads."""

    message: str


NO_SUBAGENT = "Refused: the webapp runs no subagent. Do the work in this conversation."
OWN_SKILL = (
    "Refused: OpenCode's own `customize-opencode` skill changes its configuration, "
    "which the agent may not do in the webapp."
)
SEARCH_REACHES = (
    "Refused: this search could read files the webapp keeps private (its OpenCode "
    "home, a `.codex` directory, its scope files or its runtime folder). Search a "
    "directory inside the project's root that holds none of them, such as `content`."
)
UNREADABLE_PATCH = (
    "Refused: the patch names no file the webapp can read. Send one `*** Begin Patch` "
    "envelope with `*** Add File:`, `*** Update File:` or `*** Delete File:` headers."
)

_BEGIN = "*** Begin Patch"
_HEADER = re.compile(r"^\*\*\* (Add File|Update File|Move to|Delete File): (.*?)\r?$", re.MULTILINE)
_WRITERS = frozenset({"write", "edit", "apply_patch"})
_SIMPLE = {"todowrite": Tool("TodoWrite"), "webfetch": Network("webfetch")}
_SIMPLE["websearch"] = Network("websearch")


def _text(args: object, key: str) -> str:
    value = args.get(key) if isinstance(args, Mapping) else None
    return value if isinstance(value, str) else ""


# Codex applies a header it finds once the line is trimmed, and OpenCode one with no space after
# the colon (measured, HARNESS.md), so a line near a header that `_HEADER` does not read fails.
_NEAR = re.compile(r"\*\*\*\s*(?:add file|update file|delete file|move to)\b")


def headers(text: str) -> list[tuple[str, str]] | None:
    if _BEGIN not in text:
        return None
    found = [(kind, path.strip()) for kind, path in _HEADER.findall(text)]
    if len(found) != sum(bool(_NEAR.match(ln.strip().casefold())) for ln in text.split("\n")):
        return None
    return found if found and all(path for _, path in found) else None


def deleted_paths(text: str) -> list[str]:
    """In order, once each."""
    return list(dict.fromkeys(path for kind, path in headers(text) or [] if kind == "Delete File"))


def _patch(text: str) -> tuple[Action, ...] | Refused:
    found = headers(text)
    if found is None:
        return Refused(UNREADABLE_PATCH)
    return tuple(WriteFile(path) for path in dict.fromkeys(path for _, path in found))


def _literal(pattern: str) -> str:
    parts = re.split(r"[/\\]", pattern)
    at = next((i for i, part in enumerate(parts) if line_reader.OPENS_GLOB & set(part)), len(parts))
    return "/".join(parts[:at]) or ("/" if pattern.startswith(("/", "\\")) else "")


# A glob's pattern can leave its directory (`../*`, an absolute path): what it
# reaches is read too, so a union can only ask or refuse more.
def _search(tool: str, args: object, root: Path) -> tuple[Action, ...]:
    path = _text(args, "path") or str(root)
    found: list[Action] = [Search(path)]
    literal = _literal(_text(args, "pattern")) if tool == "glob" else ""
    if (
        literal.startswith(("/", "\\"))
        or os.path.isabs(literal)
        or ".." in re.split(r"[/\\]", literal)
    ):
        found.append(Search(os.path.normpath(os.path.join(path, literal))))
    return tuple(found)


def _resolved(path: str, layout: Layout) -> Path:
    return (layout.root / homes.expanded(path, layout.home)).resolve()


# grep's `pattern` is a regular expression over contents; its `include`,
# like glob's `pattern`, is a glob over paths.
def _search_reaches(tool: str, args: object, found: tuple[Action, ...], layout: Layout) -> bool:
    hidden = private.owned(layout)
    roots = [_resolved(a.path, layout) for a in found if isinstance(a, Search)]
    if any(searches.search_reaches(root, hidden, secret=True) for root in roots):
        return True
    pattern = _text(args, "pattern" if tool == "glob" else "include")
    return bool(pattern) and searches.pattern_reaches(pattern, roots[0], hidden)


def _bash(args: object, root: Path) -> Command:
    line = _text(args, "command")
    workdir = _text(args, "workdir")
    if workdir and Path(root, workdir) != root:
        return Command(f"cd {shlex.quote(workdir)} && {line}")
    return Command(line)


def _skill(args: object) -> tuple[Action, ...] | Refused:
    if _text(args, "name").strip().casefold() == "customize-opencode":
        return Refused(OWN_SKILL)
    return (Tool("Skill"),)


def _from_input(tool: str, args: object, root: Path) -> tuple[Action, ...] | Refused:
    match tool:
        case "bash":
            return (_bash(args, root),)
        case "read":
            return (ReadFile(_text(args, "filePath")),)
        case "glob" | "grep":
            return _search(tool, args, root)
        case "write" | "edit":
            text = _text(args, "content") if tool == "write" else None
            return (WriteFile(_text(args, "filePath"), text),)
        case "apply_patch":
            return _patch(_text(args, "patchText"))
        case "skill":
            return _skill(args)
        case "task":
            return Refused(NO_SUBAGENT)
    return (_SIMPLE.get(tool, Tool(tool)),)


def actions(
    tool: str,
    args: object,
    root: Path,
    patterns: Sequence[str] = (),
    layout: Layout | None = None,
) -> tuple[Action, ...] | Refused:
    """For a write, the request's `patterns` the input did not name are added. With `layout`, a
    search at, above or through a private directory is refused.
    """
    found = _from_input(tool, args, root)
    if layout is not None and tool in ("glob", "grep") and isinstance(found, tuple):
        if _search_reaches(tool, args, found, layout):
            return Refused(SEARCH_REACHES)
    if isinstance(found, Refused) or tool not in _WRITERS:
        return found
    named = {
        os.path.normpath(os.path.join(root, a.path)) for a in found if isinstance(a, WriteFile)
    }
    extra: list[Action] = []
    for pattern in patterns:
        key = os.path.normpath(os.path.join(root, pattern))
        if key not in named:
            named.add(key)
            extra.append(WriteFile(pattern))
    return (*found, *extra)
