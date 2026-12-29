"""The draft as every detection tier reads it, built once per scan."""

from dataclasses import dataclass

from chitragupta.core.review.verbatim_check._masking import _DraftWord


@dataclass(frozen=True)
class ScanContext:
    words: list[_DraftWord]
    word_strs: list[str]
    paragraph_citekeys: list[set[str]]
    newlines: list[int]
    text: str
    latex: bool
    min_run: int
    gap: int
    allowlist: list[tuple[str, ...]]
