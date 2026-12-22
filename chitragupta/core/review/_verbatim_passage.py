"""Which of a paper's passages See source opens for a finding."""

from collections import Counter

from chitragupta.core import overlap_index
from chitragupta.core.draft.paper_passages import PaperPassage, passage_digest
from chitragupta.core.review._sources_cards import Papers, SourcePassage


def _words(text: str) -> list[str]:
    return overlap_index.WORD.findall(text.lower())


def _source_words(finding: dict) -> list[str]:
    exact = finding["tier"] == "exact"
    return _words(finding["draft_text"] if exact else finding["source_text"] or "")


class Passages:
    """Each paper read, and its words normalised, once per build."""

    def __init__(self) -> None:
        self._papers = Papers()
        self._read: dict[str, list[tuple[PaperPassage, list[str]]]] = {}

    def _of(self, citekey: str) -> list[tuple[PaperPassage, list[str]]]:
        if citekey not in self._read:
            shown = self._papers.shown(citekey)
            self._read[citekey] = [(passage, _words(passage["text"])) for passage in shown]
        return self._read[citekey]

    def holding(self, finding: dict) -> SourcePassage | None:
        """The passage holding the source's words in order, nearest the
        finding's pages, else the one on those pages holding most of them,
        if at least half. Not limited to those pages: the scan counts form
        feeds, and a paper with blank pages is numbered otherwise here."""
        source = _source_words(finding)
        first, last = finding["page"], finding["end_page"]
        in_order, wanted = f" {' '.join(source)} ", Counter(source)
        best, chosen = None, None
        for passage, words in self._of(finding["citekey"]) if source else ():
            page = passage["page"]
            away = float("inf") if page is None else max(first - page, page - last, 0)
            if in_order in f" {' '.join(words)} ":
                rank = (0, away, len(words))
            else:
                missing = (wanted - Counter(words)).total()
                if away or missing * 2 > len(source):
                    continue
                rank = (1, missing, len(words))
            if best is None or rank < best:
                best, chosen = rank, passage
        if chosen is None:
            return None
        digest = passage_digest(chosen["text"])
        return self._papers.located(finding["citekey"], chosen["page"], None, digest)
