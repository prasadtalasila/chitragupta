"""The human's own topic list, and the reader for what it matched.

`load()` parses the hand-authored `content/seed_topics.toml`;
`build_topics()` reads `content/topic_seeds.json`, which
`core/corpus/enrich/topic_seeding.py` writes. Stdlib-only, so reading back
needs no venv, GPU or model (the split #204 made for collections).

A seed topic is a phrase and is never split: the matcher embeds it whole,
since a bag-of-words lookup would decompose it. TOML because a person
writes this file and wants comments, as for every hand-edited file here;
JSON is for program-written artefacts.
"""

import json
import tomllib
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option
from chitragupta.core.refusals import Refusal

TOPICS_KEY = "topics"


class SeedTopicsError(Refusal, RuntimeError):
    """`content/seed_topics.toml` exists but cannot be read as a seed list.

    Raised, not skipped: falling back to "no seeds" would produce a
    finished-looking topic model ignoring every phrase the author asked
    for. A missing file is not an error (see `load()`).
    """


def _clean(raw: str) -> str:
    """One phrase, with its internal whitespace normalised; never split."""
    return " ".join(raw.split())


def load(path: "Path | None" = None) -> tuple[str, ...]:
    """The author's seed phrases, in the order they wrote them.

    An absent file returns `()`, leaving the topic model unchanged; that
    is the common case. Duplicates drop case-insensitively, keeping the
    first spelling (as `bib_collections.py` does), so no paper is counted
    twice.
    """
    seed_path = config.SEED_TOPICS_PATH if path is None else Path(path)
    if not seed_path.exists():
        return ()
    try:
        with open(seed_path, "rb") as handle:
            parsed = tomllib.load(handle)
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise SeedTopicsError(f"{seed_path} could not be parsed as TOML: {exc}") from exc

    raw_topics = parsed.get(TOPICS_KEY, [])
    if not isinstance(raw_topics, list):
        raise SeedTopicsError(
            f"{seed_path}: '{TOPICS_KEY}' must be an array of strings, "
            f"got {type(raw_topics).__name__}"
        )

    topics: list[str] = []
    seen: set[str] = set()
    for index, entry in enumerate(raw_topics):
        if not isinstance(entry, str):
            raise SeedTopicsError(
                f"{seed_path}: '{TOPICS_KEY}[{index}]' must be a string, got {type(entry).__name__}"
            )
        phrase = _clean(entry)
        if not phrase:
            raise SeedTopicsError(
                f"{seed_path}: '{TOPICS_KEY}[{index}]' is empty, which cannot match anything"
            )
        if phrase.casefold() in seen:
            continue
        seen.add(phrase.casefold())
        topics.append(phrase)
    return tuple(topics)


def load_report(path: "Path | None" = None) -> dict:
    """`content/topic_seeds.json` as written, or `{}` if the stage has not run."""
    report_path = config.TOPIC_SEEDS_PATH if path is None else Path(path)
    if not report_path.exists():
        return {}
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        # A truncated write gets the same clean refusal as any other
        # malformed file, not a raw JSONDecodeError (#504, m-32).
        raise SeedTopicsError(f"{report_path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SeedTopicsError(f"{report_path} is not valid JSON: not an object")
    return data


class TopicMatch(TypedDict):
    citekey: str
    score: float


class SeedTopic(TypedDict):
    phrase: str
    considered: int
    matches: list[TopicMatch]


class TopicsPayload(Envelope, results.Noted):
    seed_topics: str
    topic: str | None
    recorded: bool
    known: list[str]
    topics: list[SeedTopic]
    n_docs: int
    unmatched: list[str]


INVOCATION = Invocation("corpus topics", Option("topic", "--topic"))


@results.command(INVOCATION)
def build_topics(*, topic: "str | None" = None) -> TopicsPayload:
    """`topics` holds every recorded topic, or only the one `topic` names
    (matched case- and spacing-insensitively). A paper is listed under every
    phrase it matched: the relation is many-to-many. Raises SeedTopicsError
    for a malformed report."""
    data = load_report()
    recorded = data.get("topics", [])
    shown = recorded
    if topic is not None:
        wanted = _clean(topic).casefold()
        shown = [t for t in recorded if t["phrase"].casefold() == wanted]
    return {
        "seed_topics": str(config.SEED_TOPICS_PATH),
        "topic": topic,
        "recorded": bool(data),
        "known": [t["phrase"] for t in recorded],
        "topics": [_seed_topic(t) for t in shown],
        "n_docs": data.get("n_docs", 0),
        "unmatched": data.get("unmatched", []),
    }


def topics_verdict(payload: TopicsPayload) -> int:
    """1 for "asked about something that isn't there", as `ledger` returns
    for an unknown citekey, so scripts need not parse prose."""
    missing = payload["topic"] is not None and not payload["topics"]
    return 1 if not payload["recorded"] or missing else 0


def _seed_topic(topic: dict) -> SeedTopic:
    matches = [{"citekey": m["citekey"], "score": m["score"]} for m in topic["matches"]]
    # "25 of 240": a truncated list must not read as a complete one, since
    # only it calls for raising [enrich].seed_topic_max_papers.
    considered = topic.get("considered", len(matches))
    return {"phrase": topic["phrase"], "considered": considered, "matches": matches}
