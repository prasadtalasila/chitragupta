"""What a topic is called, as distinct from which papers are in it: the clustering itself never sees
this list. Person names are kept out of labels.

The name list is the corpus's own bibliography, not a gazetteer, which would be too large and still
miss the field's own authors. It cannot reach cited authors absent from the library; widening it
would mean guessing names from prose.
"""

import json
import re
from collections.abc import Iterator
from typing import Any

from chitragupta.core import config
from chitragupta.core.corpus import ledger

# Both `Surname, Given` and `Given Surname` occur in real .bib files.
AUTHOR_SEPARATOR = re.compile(r"\s+and\s+", re.IGNORECASE)
NOT_NAME_CHARS = re.compile(r"[^a-zA-Z\- ]")

# Citation and URL scaffolding that survives `content_text()` mid-sentence. Only words with no
# subject in any field: not `table`, a real database term.
CITATION_NOISE = frozenset(
    {
        "et",
        "al",
        "etc",
        "ie",
        "eg",
        "cf",
        "ibid",
        "doi",
        "http",
        "https",
        "www",
        "com",
        "org",
        "arxiv",
        "isbn",
    }
)

# Two characters is an initial or particle, not a name.
MIN_NAME_LENGTH = 3


def _tokens(person: str) -> Iterator[str]:
    """Given names too: they are no more domain terms than surnames."""
    person = NOT_NAME_CHARS.sub(" ", person.strip().strip("{}"))
    for part in person.replace(",", " ").split():
        token = part.strip("-").lower()
        if len(token) >= MIN_NAME_LENGTH:
            yield token


def author_names(con=None) -> frozenset:
    """Empty when no row carries `bib_fields`, leaving labels as they were."""
    if con is not None:
        return _author_names_from(con)
    with ledger.reading() as owned:
        return _author_names_from(owned)


def _author_names_from(con) -> frozenset:
    names = set()
    for (fields,) in con.execute("SELECT bib_fields FROM items WHERE bib_fields IS NOT NULL"):
        try:
            author = (json.loads(fields) or {}).get("author") or ""
        except (TypeError, ValueError):
            continue
        for person in AUTHOR_SEPARATOR.split(author):
            names.update(_tokens(person))
    return frozenset(names)


def stop_words(con=None) -> list:
    """`stop_words` drops tokens *before* n-grams form, so an author's given name and surname can
    never form a bigram label.
    """
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    names = author_names(con) if config.TOPIC_EXCLUDE_AUTHOR_NAMES else frozenset()
    return sorted(ENGLISH_STOP_WORDS | CITATION_NOISE | names)


def vectorizer(con=None) -> Any:
    """BERTopic fits this on one document per topic. `min_df=2` keeps a term two topics share and
    drops one only a single topic holds, so it falls to 1 when there is one topic, which sklearn
    would otherwise refuse.
    """
    from sklearn.feature_extraction.text import CountVectorizer

    class _AtMostTheTopics(CountVectorizer):
        def fit_transform(self, raw_documents, y=None) -> Any:
            documents = list(raw_documents)
            self.min_df = min(2, max(1, len(documents)))
            return super().fit_transform(documents, y)

        def fit(self, raw_documents, y=None) -> "_AtMostTheTopics":
            self.fit_transform(raw_documents, y)
            return self

    return _AtMostTheTopics(stop_words=stop_words(con), ngram_range=(1, 2), min_df=2)
