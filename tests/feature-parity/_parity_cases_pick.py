from _parity_cases import Case
from _parity_project import OUTLINED, OVERVIEW, PAPER

PICK = "/api/draft/dossier/pick"
TARGETS = "/api/draft/dossier/pick-targets"


def _pick(draft, heading):
    return Case(
        row=106,
        method="POST",
        path=PICK,
        request={"draft": draft, "heading": heading, "citekey": OVERVIEW},
        argv=("draft", "dossier", "pick", draft, "--heading", heading, "--citekey", OVERVIEW),
        differs="pick",
        shape="api/picked",
        expect_from=TARGETS,
    )


CASES = (_pick(OUTLINED, "Failure modes"), _pick(OUTLINED, "A new section"), _pick(PAPER, "One"))
