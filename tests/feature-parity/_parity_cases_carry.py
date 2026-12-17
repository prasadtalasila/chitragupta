from _parity_cases import Case
from _parity_project import CHAPTER, PAPER, SURVEY, TABLED

PLAN = "/api/draft/carry/plan"
APPLY = "/api/draft/carry/apply"
FOUR = "4. Integrating with everything else"
FIVE = "5. Gaps"


def _carry(row, section, *flags, path=APPLY, refs=None, drafts=(SURVEY, CHAPTER)):
    request = {"source": drafts[0], "target": drafts[1], "section": section}
    request |= {flag.removeprefix("--").replace("-", "_"): True for flag in flags}
    ticked = [part for item in (refs or {}).items() for part in ("--ref", "=".join(item))]
    request |= {"refs": refs} if refs else {}
    return Case(
        row=row,
        method="POST",
        path=path,
        request=request,
        argv=("draft", "carry", *drafts, "--section", section, *flags, *ticked),
        differs="carry" if path == APPLY else None,
        shape="api/carried" if path == APPLY else None,
        expect_from=PLAN if path == APPLY else None,
    )


PLANS = (
    _carry(118, FOUR, path=PLAN),
    _carry(118, FIVE, "--move", path=PLAN),
    _carry(118, "Cites", path=PLAN, refs={"table values": "leave"}, drafts=(TABLED, PAPER)),
)
APPLIES = (
    _carry(119, FOUR),
    _carry(120, FIVE, "--move"),
    _carry(129, FOUR, "--add-to-spec"),
)
CASES = (*PLANS, *APPLIES)
