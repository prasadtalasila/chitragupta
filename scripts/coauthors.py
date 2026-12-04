"""The `Co-authored-by:` trailers a squash-commit body may end with, after
one blank line (DEVELOPER-AGENTS.md, "Commit messages"). `merge_pr.py`'s
`CommitBody` checks the bullets and hands what follows the blank line here.

A co-author is a person: the owner's rule is that no LLM or AI agent is
credited as one, so a trailer naming an agent's vendor, an agent by name,
or a GitHub bot account is refused rather than landed. Nothing but
co-authors may follow the blank line, since git parses a trailer only
there, and a co-author line is not wrapped: git reads a trailer as one line.
"""

from __future__ import annotations

import re

COAUTHOR_RE = re.compile(r"Co-authored-by: [^<>@]*[^<>@\s] <[^<>\s]+@[^<>\s]+>")
AGENT_RE = re.compile(
    r"\[bot\]|@(?:[\w-]+\.)*(?:anthropic|openai)\.com>"
    r"|\b(?:claude|copilot|chatgpt|gpt|codex|gemini|devin)\b",
    re.IGNORECASE,
)
SHAPE = "`Co-authored-by: Name <email>`"


def _problem(line: str) -> "str | None":
    if not line.isprintable():
        return "contains a control or invisible character"
    if not COAUTHOR_RE.fullmatch(line):
        return f"after the blank line, every line is a {SHAPE} trailer"
    if AGENT_RE.search(line):
        return "names an AI agent or a bot, and a co-author is a person"
    return None


def first_problem(trailers: "list[str]", blank: int) -> "tuple[int, str, str] | None":
    """The first `(line number, rule, line)` broken by the `trailers` after
    the blank line numbered `blank`, or None. A first line that is no
    trailer at all is laid at the blank line's door, which is where a
    stray blank between bullets is best reported."""
    if trailers and not COAUTHOR_RE.fullmatch(trailers[0]):
        return blank, f"a blank line comes only before {SHAPE} trailers, not before", trailers[0]
    for number, line in enumerate(trailers, start=blank + 1):
        problem = _problem(line)
        if problem:
            return number, problem, line
    return None
