"""Reading a whole Chroma collection a page at a time.

Chroma binds one SQLite variable per returned row, so a `get` of more than 32766 rows fails. Imports
nothing, so tier 3 can use it without the `enrich` extra.
"""

__all__ = ["PAGE_SIZE", "all_rows"]

# Well under the ceiling: one variable per row is not promised by Chroma.
PAGE_SIZE = 10_000


def all_rows(collection, **criteria) -> dict:
    """`{"ids", "metadatas"}` only: accumulating documents or embeddings would exhaust memory.
    Finish reading before deleting anything: `offset` counts surviving rows, so a delete inside the
    loop skips rows.
    """
    ids: list[str] = []
    metadatas: list[dict] = []
    offset = 0
    while True:
        page = collection.get(**criteria, limit=PAGE_SIZE, offset=offset)
        if not page["ids"]:
            return {"ids": ids, "metadatas": metadatas}
        ids += page["ids"]
        metadatas += page["metadatas"]
        # Advance by what came back: a short page does not mean the end, and stepping by PAGE_SIZE
        # would skip withheld rows.
        offset += len(page["ids"])
