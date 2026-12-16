"""How an uncited-prose report reads: the Markdown document.

Takes `findings()` as an argument (one-way dependency). Three sentences of
the report are load-bearing, not boilerplate: the genre it was read under
(a tutorial raises nothing by design and would read as a pass); that an
uncited sentence is not a defect; and that the fix is evidence, not
wording, since rewording only makes a claim look supported, so nothing
repairs these unattended.
"""

from chitragupta.core import review

_STANDING = {
    "exceptional": (
        "In this genre a claim is expected to rest on a source, so every "
        "sentence below carries no citation **and no explanation for why "
        "not**."
    ),
    "ordinary": (
        "In this genre most prose is original by design -- worked examples, "
        "exercises, a lesson the reader follows -- so uncited prose raises "
        "**no findings**. The counts below are still reported, because a "
        "background section resting on nothing is worth an eye. Nothing here "
        "has passed a check; none was applied."
    ),
}


def _under(report) -> str:
    return {
        "scope.md": f"recorded as `{report.genre}` in this draft's dossier",
        "--genre": f"`{report.genre}`, given on the command line",
        "nothing": "**not recorded** for this draft, so the strict reading applies",
    }[report.genre_source]


def _how_to_read(report) -> list[str]:
    return [
        "## How to read this",
        "",
        f"Read under a genre {_under(report)}, where uncited prose is **{report.standing}**.",
        "",
        f"{_STANDING[report.standing]}",
        "",
        "An uncited sentence is **not** a defect. A scope statement, a worked",
        "example and the draft's own transitions all legitimately rest on",
        "nothing. What this report does is stop them being silently mixed in",
        "with cited prose.",
        "",
        "**The fix for an uncited claim is evidence, not wording.** Rewording",
        "one would make it look supported without making it supported, so",
        "nothing in this pipeline repairs these findings for you.",
        "",
        "A finding whose block cites nothing rests on nothing at all; one",
        "whose block cites something sits beside evidence that may or may not",
        "cover it. The first kind is listed first.",
        "",
    ]


def _summary(report) -> list[str]:
    return [
        "## Summary",
        "",
        f"**{len(report.uncited)}** of {len(report.sentences)} claim-bearing "
        f"sentences carry no citation, **{len(report.bare)}** of them in a "
        "block that cites nothing.",
        "",
    ]


def _finding_lines(finding: dict) -> list[str]:
    where = (
        "block cites nothing" if not finding["block_cites"] else "block cites a source elsewhere"
    )
    return [
        f"- **line {finding['line']}** (`{finding['id']}`, {where})",
        f"  > {finding['sentence']}",
    ]


def _findings_section(report, found: list[dict]) -> list[str]:
    if report.standing == "ordinary":
        return [
            "## Findings",
            "",
            "None raised -- see above. This genre's prose is original by design.",
            "",
        ]
    if not found:
        return [
            "## Findings",
            "",
            "None. Every claim-bearing sentence in this draft carries a citation.",
            "",
        ]
    lines = ["## Findings", ""]
    for finding in found:
        lines += _finding_lines(finding)
    return lines + [""]


def render_markdown(report, command: str, found: list[dict]) -> str:
    """The report as Markdown for `content/review/`; stdout keeps a plain
    form, which wants no syntax.
    """
    lines = review.header(report.draft, "uncited", command)
    lines += _how_to_read(report)
    lines += _summary(report)
    lines += _findings_section(report, found)
    return "\n".join(lines)


ACCEPTED = "  accepted: the agenda no longer flags it until it or its section changes"


def card_lines(card) -> list[str]:
    """How `review uncited-cards` and `review uncited --line` print one card."""
    section = card["section"] or "(before the first heading)"
    search = card["search"] or "too long to search; search a shorter phrase of it"
    lines = [
        f"line {card['line']} [{card['state']}] § {section}",
        f"  > {card['sentence']}",
        f"  find a source: {search}",
    ]
    lines.append(ACCEPTED if card["state"] == "accepted" else f"  accept: {card['accept']}")
    return lines


def render_cards(cards: list) -> str:
    """From the payload alone, so `--json` rendered is the text printed."""
    if not cards:
        return "no uncited sentence in that block\n"
    return "\n".join("\n".join(card_lines(card)) for card in cards) + "\n"
