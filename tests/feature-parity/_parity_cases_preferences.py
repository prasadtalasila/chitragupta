from _parity_cases import Case

VERY = "p7adf710"


def _changes(row, verb):
    return Case(
        row=row,
        method="POST",
        path=f"/api/draft/preferences/{verb}",
        request={"id": VERY},
        argv=("draft", "preferences", verb, VERY),
    )


ACCEPT = _changes(150, "accept")
DECLINE = _changes(151, "decline")
REMOVE = _changes(152, "remove")
CASES = (ACCEPT, DECLINE, REMOVE)
