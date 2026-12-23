"""The agent routes' JSON bodies, kept apart from FastAPI so the schema generator reads them without
the webapp's dependencies.
"""

from typing import Literal, TypedDict


class PromptAccepted(TypedDict):
    turn: int


class SummaryAsked(TypedDict):
    id: str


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
