"""The item extractor reading what `review reader` filed."""

from chitragupta.core.draft.dossier._sections import Section
from chitragupta.core.review._reader_report import ReaderFinding
from chitragupta.core.review._report_parts import inert
from chitragupta.core.review.agenda._identity import section_anchor
from chitragupta.core.review.agenda._item import Item
from chitragupta.core.wording import one_line

_SUMMARY = 80


def _summary(finding: ReaderFinding) -> str:
    """A long quote gives way, so the reason is never cut out."""
    about = one_line(finding["term"] or finding["quote"])
    if len(about) > _SUMMARY // 2:
        about = f"{about[: _SUMMARY // 2 - 3].rstrip()}..."
    return inert(f"{about}: {finding['why']}", _SUMMARY)


def reader_items(findings: list[ReaderFinding], sections: list[Section]) -> list[Item]:
    """The finding's own id, so that a card and the agenda settle each other. A model's judgement,
    which no re-run of a check can settle: never unattended.
    """
    by_id: dict[str, list[ReaderFinding]] = {}
    for finding in findings:
        by_id.setdefault(finding["id"], []).append(finding)
    return [
        Item(
            id=item_id,
            cls=f"reader-{same[0]['kind']}",
            section=section_anchor(sections, same[0]["line"]),
            citekey=None,
            line=same[0]["line"],
            unattended=False,
            summary=_summary(same[0]),
            detail={
                "cards": list(dict.fromkeys(found["card"] for found in same)),
                "term": same[0]["term"],
                "sense": same[0]["sense"],
                "quote": same[0]["quote"],
                "why": same[0]["why"],
                "fix": same[0]["fix"],
            },
        )
        for item_id, same in by_id.items()
    ]
