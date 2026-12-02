"""One approval's data, and the events that report it. Pure: no I/O."""

from dataclasses import dataclass

from chitragupta.core.policy import cards, lines
from chitragupta.core.policy.decide import Command, Decision
from chitragupta.webapp.agent.adapter import ApprovalRequest

LAST_LINES = 5


@dataclass
class Pending:
    request: ApprovalRequest
    decision: Decision
    event: dict


def subject(request: ApprovalRequest) -> str:
    action = request.action
    return getattr(action, "line", None) or getattr(action, "path", None) or request.tool


# The words a one-shot entry binds: a plain `python -m chitragupta.<layer>` line only.
def once_words(request: ApprovalRequest) -> tuple[str, ...] | None:
    if not isinstance(request.action, Command):
        return None
    words = lines.plain(request.action.line)
    if not words or words[:2] != ("python", "-m") or not words[2:3]:
        return None
    return words[1:] if words[2].startswith("chitragupta.") else None


def approval(request: ApprovalRequest, decision: Decision, card: str, draft, text: str) -> dict:
    return {
        "kind": "approval",
        "agent": request.agent,
        "request": request.request,
        "call": request.call,
        "tool": request.tool,
        "subject": subject(request),
        "reason": decision.reason,
        "why": cards.why(decision.reason, decision.bind, draft),
        "card": card,
        "answers": [answer for answer in decision.answers if answer != "draft"],
        "draft": draft,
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


def refusal(request: ApprovalRequest, reason: str, message: str, by: str) -> dict:
    return {
        "kind": "refusal",
        "agent": request.agent,
        "call": request.call,
        "subject": subject(request),
        "reason": reason,
        "message": message,
        "by": by,
    }
