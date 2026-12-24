"""A chitragupta command's words as reads: any of them may name a file the command opens, so each
is held to the read rule whatever the row.
"""

from collections.abc import Iterator
from dataclasses import replace

from chitragupta.core.policy import reads
from chitragupta.core.policy.actions import Decision, Layout, ask, deny


# An option's name alone names no path; its value does, attached with `=` or to a short option.
def _named(words: tuple[str, ...]) -> Iterator[str]:
    for word in words:
        if not word.startswith("-"):
            yield word
        elif word.startswith("--"):
            yield from filter(None, [word.partition("=")[2]])
        else:
            yield word[2:]


def judged(words: tuple[str, ...], layout: Layout) -> Decision | None:
    """A deny for a secret or private path, an ask for one outside the project, else None."""
    content = layout.content.resolve()
    asked = None
    for word in _named(words):
        try:
            path = reads.resolved(layout, word)
        except (OSError, ValueError):
            return deny("scope_file")
        decided = reads.read(path, layout)
        if decided.verdict == "deny":
            return decided
        if decided.verdict == "ask" and not path.is_relative_to(content):
            asked = ask("read_outside")
    return asked


# The ask carries no grant, so no earlier answer for the command covers a path it did not name.
def held(words: tuple[str, ...], layout: Layout, decided: Decision) -> Decision:
    found = judged(words, layout)
    if found is None or decided.verdict == "deny":
        return decided
    if found.verdict == "ask" and decided.verdict == "ask" and not decided.grants:
        return decided if decided.bind is None else found
    return replace(found, row=decided.row)
