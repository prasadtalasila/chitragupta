"""The chapter-apparatus half of `registry build`/`check` (#1139): each
accepted textbook chapter's objectives, summary, exercises and solutions,
read against the book's one solutions policy."""

from pathlib import Path

from chitragupta.core.draft import apparatus, dossier, spec
from chitragupta.core.draft.citation_gate import extract_citekeys_from_line
from chitragupta.core.draft.render_output import _math

TEXTBOOK = "textbook-chapter"

# Self-checks join this when their block has a fixed shape.
REQUIRED = (apparatus.OBJECTIVES, apparatus.SUMMARY, apparatus.EXERCISES)


def _is_textbook(draft: Path) -> bool:
    if draft.suffix != ".md":
        return False
    try:
        return dossier.recorded_genre(dossier.dossier_dir(draft)) == TEXTBOOK
    except dossier.DossierError:
        return False


def read_unit(unit_id: str, draft: Path, built: dict) -> None:
    if not _is_textbook(draft) or unit_id in built["unnumbered"]:
        return
    text = draft.read_text(encoding="utf-8")
    body = apparatus.solutions_body(text)
    built["apparatus"].append(
        {
            "unit": unit_id,
            "pieces": sorted(apparatus.pieces(text)),
            "solutions_markdown": None
            if body is None
            else _math.substitute(body, _math.load_mapping(draft)),
            "solutions_citekeys": [
                key
                for line in (body or "").splitlines()
                for key in extract_citekeys_from_line(line)
            ],
        }
    )


def problems(built: dict) -> list[tuple[str, str]]:
    """What stops `registry build --solutions` writing its page: the gate
    reads `book.tex`, not the pages it inputs, so moved text must not cite."""
    policy = built["solutions_policy"]
    if policy != spec.BACK_MATTER:
        return [
            (
                "solutions",
                f"the book's solutions policy is `{policy}`; only `{spec.BACK_MATTER}` "
                "prints a Solutions page",
            )
        ]
    return [
        (
            "solutions",
            f"{row['unit']}'s Solutions and hints cite {', '.join(row['solutions_citekeys'])}; "
            "the Solutions page is outside the citation gate, so move the citation "
            "into the exercise or out of the solution",
        )
        for row in built["apparatus"]
        if row["solutions_citekeys"]
    ]


def findings(built: dict) -> list[tuple[str, str]]:
    policy = built["solutions_policy"]
    found = []
    for row in built["apparatus"]:
        for piece in REQUIRED:
            if piece not in row["pieces"]:
                found.append(
                    (
                        "apparatus",
                        f"{row['unit']} has no {piece} heading; every textbook chapter "
                        "in this book needs one",
                    )
                )
        wants_solutions = policy in (spec.CHAPTER_END, spec.BACK_MATTER)
        if (
            wants_solutions
            and apparatus.EXERCISES in row["pieces"]
            and apparatus.SOLUTIONS not in row["pieces"]
        ):
            found.append(
                (
                    "apparatus",
                    f"{row['unit']} has Exercises but no Solutions and hints; "
                    f"the book's policy is {policy}",
                )
            )
    return found
