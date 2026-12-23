"""The agent routes' JSON bodies, kept apart from FastAPI so the schema generator reads them without
the webapp's dependencies.
"""

from typing import Literal, TypedDict

from chitragupta.webapp.agent.events import RewriteThread


class PromptAccepted(TypedDict):
    turn: int


class SummaryAsked(TypedDict):
    id: str


class RewriteAsked(TypedDict):
    id: str


class RewriteThreads(TypedDict):
    threads: list[RewriteThread]


class ApprovalAnswered(TypedDict):
    verdict: Literal["allow", "deny"]


class ScopeChosen(TypedDict):
    scope: str


class RolledBack(TypedDict):
    draft: str
    restored_from: str
    saved_as: str
    restored: list[str]
    left: list[str]
