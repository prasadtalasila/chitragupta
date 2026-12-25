"""What the discovery reader loads, and the refusals when it cannot. It reads artefacts other layers
wrote and computes nothing about topics, which is why `corpus discover` sits in the corpus layer.
"""

import json
import sqlite3

from chitragupta.core.progname import prog_for
from chitragupta.core import config
from chitragupta.core import reference_entries
from chitragupta.core.corpus import ledger
from chitragupta.core.refusals import NotFound


class MissingArtefact(NotFound, ValueError):
    """The message names the command that produces the artefact, not just what is absent."""


def _read(path, key: str, stage: str) -> dict:
    """A torn or misshapen artefact is refused like a missing one, naming the stage that rewrites
    it.
    """
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        found = None
    if not isinstance(found, dict) or not isinstance(found.get(key), list):
        raise MissingArtefact(
            f"{path} cannot be read whole. Re-run `{prog_for('enrich')} "
            f"--stages {stage}` to write it again."
        )
    return found


def load_graph() -> dict:
    if not config.TOPIC_GRAPH_PATH.exists():
        raise MissingArtefact(
            f"No {config.TOPIC_GRAPH_PATH}. Run `{prog_for('enrich')} "
            "--stages topic-graph` (after the earlier stages) to derive the topic graph."
        )
    return _read(config.TOPIC_GRAPH_PATH, "topics", "topic-graph")


def load_topic_set() -> dict:
    if not config.TOPIC_SET_PATH.exists():
        raise MissingArtefact(
            f"No {config.TOPIC_SET_PATH}. Run `{prog_for('enrich')} "
            "--stages converge` to join the topic artefacts first."
        )
    return _read(config.TOPIC_SET_PATH, "topics", "converge")


def check_fresh(graph: dict, topic_set: dict) -> None:
    """The graph and the topic set name the same topics, or one stage was re-run without the
    other.
    """
    in_graph = {topic["label"] for topic in graph["topics"]}
    in_set = {topic["label"] for topic in topic_set["topics"]}
    if in_graph != in_set:
        raise MissingArtefact(
            "topic_graph.json is stale against topic_set.json: "
            f"{', '.join(sorted(in_graph ^ in_set))} in one and not the other. Re-run "
            f"`{prog_for('enrich')} --stages topic-graph`."
        )


def top_terms(topic_set: dict) -> dict:
    """Keyed on labels, since ids are unstable, so a seed-renamed topic keeps its name. A missing
    `topics.json` is fine: seed-only projects never ran bertopic.
    """
    if not config.TOPICS_PATH.exists():
        return {}
    info = _read(config.TOPICS_PATH, "topic_info", "bertopic")["topic_info"]
    by_id = {record.get("Topic"): record.get("Representation") or [] for record in info}
    return {
        topic["label"]: by_id[topic["topic_id"]]
        for topic in topic_set["topics"]
        if topic.get("topic_id") in by_id
    }


def members_of(topic_set: dict) -> dict:
    return {topic["label"]: topic["members"] for topic in topic_set["topics"]}


def topics_of(topic_set: dict) -> dict:
    """In the topic set's order, so every view agrees."""
    inverted: dict = {}
    for topic in topic_set["topics"]:
        for member in topic["members"]:
            inverted.setdefault(member["citekey"], []).append(
                {"label": topic["label"], "score": member["score"]}
            )
    return inverted


def read_only_connection() -> sqlite3.Connection:
    try:
        return ledger.read_connection()
    except ledger.NoLedger as exc:
        raise MissingArtefact(" ".join(str(exc).split("\n"))) from exc


def centred_cosine(vector: list, mean: list, centroid: list) -> float:
    """Cosine between a raw vector moved into centred space (by the graph's stored corpus mean) and
    a stored centroid.
    """
    centred = [float(v) - m for v, m in zip(vector, mean)]
    norm = sum(v * v for v in centred) ** 0.5 or 1.0
    c_norm = sum(v * v for v in centroid) ** 0.5 or 1.0
    return sum(a * b for a, b in zip(centred, centroid)) / (norm * c_norm)


def entries_for(citekeys: list) -> dict:
    """A member missing from the ledger means stale topic artefacts, so it is a refusal."""
    if not citekeys:
        return {}
    con = read_only_connection()
    try:
        return reference_entries.entries(list(citekeys), con)
    except reference_entries.MissingCitekey as missing:
        raise MissingArtefact(
            "the topic artefacts name papers this ledger no longer holds: "
            f"{', '.join(missing.citekeys)}. Rebuild them from the current ledger "
            f"with `{prog_for('enrich')} --stages "
            "embed,bertopic,extract-keywords,seed-topics,converge,topic-graph`."
        ) from missing
    finally:
        con.close()
