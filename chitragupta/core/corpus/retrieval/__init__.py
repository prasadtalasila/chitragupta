"""BM25-ranked keyword retrieval over the shared corpus layer, the default retrieval genre skills
call.

`core/corpus/enrich/embed_index.py` is a drop-in *replacement* with the same `search(query, k)`
shape, never fused with this. Reads `content/parsed/`, never `content/docling/`, so the enrichment
layer never changes what BM25 ranks. `parsed_path` is read only when `status` is `'parsed'`.
"""

import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from typing import NamedTuple

from chitragupta.core.ledger_citable import citable_items
from chitragupta.core.corpus.passages import _reference_cut
from chitragupta.core.corpus.retrieval import (
    cache as retrieval_cache,
    added as retrieval_added,
    scoring as retrieval_scoring,
    tables as retrieval_tables,
)
from chitragupta.core.corpus import _tokens
from chitragupta.core import collection_filter, ledger_paths
from chitragupta.core.corpus import ledger

# Dropped from queries, never from the index.
_INTERROGATIVES = _tokens.INTERROGATIVES


@dataclass
class SearchResult:
    citekey: str
    title: str
    score: float
    snippet: str


class Ranking(NamedTuple):
    """`missing_parsed`: parsed sources with no text on disk, ranked on their title alone."""

    results: list[SearchResult]
    missing_parsed: int


def _tokenize(text: str) -> list[str]:
    return _tokens.words(text, _tokens.INDEX)


def short_query_terms(query: str) -> list[str]:
    """Dropped *only* by the length floor, so the CLI can explain an empty result. Read from
    `_tokens.INDEX`, so they cannot drift.
    """
    rule = _tokens.INDEX
    return [
        w
        for w in _tokens.WORD.findall(query.lower())
        if len(w) < rule.floor and w not in rule.stopwords
    ]


def _query_terms(query: str) -> list[str]:
    """Interrogatives are dropped query-side only, so a document's own term frequencies and every
    IDF stay put.
    """
    return [w for w in _tokenize(query) if w not in _INTERROGATIVES]


# What a query is ranked on: the typed terms, then what acronym expansion and spelling correction
# added. Everything that ranks, windows or notes a query goes through here. `context` (`--y-prev`'s
# prose) is expanded but never spelling-corrected: draft prose is full of LaTeX and words a corpus
# lacks. Added terms are never expanded or corrected in turn.
def query_terms(query: str, context: str = "") -> tuple[list[str], list[retrieval_added.Added]]:
    typed, extra = _query_terms(query), _query_terms(context)
    added = retrieval_added.added_terms(typed, extra, _tokenize, _tokenize_item, _INTERROGATIVES)
    return typed + extra + [entry.term for entry in added], added


# Bounds work on a pathological document.
_MAX_ANCHORS_PER_TERM = 500

# Numeric markers only, so [Figure 2] survives.
_CITATION_MARKER = re.compile(r"\[\d+(?:\s*[,-]\s*\d+)*\]")


def _clean_window(text: str) -> str:
    return " ".join(_CITATION_MARKER.sub("", text).split())


def term_pattern(term: str) -> re.Pattern[str]:
    """The webapp marks terms by the same rule; tests/fixtures/search_match_cases.json holds both to
    it.
    """
    # A word, not a substring: "ai" must not match inside "said". Lookarounds over `[a-z0-9]`,
    # deliberately not `\b`, which disagrees with `_tokenize` on underscores and accents and leaves
    # ranked documents without a window.
    return re.compile(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])")


def _lowered(text: str) -> str:
    """As long as `text`, so an offset found in it slices `text`: U+0130 is the one character whose
    lower case is two.
    """
    return "\u0130".join(part.lower() for part in text.split("\u0130"))


