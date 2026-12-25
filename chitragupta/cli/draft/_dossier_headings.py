"""The outline headings a draft lacks, as `dossier points` and `dossier status` print them."""

import shlex
from collections.abc import Iterator

from chitragupta.core.progname import prog_for
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier._heading_mismatch import HeadingMismatch


def mismatch_lines(draft: str, found: list[HeadingMismatch]) -> Iterator[Line]:
    if found:
        yield out(f"\nOutline headings the draft does not have: {len(found)}\n")
    for one in found:
        if one["draft"] is None:
            yield out(f"  {one['outline']} -- no heading of the draft fits\n")
            continue
        words = [draft, "--from", one["outline"], "--to", one["draft"], "--apply"]
        yield out(f"  {one['outline']} -- now {one['draft']}? To rename it in the outline:\n")
        yield out(f"    {prog_for('draft')} dossier rename-heading {shlex.join(words)}\n")
