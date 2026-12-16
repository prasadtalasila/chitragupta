"""Each uncited sentence's card: where it is, whether its block cites
anything, whether a person accepted it, and the commands that search the
corpus for it or record that acceptance. Built from the aid's findings;
`uncited_prose` builds one line's cards from here without importing back."""

import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TypedDict

from chitragupta.core.review import _blocks
from chitragupta.core.review._claim_span import ClaimSpan
from chitragupta.core.review.agenda import _accept

if TYPE_CHECKING:
    from chitragupta.core.review.uncited_prose import UncitedFinding

# The webapp's search route refuses a longer query; core may not import it.
MAX_QUERY = 512

UncitedCardState = Literal["bare", "in-block", "accepted"]


class UncitedCard(TypedDict):
    id: str
    line: int
    section: str | None
    sentence: str
    span: ClaimSpan
    block_cites: bool
    state: UncitedCardState
    # None when the sentence is longer than any search accepts.
    search: str | None
    accept: str


def search_command(sentence: str) -> str | None:
    if len(sentence) > MAX_QUERY:
        return None
    words = ["python", "-m", "chitragupta.draft", "retrieve", "search", sentence]
    return shlex.join([*words, "--unit", "passage"])


def _state(finding: "UncitedFinding", accepted: set[str]) -> UncitedCardState:
    if finding["id"] in accepted:
        return "accepted"
    return "in-block" if finding["block_cites"] else "bare"


def cards(draft: Path, findings: Sequence["UncitedFinding"]) -> list[UncitedCard]:
    """One card per finding, in the aid's order; two equal sentences in one
    section share an id, so accepting it accepts both."""
    accepted = _accept.accepted_ids(_accept.load(draft))
    return [
        UncitedCard(
            id=finding["id"],
            line=finding["line"],
            section=finding["section"],
            sentence=finding["sentence"],
            span=finding["span"],
            block_cites=finding["block_cites"],
            state=_state(finding, accepted),
            search=search_command(finding["sentence"]),
            accept=_accept.accept_command(draft, [finding["id"]]),
        )
        for finding in findings
    ]


def line_cards(
    draft: Path, text: str, findings: Sequence["UncitedFinding"], line: int
) -> list[UncitedCard]:
    """The cards of every uncited sentence in the block holding `line`; none
    when no block holds it, since every sentence the aid reads is in one."""
    blocks = [(start, end) for start, end, _ in _blocks.spans(text.splitlines())]
    near = {n for start, end in blocks if start <= line <= end for n in range(start, end + 1)}
    return [card for card in cards(draft, findings) if card["line"] in near]