def _windows(text: str, terms: set[str], width: int, count: int) -> list[str]:
    """In document order. Scored by distinct query terms inside, not raw hits, and anchored on every
    occurrence so late passages are reachable. Deterministic: anchors are sorted and ties break on
    position.
    """
    lower = _lowered(text)
    patterns = {term: term_pattern(term) for term in terms}
    anchors: list[int] = []
    for pattern in patterns.values():
        # Bounded per term: a shared budget would pick its victim by set order.
        for found, match in enumerate(pattern.finditer(lower)):
            if found == _MAX_ANCHORS_PER_TERM:
                break
            anchors.append(match.start())
    if not anchors:
        return []

    scored: list[tuple[int, int, int]] = []
    half = width // 2
    for anchor in sorted(set(anchors)):
        begin = max(0, anchor - half)
        end = min(len(text), begin + width)
        window = lower[begin:end]
        hits = sum(1 for pattern in patterns.values() if pattern.search(window))
        scored.append((hits, begin, end))

    chosen: list[tuple[int, int]] = []
    for _, begin, end in sorted(scored, key=lambda item: (-item[0], item[1])):
        if any(begin < other_end and end > other_begin for other_begin, other_end in chosen):
            continue
        chosen.append((begin, end))
        if len(chosen) == count:
            break
    return retrieval_tables.render_windows(text, chosen, _clean_window)


def _snippet(text: str, terms: set[str], window: int = 500) -> str:
    best = _windows(text, terms, width=window, count=1)
    if best:
        return best[0]
    return _clean_window(text[:window])


def _full_text(item: sqlite3.Row) -> str:
    text_parts = [item["title"] or ""]
    # A non-'parsed' status means parsed_path may name a superseded version's text. `parsed_file`
    # confines it: a ledger row is data, and one repointed at `~/.ssh/id_rsa` would have its bytes
    # indexed.
    if item["status"] == "parsed" and (parsed := ledger_paths.parsed_file(item["parsed_path"])):
        try:
            raw = parsed.read_text(encoding="utf-8", errors="replace")
        except OSError:
            # Counted, not reported here: `Ranking.missing_parsed` carries it.
            pass
        else:
            # `errors="replace"`, so a stray byte cannot fuse words. The bibliography is cut here
            # so snippets, evidence windows and ranked tokens all come from the same text.
            text_parts.append(_reference_cut.strip_references(raw, str(parsed)))
    return "\n".join(text_parts)


def _tokenize_item(item: sqlite3.Row) -> dict:
    tokens = _tokenize(_full_text(item))
    fields = retrieval_scoring.field_freqs(item, _tokenize)
    return {"length": len(tokens), "term_freqs": dict(Counter(tokens)), "field_freqs": fields}


def _bm25_scores(index: dict, terms: list[str]) -> dict[str, float]:
    """Delegates rather than aliasing: other modules use this name, and an alias would not see a
    test patching the new module.
    """
    return retrieval_scoring.bm25_scores(index, terms)


def search(
    query: str,
    k: int = 5,
    snippet_chars: int = 500,
    collection: str | None = None,
    context: str = "",
) -> list[SearchResult]:
    """`context` is ranked beside `query` without being typed. `collection` filters the ranking, not
    the index: narrowing the index would change every IDF and split the cache. One result per
    citekey by construction.
    """
    return rank(query, k, snippet_chars, collection, context).results


def rank(
    query: str,
    k: int = 5,
    snippet_chars: int = 500,
    collection: str | None = None,
    context: str = "",
) -> Ranking:
    terms, _added = query_terms(query, context)
    if not terms:
        return Ranking([], 0)

    # Only parsed rows are ranked: an unparsed row is not citable and takes no part in any IDF.
    # `search` is the cache's one writer.
    with ledger.reading() as con:
        items = citable_items(con)
        members = collection_filter.members(con, items, collection)

    index, missing_parsed = retrieval_cache._load_index(items, _tokenize_item)
    scores = _bm25_scores(index, terms)
    by_citekey = {item["citekey"]: item for item in items}
    if members is not None:
        scores = {citekey: score for citekey, score in scores.items() if citekey in members}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]

    term_set = set(terms)
    results = []
    for citekey, score in ranked:
        item = by_citekey[citekey]
        results.append(
            SearchResult(
                citekey=citekey,
                title=item["title"],
                score=score,
                snippet=_snippet(_full_text(item), term_set, window=snippet_chars),
            )
        )
    return Ranking(results, missing_parsed)
