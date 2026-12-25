"""Each accepted textbook chapter's apparatus, read against the book's one solutions policy."""

from pathlib import Path

from chitragupta.core import overlay
from chitragupta.core.draft import apparatus, spec
from chitragupta.core.draft.citation_gate import extract_citekeys_from_line

# Self-checks are reported per section by `draft style`, not here.
REQUIRED = (apparatus.OBJECTIVES, apparatus.SUMMARY, apparatus.EXERCISES)


def read_unit(unit_id: str, draft: Path, built: dict) -> None:
    if not apparatus.is_textbook(draft) or unit_id in built["unnumbered"]:
        return
    text = overlay.read(draft)
    body = apparatus.solutions_body(text)
    built["apparatus"].append(
        {
            "unit": unit_id,
            "pieces": sorted(apparatus.pieces(text)),
            "has_solutions": body is not None,
            "unanswered": apparatus.unanswered(text),
            "solutions_citekeys": [
                key
                for line in (body or "").splitlines()
                for key in extract_citekeys_from_line(line)
            ],
        }
    )


def problems(built: dict) -> list[tuple[str, str]]:
    """What stops `registry build --solutions`: the gate reads `book.tex`, not the pages it reads
    in, so moved text must not cite.
    """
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
                        "in this book has one",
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
        elif wants_solutions and row["unanswered"]:
            found.append(
                (
                    "apparatus",
                    f"{row['unit']} has {row['unanswered']} Exercises section(s) with no "
                    f"Solutions and hints under them; the book's policy is {policy}",
                )
            )
    return found
