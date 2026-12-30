"""The one card an agent in a terminal writes unasked: a new one, in the author's own folder."""

import os
import re
from pathlib import Path

from chitragupta.core.policy import homes, reads
from chitragupta.core.policy.actions import Layout

# `core/profile`'s rule, pinned to it by a test, since the policy imports no layer.
_NAME = re.compile(r"(?!(?:con|prn|aux|nul|(?:com|lpt)\d)\Z)[a-z0-9]+(?:-[a-z0-9]+)*")
_LONGEST = 40
DRAFT_READER = "draft-reader"


def can_name(stem: str) -> bool:
    return stem != DRAFT_READER and len(stem) <= _LONGEST and _NAME.fullmatch(stem) is not None


# The harness writes just after the answer, and nothing holds the name meanwhile: a card made in
# that moment is the harness's own to notice.
def writable(layout: Layout, path: str) -> bool:
    """`path` as the call names it, so that a link, a dangling one too, is seen as what it is."""
    if layout.reader_cards is None or layout.sample_cards is None:
        return False
    place = layout.content.resolve() / layout.reader_cards.relative_to(layout.content)
    found = reads.resolved(layout, path)
    if found.parent != place or found.suffix != ".md" or not can_name(found.stem):
        return False
    named = Path(layout.base, homes.expanded(path, layout.home))
    taken = (named, found, layout.sample_cards / found.name)
    return not any(os.path.lexists(each) for each in taken)
