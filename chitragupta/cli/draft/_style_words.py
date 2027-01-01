"""The parser, builders and text of `draft style`'s spelling verbs."""

import argparse
from collections.abc import Mapping
from typing import Any

from chitragupta.core.draft.style.spelling.actions import (
    StyleAddWordPayload,
    StyleRemoveWordPayload,
    StyleSuggestPayload,
    StyleWordsPayload,
    build_style_add_word,
    build_style_remove_word,
    build_style_suggest,
    build_style_words,
)

BUILDS = {
    "suggest": build_style_suggest,
    "words": build_style_words,
    "add-word": build_style_add_word,
    "remove-word": build_style_remove_word,
}

VERB_HELP = {
    "suggest": "Offer corrections for a misspelt word",
    "words": "List the words the spelling check accepts for this project",
    "add-word": "Add a word to the project's word list",
    "remove-word": "Take a word off the project's word list",
}


def add_arguments(parser: argparse.ArgumentParser, verb: str) -> None:
    if verb == "words":
        return
    parser.add_argument("word", help="one word")
    if verb == "suggest":
        parser.add_argument(
            "--draft",
            metavar="PATH",
            help="a draft whose glossary and dialect the corrections follow",
        )


def build(verb: str, args: argparse.Namespace) -> Mapping[str, Any]:
    if verb == "words":
        return build_style_words()
    if verb == "suggest":
        return build_style_suggest(args.word, args.draft)
    if verb == "add-word":
        return build_style_add_word(args.word)
    return build_style_remove_word(args.word)


def render_suggest(payload: StyleSuggestPayload) -> str:
    if not payload["suggestions"]:
        return f"no suggestion for {payload['word']}\n"
    return "".join(f"{word}\n" for word in payload["suggestions"])


def render_words(payload: StyleWordsPayload) -> str:
    if not payload["words"]:
        return f"no words in {payload['path']}\n"
    return "".join(f"{word}\n" for word in payload["words"])


def render_add(payload: StyleAddWordPayload) -> str:
    said = "added to" if payload["added"] else "already in"
    return f"{payload['word']}: {said} {payload['path']}\n"


def render_remove(payload: StyleRemoveWordPayload) -> str:
    said = "removed from" if payload["removed"] else "not in"
    return f"{payload['word']}: {said} {payload['path']}\n"


RENDERS = {
    "suggest": render_suggest,
    "words": render_words,
    "add-word": render_add,
    "remove-word": render_remove,
}
