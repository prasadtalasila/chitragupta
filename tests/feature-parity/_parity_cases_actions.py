from _parity_cases import Case

ROUTE = "/api/draft/actions/"
NAME = "Plain words"
INSTRUCTION = "Use plain words."

SAVE = Case(
    row=147,
    method="POST",
    path=ROUTE + "save",
    request={"name": NAME, "instruction": INSTRUCTION},
    argv=("draft", "actions", "save", NAME, "--instruction", INSTRUCTION),
)
DELETE = Case(
    row=148,
    method="POST",
    path=ROUTE + "delete",
    request={"name": NAME},
    argv=("draft", "actions", "delete", NAME),
)
CASES = (SAVE, DELETE)
