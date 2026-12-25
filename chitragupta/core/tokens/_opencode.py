"""An OpenCode session's running total, summed over it and its descendants, and the one child
session, if any, that is running the shell command naming a draft.
"""

import json
import sqlite3
from pathlib import Path

from chitragupta.core.tokens._usage import Reading, Usage, text

_DESCENDANTS = """
WITH RECURSIVE tree(id) AS (
  SELECT id FROM session WHERE id = ?
  UNION
  SELECT s.id FROM session s JOIN tree t ON s.parent_id = t.id
)
"""
_TREE = (
    _DESCENDANTS
    + """
SELECT COALESCE(SUM(tokens_input), 0), COALESCE(SUM(tokens_cache_read), 0),
       COALESCE(SUM(tokens_cache_write), 0), COALESCE(SUM(tokens_output), 0),
       COALESCE(SUM(tokens_reasoning), 0), COALESCE(SUM(cost), 0.0)
FROM session WHERE id IN (SELECT id FROM tree)
"""
)
_RUNNING = (
    _DESCENDANTS
    + """
SELECT DISTINCT session_id FROM part
WHERE session_id IN (SELECT id FROM tree)
  AND json_extract(data, '$.type') = 'tool' AND json_extract(data, '$.tool') = 'bash'
  AND json_extract(data, '$.state.status') = 'running'
  AND instr(json_extract(data, '$.state.input.command'), ?) > 0
LIMIT 2
"""
)


def _model(raw: str | None) -> tuple[str | None, str | None]:
    try:
        found = json.loads(raw or "")
    except ValueError:
        return None, None
    if not isinstance(found, dict):
        return None, None
    variant = text(found.get("variant"))
    return found.get("id"), None if variant == "default" else variant


def _usage(con: sqlite3.Connection, session: str) -> Usage:
    fresh, read, write, out, reasoning, cost = con.execute(_TREE, (session,)).fetchone()
    return Usage(
        fresh=fresh,
        cache_read=read,
        cache_write=write,
        output=out,
        reasoning=reasoning,
        cost_usd=float(cost),
    )


def _caller(con: sqlite3.Connection, session: str, needle: str | None) -> str | None:
    """Count rather than drop: the root itself, two children or no `part` table leaves the line
    the whole tree's, which can only overstate a draft's figure."""
    if not needle:
        return None
    try:
        found = con.execute(_RUNNING, (session, needle)).fetchall()
    except sqlite3.Error:
        return None
    return found[0][0] if len(found) == 1 and found[0][0] != session else None


def reading(db: Path, session: str, needle: str | None = None) -> Reading:
    if not db.is_file():
        raise FileNotFoundError(db)
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        usage = _usage(con, session)
        row = con.execute("SELECT model FROM session WHERE id = ?", (session,)).fetchone()
        agent = _caller(con, session, needle)
        own = _usage(con, agent) if agent else None
    finally:
        con.close()
    return Reading(usage, *(_model(row[0]) if row else (None, None)), agent, own)
