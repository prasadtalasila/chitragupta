"""In-memory index over collected dossier rows, built per call and never stored. User text is quoted
before it reaches MATCH.
"""

import sqlite3

from chitragupta.core.draft.dossier.discover._rows import Collected


def _fts5_available() -> bool:
    con = sqlite3.connect(":memory:")
    try:
        con.execute("CREATE VIRTUAL TABLE probe USING fts5(body)")
    except sqlite3.OperationalError:
        return False
    finally:
        con.close()
    return True


FTS5 = _fts5_available()


def _texts(collected: Collected) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for j in collected.judgements:
        for kind, body in (
            ("claim", j.claim),
            ("relevance", j.relevance),
            ("reason", j.reason),
            ("query", j.query),
        ):
            if body:
                rows.append((kind, j.draft, j.citekey, body))
    rows += [("passage", c.draft, c.citekey, c.text) for c in collected.citations if c.text]
    return rows


def open_index(collected: Collected) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE judgements (draft TEXT, citekey TEXT, verdict TEXT, relevance TEXT,"
        " claim TEXT, query TEXT, reason TEXT, in_ledger INTEGER, line INTEGER)"
    )
    con.execute(
        "CREATE TABLE citations (draft TEXT, citekey TEXT, section TEXT, line INTEGER, text TEXT)"
    )
    table = "VIRTUAL TABLE texts USING fts5(kind, draft, citekey, body)"
    if not FTS5:
        table = "TABLE texts (kind TEXT, draft TEXT, citekey TEXT, body TEXT)"
    con.execute(f"CREATE {table}")
    con.executemany(
        "INSERT INTO judgements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                j.draft,
                j.citekey,
                j.verdict,
                j.relevance,
                j.claim,
                j.query,
                j.reason,
                None if j.in_ledger is None else int(j.in_ledger),
                j.line,
            )
            for j in collected.judgements
        ],
    )
    con.executemany(
        "INSERT INTO citations VALUES (?, ?, ?, ?, ?)",
        [(c.draft, c.citekey, c.section, c.line, c.text) for c in collected.citations],
    )
    con.executemany("INSERT INTO texts VALUES (?, ?, ?, ?)", _texts(collected))
    return con


def _quoted(words: list[str]) -> str:
    return " ".join('"' + word.replace('"', '""') + '"' for word in words)


def search(con: sqlite3.Connection, text: str, limit: int) -> list[sqlite3.Row]:
    # A MATCH expression ends at a NUL, inside its quotes too.
    words = text.replace("\0", " ").split()
    if not words:
        return []
    if FTS5:
        return con.execute(
            "SELECT kind, draft, citekey, body, rank FROM texts WHERE texts MATCH ?"
            " ORDER BY rank LIMIT ?",
            (f"body : ({_quoted(words)})", limit),
        ).fetchall()
    clauses = " AND ".join("body LIKE ? ESCAPE '\\'" for _ in words)
    patterns = [
        "%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%" for w in words
    ]
    return con.execute(
        f"SELECT kind, draft, citekey, body, 0.0 AS rank FROM texts WHERE {clauses} LIMIT ?",
        (*patterns, limit),
    ).fetchall()
