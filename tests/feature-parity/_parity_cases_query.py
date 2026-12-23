from _parity_cases import Case
from _parity_project import SURVEY

QUERY = "digital twin state"
SECTION = "2. Keeping the twin true"
ROUTE = "/api/draft/query/"


def _case(row, method, name, request, *argv):
    return Case(
        row=row, method=method, path=ROUTE + name, request=request, argv=("draft", "query", *argv)
    )


# The page names what it shows by reference, and the CLI a saved query by id: test_parity_query.py
# fills each side in and compares what they answer and write.
SAVE = _case(139, "POST", "save", {"query": QUERY, "mode": "keyword"}, "run", QUERY, "--save")
SHOW = _case(141, "GET", "show", {}, "show")
DELETE = _case(143, "POST", "delete", {}, "delete")
SEND = _case(
    145,
    "POST",
    "send",
    {"query": QUERY, "draft": SURVEY, "heading": SECTION},
    "send",
    "--draft",
    SURVEY,
    "--heading",
    SECTION,
)
# The page files the summary its own agent wrote, with the save.
FILE = _case(142, "POST", "save", {"query": QUERY, "mode": "keyword"}, "summary")
CASES = (SAVE, FILE, SHOW, DELETE, SEND)
