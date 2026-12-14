from _parity_cases import Case
from _parity_project import CHAPTER, SURVEY

PLAN = "/api/draft/carry/plan"
APPLY = "/api/draft/carry/apply"
FOUR = "4. Integrating with everything else"
FIVE = "5. Gaps"


def _carry(row, section, *flags, path=APPLY):
    request = {"source": SURVEY, "target": CHAPTER, "section": section}
    request |= {flag.removeprefix("--"): True for flag in flags}
    return Case(
        row=row,
        method="POST",
        path=path,
        request=request,
        argv=("draft", "carry", SURVEY, CHAPTER, "--section", section, *flags),
        differs="carry" if path == APPLY else None,
        shape="api/carried" if path == APPLY else None,
        expect_from=PLAN if path == APPLY else None,
    )


PLANS = (_carry(118, FOUR, path=PLAN), _carry(118, FIVE, "--move", path=PLAN))
APPLIES = (_carry(119, FOUR), _carry(120, FIVE, "--move"))
CASES = (*PLANS, *APPLIES)
