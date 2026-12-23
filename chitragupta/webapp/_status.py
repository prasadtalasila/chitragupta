"""`/api/status`'s body, kept apart from FastAPI so the schema generator reads it without the
webapp's dependencies.
"""

from typing import TypedDict


class StatusPayload(TypedDict):
    project: str
    version: str
    min_passage_chars: int
