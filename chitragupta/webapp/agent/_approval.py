"""One approval's data, and the events that report it. Pure: no I/O."""

from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import security_log
from chitragupta.core.policy import cards, lines
from chitragupta.core.policy.actions import Command, Decision
from chitragupta.webapp.agent.adapter import ApprovalRequest

LAST_LINES = 5


@dataclass
class Pending:
    request: ApprovalRequest
    decision: Decision
    event: dict


# A file inside the root is named from it, whichever harness named it.
def shown(path: str, root: Path | None) -> str:
    found = Path(path)
    if root is not None and found.is_absolute() and found.is_relative_to(root):
        return found.relative_to(root).as_posix()
    return path


def subject(request: ApprovalRequest, root: Path | None = None) -> str:
    named = [
        getattr(a, "line", None) or shown(getattr(a, "path", None) or "", root)
        for a in request.actions
    ]
    return ", ".join(name for name in named if name) or request.tool


# The words a one-shot entry binds: a plain `python -m chitragupta.<layer>` line only.
def once_words(request: ApprovalRequest) -> tuple[str, ...] | None:
    if not isinstance(request.action, Command):
        return None
    words = lines.plain(request.action.line)
    if not words or words[:2] != ("python", "-m") or not words[2:3]:
        return None
    return words[1:] if words[2].startswith("chitragupta.") else None


def approval(
    request: ApprovalRequest, decision: Decision, card: str, draft, text: str, root: Path
) -> dict:
    return {
        "kind": "approval",
        "agent": request.agent,
        "request": request.request,
        "call": request.call,
        "tool": request.tool,
        "subject": subject(request, root),
        "reason": decision.reason,
        "why": cards.why(decision.reason, decision.bind, draft),
        "card": card,
        "answers": list(decision.answers),
        "draft": draft,
        "bind": decision.bind,
        "last_lines": [line for line in text.splitlines() if line.strip()][-LAST_LINES:],
    }


def answered(found: Pending, verdict: str) -> dict:
    request = found.request
    return {
        "kind": "answered",
        "agent": request.agent,
        "request": request.request,
        "verdict": verdict,
    }


def refusal(request: ApprovalRequest, reason: str, message: str, by: str, root: Path) -> dict:
    return {
        "kind": "refusal",
        "agent": request.agent,
        "call": request.call,
        "subject": subject(request, root),
        "reason": reason,
        "message": message,
        "by": by,
    }


def logged_decision(
    request: ApprovalRequest, decision: Decision, harness: str, session: str | None, scope: str
) -> dict:
    """The security log's `decision` event for a call the webapp judged."""
    return {
        "event": "decision",
        "id": request.call or request.request,
        "surface": "webapp",
        "harness": harness,
        "session": session,
        "mode": "strict",
        "scope": scope,
        "cwd": ".",
        "call": security_log.call(request.actions, request.tool),
        "verdict": decision.verdict,
        "reason": decision.reason,
        "row": decision.row,
        "offered": list(decision.answers),
        "message": decision.message or decision.card or "",
    }


def logged_answer(request: ApprovalRequest, answer: str) -> dict:
    """The security log's `answer` event: `once`, `draft`, `conversation`,
    `deny`, or `closed` for a card that ended unanswered."""
    return {
        "event": "answer",
        "id": request.call or request.request,
        "answer": answer,
        "by": "person",
    }
