"""`draft style suggest`, `words`, `add-word` and `remove-word`."""

from pathlib import Path

from chitragupta.core import config, results
from chitragupta.core.draft.style.spelling import suggest, words
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused


class StyleSuggestPayload(Envelope, results.Noted):
    word: str
    suggestions: list[str]


class StyleWordsPayload(Envelope, results.Noted):
    path: str
    words: list[str]


class StyleAddWordPayload(Envelope, results.Noted):
    word: str
    path: str
    # False when the list held it already.
    added: bool


class StyleRemoveWordPayload(Envelope, results.Noted):
    word: str
    path: str
    # False when the list did not hold it.
    removed: bool


SUGGEST = Invocation(
    "draft style suggest", Positional("word"), Option("draft", "--draft", kind="path")
)
WORDS = Invocation("draft style words")
ADD = Invocation("draft style add-word", Positional("word"))
REMOVE = Invocation("draft style remove-word", Positional("word"))


def _path() -> str:
    return str(config.SPELLING_WORDS_PATH)


@results.command(SUGGEST)
def build_style_suggest(word: str, draft: str | None = None) -> StyleSuggestPayload:
    try:
        found = suggest.suggest(words.one_word(word), Path(draft) if draft else None)
    except UnicodeDecodeError:
        raise
    except ValueError as exc:
        raise UsageRefused(str(exc)) from exc
    return StyleSuggestPayload(word=word, suggestions=found)


@results.command(WORDS)
def build_style_words() -> StyleWordsPayload:
    return StyleWordsPayload(path=_path(), words=words.read_words())


@results.command(ADD)
def build_style_add_word(word: str) -> StyleAddWordPayload:
    return StyleAddWordPayload(word=word, path=_path(), added=words.add_word(word))


@results.command(REMOVE)
def build_style_remove_word(word: str) -> StyleRemoveWordPayload:
    return StyleRemoveWordPayload(word=word, path=_path(), removed=words.remove_word(word))
