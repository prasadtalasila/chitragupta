"""The agent routes' JSON bodies, kept apart from FastAPI so the schema
generator reads them without the webapp's dependencies."""

from typing import Literal, TypedDict


class PromptAccepted(TypedDict):
    turn: int


class ApprovalAnswered(TypedDict):
    verdict: Literal["allow", "deny"]
