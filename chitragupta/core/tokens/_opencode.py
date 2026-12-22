"""An OpenCode session's running total, summed over it and its descendants."""

import json
import sqlite3
from pathlib import Path

from chitragupta.core.tokens._usage import Reading, Usage, text

_TREE = """
WITH RECURSIVE tree(id) AS (
  SELECT id FROM session WHERE id = ?
  UNION
  SELECT s.id FROM session s JOIN tree t ON s.parent_id = t.id
)
SELECT COALESCE(SUM(tokens_input), 0), COALESCE(SUM(tokens_cache_read), 0),
       COALESCE(SUM(tokens_cache_write), 0), COALESCE(SUM(tokens_output), 0),
       COALESCE(SUM(tokens_reasoning), 0), COALESCE(SUM(cost), 0.0)
FROM session WHERE id IN (SELECT id FROM tree)
"""


def _model(raw: str | None) -> tuple[str | None, str | None]:
    try:
        found = json.loads(raw or "")
    except ValueError:
        return None, None
    if not isinstance(found, dict):
        return None, None
    variant = text(found.get("variant"))
    return found.get("id"), None if variant == "default" else variant


def reading(db: Path, session: str) -> Reading:
    if not db.is_file():
        raise FileNotFoundError(db)
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        fresh, read, write, out, reasoning, cost = con.execute(_TREE, (session,)).fetchone()
        row = con.execute("SELECT model FROM session WHERE id = ?", (session,)).fetchone()
    finally:
        con.close()
    return Reading(
        Usage(
            fresh=fresh,
            cache_read=read,
            cache_write=write,
            output=out,
            reasoning=reasoning,
            cost_usd=float(cost),
        ),
        *(_model(row[0]) if row else (None, None)),
    )
