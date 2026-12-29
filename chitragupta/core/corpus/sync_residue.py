"""What else still names a citekey that `sync --remove-stale` is about to drop: reported, never
repaired (#763), since cascading the deletion would destroy hand-transcribed evidence. Nothing here
opens a file for writing. Exact strings only: a guessing matcher would report residue that does not
exist. Reads other layers' artefacts without importing them.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import chroma_paging
from chitragupta.core.overlap import chroma
from chitragupta.core import config, events
from chitragupta.core.citekey_safety import citekey_path, citekey_problem

# Fixed order, so two runs print identically; roughly cheapest first.
OVERLAP = "overlap index"
TOPIC_GRAPH = "topic graph"
TOPIC_MEMBERSHIP = "topic membership"
CHROMA = "chroma vectors"


@dataclass(frozen=True)
class Hit:
    artefact: str
    count: int
    unit: str
    where: tuple[str, ...]


def _read_json(path: Path, artefact: str, notes: list[str]) -> dict:
    # Noted, not raised (#846): a killed enrichment run can leave a file truncated, and a traceback
    # here would hide the stale list.
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        notes.append(_unscanned(artefact, path, exc))
        return {}


def _unscanned(artefact: str, path: object, exc: Exception) -> str:
    return f"{artefact}: {path} could not be read ({exc}), so it was not scanned."


def _fingerprint_files(citekey: str) -> list[str]:
    # Every writer names files through `citekey_path`, so a key that cannot name one has none;
    # raising would follow committed upserts (#975).
    if citekey_problem(citekey):
        return []
    docs = config.OVERLAP_DIR / "docs"
    paths = (citekey_path(docs, citekey, suffix) for suffix in (".fpr", ".skipgram.fpr"))
    return [str(path) for path in paths if path.is_file()]


def _scan_overlap(citekeys: list[str], notes: list[str]) -> dict[str, Hit]:
    # Which index named it: the tiers are built independently, so a union would misattribute paths
    # and double-count.
    indexed: dict[str, list[str]] = {}
    for name in ("index.json", "skipgram_index.json"):
        path = config.OVERLAP_DIR / name
        for key in _read_json(path, OVERLAP, notes).get("citekeys", []):
            indexed.setdefault(key, []).append(str(path))
    hits = {}
    for citekey in citekeys:
        where = _fingerprint_files(citekey) + indexed.get(citekey, [])
        if where:
            hits[citekey] = Hit(OVERLAP, len(where), "file", tuple(where))
    return hits


def _graph_edge_citekeys(graph: dict) -> list[list[str]]:
    """Nodes carry no citekeys; membership is `_scan_topic_membership`'s."""
    edges = []
    for key, field in (
        ("edges_overlap", "shared"),
        ("edges_withheld", "shared"),
        ("edges_semantic", "bridge"),
    ):
        edges += [edge.get(field, []) for edge in graph.get(key, [])]
    return edges


def _scan_topic_graph(citekeys: list[str], notes: list[str]) -> dict[str, Hit]:
    path = config.TOPIC_GRAPH_PATH
    edges = _graph_edge_citekeys(_read_json(path, TOPIC_GRAPH, notes))
    hits = {}
    for citekey in citekeys:
        count = sum(1 for edge in edges if citekey in edge)
        if count:
            hits[citekey] = Hit(TOPIC_GRAPH, count, "edge", (str(path),))
    return hits


def _topic_set_citekeys(data: dict) -> list[str]:
    """A member with no `citekey` yields `None`, so a malformed record counts zero rather than
    raising before a destructive prompt.
    """
    named = [
        member.get("citekey")
        for topic in data.get("topics", [])
        for member in topic.get("members", [])
    ]
    return named + list(data.get("uncovered", []))


def _topics_citekeys(data: dict) -> list[str]:
    return list(data.get("assignments", {})) + list(data.get("memberships", {}))


def _scan_topic_membership(citekeys: list[str], notes: list[str]) -> dict[str, Hit]:
    """Per file with its own count, as either may exist alone."""
    named = [
        (path, extract(_read_json(path, TOPIC_MEMBERSHIP, notes)))
        for path, extract in (
            (config.TOPIC_SET_PATH, _topic_set_citekeys),
            (config.TOPICS_PATH, _topics_citekeys),
        )
    ]
    hits = {}
    for citekey in citekeys:
        counts = [(path, keys.count(citekey)) for path, keys in named]
        counts = [(path, n) for path, n in counts if n]
        if counts:
            where = tuple(f"{path} ({n})" for path, n in counts)
            hits[citekey] = Hit(
                TOPIC_MEMBERSHIP, sum(n for _path, n in counts), "membership", where
            )
    return hits


def _scan_chroma(citekeys: list[str]) -> tuple[dict[str, Hit], "str | None"]:
    """The second value says why vectors could not be counted."""
    # Checked before probing, so the filesystem is left as found. A different
    # `[enrich].embedding_model` reads as zero, which is true of the collection this config would
    # use.
    if not config.CHROMA_DIR.is_dir():
        return {}, None
    stack = chroma.optional_stack()
    if stack is None:
        return {}, (
            f"{CHROMA}: {config.CHROMA_DIR} exists but the enrich group is not "
            f"installed, so vectors were not scanned."
        )
    try:
        collection = chroma.built_collection(stack[0])
        where = {"citekey": {"$in": sorted(citekeys)}}
        rows = collection and chroma_paging.all_rows(collection, where=where, include=["metadatas"])
    # Any chroma or sqlite error is noted, as in `_read_json` (#970).
    except Exception as exc:  # noqa: BLE001 -- see the comment above
        return {}, _unscanned(CHROMA, config.CHROMA_DIR, exc)
    if rows is None:
        return {}, None
    hits = {}
    for citekey in citekeys:
        count = sum(1 for meta in rows["metadatas"] if meta.get("citekey") == citekey)
        if count:
            hits[citekey] = Hit(CHROMA, count, "vector", (str(config.CHROMA_DIR),))
    return hits, None


def scan(citekeys: list[str]) -> tuple[dict[str, list[Hit]], list[str]]:
    """A citekey with no residue maps to `[]`; notes name what could not be scanned or read."""
    notes: list[str] = []
    in_chroma, note = _scan_chroma(citekeys)
    by_class = [
        _scan_overlap(citekeys, notes),
        _scan_topic_graph(citekeys, notes),
        _scan_topic_membership(citekeys, notes),
        in_chroma,
    ]
    found = {
        citekey: [hits[citekey] for hits in by_class if citekey in hits] for citekey in citekeys
    }
    return found, notes + ([note] if note else [])


def report(citekeys: list[str]) -> None:
    if not citekeys:
        return
    found, notes = scan(citekeys)
    events.report(f"  Checking what else still references the {len(citekeys)} stale citekey(s) ...")
    for citekey in citekeys:
        hits = found[citekey]
        if not hits:
            events.report(f"    {citekey}: no other artefact references it")
            continue
        events.report(f"    {citekey}: still referenced by {len(hits)} artefact class(es)")
        for hit in hits:
            events.report(
                f"      {hit.artefact:<16} {hit.count} {hit.unit}(s): {', '.join(hit.where)}"
            )
    for note in notes:
        events.report(f"    NOTE: {note}")
    events.report("    Reported, not repaired -- nothing above is touched by this run.")
    events.report("    Drafts and dossiers citing these: chitragupta draft dossier status --all")
